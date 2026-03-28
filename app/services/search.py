from pathlib import Path
from typing import List, Dict, Any, Optional
import logging
import numpy as np
from datetime import datetime, timezone
from PIL import Image

from app.db import SessionLocal, Person, Face, PersonFace
from app.config import uploads_dir, similarity_threshold

logger = logging.getLogger(__name__)


class FaceSearcher:
    def __init__(self):
        self.session = SessionLocal()
        self.detector = None

    def _get_detector(self):
        if self.detector is None:
            try:
                from insightface.app import FaceAnalysis

                self.detector = FaceAnalysis(
                    name="buffalo_l",
                    providers=["CPUExecutionProvider"],
                    allowed_modules=["detection", "recognition"],
                )
                self.detector.prepare(ctx_id=0, det_size=(640, 640))
                logger.info("Face detector for search initialized")
            except Exception as e:
                logger.error(f"Failed to initialize face detector: {e}")
                raise
        return self.detector

    def _save_upload(self, file_bytes: bytes) -> Path:
        import hashlib
        import uuid

        file_hash = hashlib.md5(file_bytes).hexdigest()[:8]
        filename = f"query_{file_hash}_{uuid.uuid4().hex[:8]}.jpg"
        upload_path = uploads_dir / filename
        with open(upload_path, "wb") as f:
            f.write(file_bytes)
        return upload_path

    def _detect_faces(self, image_path: Path) -> List[Any]:
        image = Image.open(image_path)
        if image.mode != "RGB":
            image = image.convert("RGB")

        img_array = np.array(image)
        faces = self._get_detector().get(img_array)
        return faces

    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        dot_product = np.dot(a, b)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(dot_product / (norm_a * norm_b))

    def search(
        self, file_bytes: bytes, threshold: Optional[float] = None
    ) -> Dict[str, Any]:
        if threshold is None:
            threshold = similarity_threshold

        upload_path = self._save_upload(file_bytes)
        logger.info(f"Saved uploaded image to {upload_path}")

        faces = self._detect_faces(upload_path)
        logger.info(f"Detected {len(faces)} face(s) in uploaded image")

        if len(faces) == 0:
            return {
                "success": False,
                "error": "No faces detected in the uploaded image",
                "face_count": 0,
            }

        if len(faces) > 1:
            return {
                "success": False,
                "error": "Multiple faces detected. Please upload an image with exactly one face.",
                "face_count": len(faces),
            }

        query_face = faces[0]
        query_embedding = query_face.embedding

        results = self._find_matching_persons(query_embedding, threshold)

        return {
            "success": True,
            "face_count": 1,
            "threshold": threshold,
            "results": results,
            "upload_path": str(upload_path),
        }

    def _find_matching_persons(
        self, query_embedding: np.ndarray, threshold: float
    ) -> List[Dict[str, Any]]:
        persons = self.session.query(Person).filter(Person.face_count > 0).all()

        matched_persons = []

        for person in persons:
            person_faces = (
                self.session.query(Face)
                .join(PersonFace)
                .filter(PersonFace.person_id == person.id)
                .all()
            )

            if not person_faces:
                continue

            best_score = 0.0
            best_face_id = None

            for face in person_faces:
                try:
                    embedding = np.load(face.embedding_path)
                    score = self._cosine_similarity(query_embedding, embedding)

                    if score > best_score:
                        best_score = score
                        best_face_id = face.id

                except Exception as e:
                    logger.warning(f"Failed to load embedding for face {face.id}: {e}")
                    continue

            if best_score >= threshold:
                matched_persons.append(
                    {
                        "person_id": person.id,
                        "person_code": person.person_code,
                        "preview_path": person.preview_path,
                        "score": best_score,
                        "face_count": person.face_count,
                        "image_count": person.image_count,
                        "best_face_id": best_face_id,
                        "age_estimate": person.age_estimate,
                        "gender_estimate": person.gender_estimate,
                        "glasses_estimate": person.glasses_estimate,
                        "beard_estimate": person.beard_estimate,
                    }
                )

        matched_persons.sort(key=lambda x: x["score"], reverse=True)
        return matched_persons

    def cleanup(self):
        self.session.close()
