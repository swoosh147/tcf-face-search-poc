from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import hashlib
import logging
from datetime import datetime, timezone
from PIL import Image
import numpy as np

from app.db import SessionLocal, SourceImage, Face
from app.config import (
    source_dir,
    artifacts_dir,
    similarity_threshold,
)

logger = logging.getLogger(__name__)

crops_dir = artifacts_dir / "crops"


class FaceIndexer:
    def __init__(self, force: bool = False):
        self.force = force
        self.session = SessionLocal()
        self.detector = None
        self.attribute_estimator = None

    def _get_attribute_estimator(self):
        if self.attribute_estimator is None:
            from app.services.attributes import AttributeEstimator

            self.attribute_estimator = AttributeEstimator()
            logger.info("Attribute estimator initialized")
        return self.attribute_estimator

    def _get_detector(self):
        if self.detector is None:
            try:
                from insightface.app import FaceAnalysis

                self.detector = FaceAnalysis(
                    name="buffalo_l",
                    providers=["CPUExecutionProvider"],
                    allowed_modules=["detection", "recognition", "attribute"],
                )
                self.detector.prepare(ctx_id=0, det_size=(640, 640))
                logger.info("Face detector initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize face detector: {e}")
                raise
        return self.detector

    def _calculate_file_hash(self, file_path: Path) -> str:
        hasher = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _is_image_file(self, file_path: Path) -> bool:
        suffixes = {".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG"}
        return file_path.suffix in suffixes

    def _save_crop(self, image: Image.Image, bbox: List[int], face_id: int) -> str:
        x1, y1, x2, y2 = bbox
        crop = image.crop((x1, y1, x2, y2))
        crop_path = crops_dir / f"{face_id}.jpg"
        crop.save(crop_path, "JPEG", quality=90)
        return str(crop_path)

    def _save_embedding(self, embedding: np.ndarray, face_id: int) -> str:
        embedding_path = crops_dir / f"{face_id}.npy"
        np.save(embedding_path, embedding)
        return str(embedding_path)

    def _extract_face_data(self, image_path: Path) -> Dict[str, Any]:
        try:
            image = Image.open(image_path)
            if image.mode != "RGB":
                image = image.convert("RGB")

            img_array = np.array(image)
            faces = self._get_detector().get(img_array)

            return {
                "width": image.width,
                "height": image.height,
                "format": image.format,
                "faces": faces,
            }
        except Exception as e:
            logger.error(f"Error processing image {image_path}: {e}")
            raise

    def _extract_face_attributes(self, face: Any, crop_path: str) -> Dict[str, Any]:
        try:
            estimator = self._get_attribute_estimator()
            return estimator.extract_face_attributes(face, crop_path)
        except Exception as e:
            logger.warning(f"Failed to extract attributes: {e}")
            return {
                "age_estimate": None,
                "gender_estimate": None,
                "glasses_estimate": None,
                "beard_estimate": None,
                "attribute_confidence": None,
            }

    def _should_process_image(self, file_path: Path, file_hash: str) -> bool:
        existing = (
            self.session.query(SourceImage).filter_by(file_path=str(file_path)).first()
        )
        if existing is None:
            return True
        if self.force:
            logger.info(f"Forcing reprocessing of {file_path}")
            return True
        if existing.file_hash != file_hash:
            logger.info(f"File hash changed for {file_path}, reprocessing")
            return True
        return False

    def index_directory(self, input_dir: Path) -> Dict[str, int]:
        stats = {
            "total_files": 0,
            "processed_files": 0,
            "error_files": 0,
            "total_faces": 0,
        }

        image_files = []
        for file_path in input_dir.rglob("*"):
            if file_path.is_file() and self._is_image_file(file_path):
                image_files.append(file_path)

        stats["total_files"] = len(image_files)
        logger.info(f"Found {stats['total_files']} image files to process")

        for idx, image_path in enumerate(image_files, 1):
            logger.info(f"Processing {idx}/{stats['total_files']}: {image_path.name}")

            try:
                self._process_single_image(image_path, stats)
                stats["processed_files"] += 1
            except Exception as e:
                logger.error(f"Failed to process {image_path}: {e}")
                stats["error_files"] += 1

        logger.info(f"Indexing complete. Stats: {stats}")
        return stats

    def _process_single_image(self, image_path: Path, stats: Dict[str, int]):
        file_hash = self._calculate_file_hash(image_path)

        if not self._should_process_image(image_path, file_hash):
            logger.info(f"Skipping {image_path.name} (already processed)")
            face_count = (
                self.session.query(Face)
                .join(SourceImage)
                .filter(SourceImage.file_path == str(image_path))
                .count()
            )
            stats["total_faces"] += face_count
            return

        face_data = self._extract_face_data(image_path)

        source_image = (
            self.session.query(SourceImage).filter_by(file_path=str(image_path)).first()
        )

        if source_image is None:
            source_image = SourceImage(
                file_path=str(image_path),
                file_hash=file_hash,
                width=face_data["width"],
                height=face_data["height"],
                format=face_data["format"],
                processed_at=datetime.now(timezone.utc),
                face_count=0,
            )
            self.session.add(source_image)
            self.session.commit()

        faces_detected = face_data["faces"]
        logger.info(f"Found {len(faces_detected)} face(s) in {image_path.name}")

        for face in faces_detected:
            self._process_face(source_image, face, image_path)

        source_image.face_count = len(faces_detected)
        source_image.processed_at = datetime.now(timezone.utc)
        stats["total_faces"] += len(faces_detected)
        self.session.commit()

    def _process_face(self, source_image: SourceImage, face: Any, image_path: Path):
        try:
            bbox = (
                face.bbox.tolist() if hasattr(face.bbox, "tolist") else list(face.bbox)
            )
            landmarks = (
                face.kps.tolist() if hasattr(face.kps, "tolist") else list(face.kps)
            )
            embedding = face.embedding
            detector_score = float(face.det_score)

            image = Image.open(image_path)
            if image.mode != "RGB":
                image = image.convert("RGB")

            face_record = Face(
                image_id=source_image.id,
                bbox=bbox,
                landmarks=landmarks,
                crop_path="",
                embedding_path="",
                detector_score=detector_score,
                processed_at=datetime.now(timezone.utc),
            )
            self.session.add(face_record)
            self.session.commit()

            crop_path = self._save_crop(image, bbox, face_record.id)
            embedding_path = self._save_embedding(embedding, face_record.id)

            attributes = self._extract_face_attributes(face, crop_path)
            face_record.crop_path = crop_path
            face_record.embedding_path = embedding_path
            face_record.age_estimate = attributes["age_estimate"]
            face_record.gender_estimate = attributes["gender_estimate"]
            face_record.glasses_estimate = attributes["glasses_estimate"]
            face_record.beard_estimate = attributes["beard_estimate"]
            face_record.attribute_confidence = attributes["attribute_confidence"]
            self.session.commit()

            logger.debug(
                f"Saved face {face_record.id} for {image_path.name} "
                f"(age={attributes['age_estimate']}, gender={attributes['gender_estimate']})"
            )

        except Exception as e:
            logger.error(f"Failed to process face: {e}")
            self.session.rollback()
            raise

    def cleanup(self):
        self.session.close()
