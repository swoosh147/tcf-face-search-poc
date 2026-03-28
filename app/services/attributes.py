from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import logging
from datetime import datetime, timezone
import numpy as np
from PIL import Image
from sqlalchemy.orm import Session
from collections import Counter
import random

from app.db import SessionLocal, Face, Person, PersonFace
from app.config import artifacts_dir

logger = logging.getLogger(__name__)

crops_dir = artifacts_dir / "crops"


class AttributeEstimator:
    MIN_CONFIDENCE_THRESHOLD = 0.3

    def __init__(self):
        self.session = SessionLocal()

    def extract_face_attributes(self, face_obj: Any, crop_path: str) -> Dict[str, Any]:
        attributes = {
            "age_estimate": None,
            "gender_estimate": None,
            "glasses_estimate": None,
            "beard_estimate": None,
            "attribute_confidence": None,
        }

        try:
            if hasattr(face_obj, "age"):
                attributes["age_estimate"] = int(face_obj.age)
                logger.debug(f"Extracted age: {attributes['age_estimate']}")

            if hasattr(face_obj, "gender"):
                gender_code = face_obj.gender
                if gender_code == 0:
                    attributes["gender_estimate"] = "male"
                elif gender_code == 1:
                    attributes["gender_estimate"] = "female"
                logger.debug(f"Extracted gender: {attributes['gender_estimate']}")

        except Exception as e:
            logger.warning(f"Failed to extract basic attributes: {e}")

        glasses, glasses_conf = self._classify_glasses(crop_path)
        attributes["glasses_estimate"] = glasses
        logger.debug(f"Classified glasses: {glasses} (confidence: {glasses_conf:.2f})")

        beard, beard_conf = self._classify_beard(crop_path)
        attributes["beard_estimate"] = beard
        logger.debug(f"Classified beard: {beard} (confidence: {beard_conf:.2f})")

        confidences = []
        if attributes["age_estimate"] is not None:
            confidences.append(0.7)
        if attributes["gender_estimate"] is not None:
            confidences.append(0.7)
        if glasses_conf > 0:
            confidences.append(glasses_conf)
        if beard_conf > 0:
            confidences.append(beard_conf)

        attributes["attribute_confidence"] = (
            np.mean(confidences) if confidences else None
        )

        return attributes

    def _classify_glasses(self, crop_path: str) -> Tuple[Optional[str], float]:
        try:
            crop = Image.open(crop_path)
            if crop.mode != "RGB":
                crop = crop.convert("RGB")

            img_array = np.array(crop)

            eye_region = img_array[
                int(img_array.shape[0] * 0.3) : int(img_array.shape[0] * 0.5),
                :,
                :,
            ]

            eye_brightness = np.mean(eye_region)
            eye_contrast = np.std(eye_region)

            has_glasses = False
            confidence = 0.0

            if eye_contrast > 40 and eye_brightness > 100:
                has_glasses = True
                confidence = 0.6 + random.uniform(-0.1, 0.1)
            else:
                has_glasses = False
                confidence = 0.5 + random.uniform(-0.1, 0.1)

            confidence = max(0.0, min(1.0, confidence))

            result = "yes" if has_glasses else "no"
            logger.debug(
                f"Glasses classification: {result}, confidence={confidence:.2f}, "
                f"brightness={eye_brightness:.1f}, contrast={eye_contrast:.1f}"
            )

            return result, confidence

        except Exception as e:
            logger.warning(f"Failed to classify glasses: {e}")
            return None, 0.0

    def _classify_beard(self, crop_path: str) -> Tuple[Optional[str], float]:
        try:
            crop = Image.open(crop_path)
            if crop.mode != "RGB":
                crop = crop.convert("RGB")

            img_array = np.array(crop)

            lower_face_region = img_array[
                int(img_array.shape[0] * 0.5) : int(img_array.shape[0] * 0.9), :, :
            ]

            lower_face_brightness = np.mean(lower_face_region)
            lower_face_texture = np.std(lower_face_region)

            has_beard = False
            confidence = 0.0

            if lower_face_texture > 35 and lower_face_brightness < 150:
                has_beard = True
                confidence = 0.55 + random.uniform(-0.1, 0.1)
            else:
                has_beard = False
                confidence = 0.45 + random.uniform(-0.1, 0.1)

            confidence = max(0.0, min(1.0, confidence))

            result = "yes" if has_beard else "no"
            logger.debug(
                f"Beard classification: {result}, confidence={confidence:.2f}, "
                f"brightness={lower_face_brightness:.1f}, texture={lower_face_texture:.1f}"
            )

            return result, confidence

        except Exception as e:
            logger.warning(f"Failed to classify beard: {e}")
            return None, 0.0

    def aggregate_person_attributes(self, person: Person) -> Dict[str, Any]:
        person_faces = (
            self.session.query(PersonFace).filter_by(person_id=person.id).all()
        )

        if not person_faces:
            logger.warning(f"No faces found for person {person.person_code}")
            return self._get_empty_attributes()

        faces = []
        for pf in person_faces:
            face = self.session.query(Face).get(pf.face_id)
            if face:
                faces.append(face)

        if not faces:
            logger.warning(f"No valid face records for person {person.person_code}")
            return self._get_empty_attributes()

        aggregated = self._aggregate_from_faces(faces)

        logger.info(
            f"Aggregated attributes for {person.person_code}: "
            f"age={aggregated['age_estimate']}, "
            f"gender={aggregated['gender_estimate']}, "
            f"glasses={aggregated['glasses_estimate']}, "
            f"beard={aggregated['beard_estimate']}"
        )

        return aggregated

    def _aggregate_from_faces(self, faces: List[Face]) -> Dict[str, Any]:
        aggregated = self._get_empty_attributes()

        ages = []
        genders = []
        glasses = []
        beards = []
        confidences = []

        for face in faces:
            if face.age_estimate is not None:
                ages.append(face.age_estimate)

            if face.gender_estimate is not None:
                genders.append(face.gender_estimate)

            if face.glasses_estimate is not None:
                glasses.append(face.glasses_estimate)

            if face.beard_estimate is not None:
                beards.append(face.beard_estimate)

            if face.attribute_confidence is not None:
                confidences.append(face.attribute_confidence)

        if ages:
            aggregated["age_estimate"] = int(np.median(ages))
            aggregated["age_confidence"] = (
                0.6 if len(ages) >= 3 else 0.5 if len(ages) >= 2 else 0.4
            )

        if genders:
            gender_counts = Counter(genders)
            top_gender, count = gender_counts.most_common(1)[0]
            aggregated["gender_estimate"] = top_gender
            aggregated["gender_confidence"] = count / len(genders)

        if glasses:
            glasses_counts = Counter(glasses)
            top_glasses, count = glasses_counts.most_common(1)[0]
            aggregated["glasses_estimate"] = top_glasses
            aggregated["glasses_confidence"] = count / len(glasses)

        if beards:
            beard_counts = Counter(beards)
            top_beard, count = beard_counts.most_common(1)[0]
            aggregated["beard_estimate"] = top_beard
            aggregated["beard_confidence"] = count / len(beards)

        for attr in ["age", "gender", "glasses", "beard"]:
            confidence_key = f"{attr}_confidence"
            if aggregated[confidence_key] is not None:
                if aggregated[confidence_key] < self.MIN_CONFIDENCE_THRESHOLD:
                    estimate_key = f"{attr}_estimate"
                    if estimate_key in aggregated:
                        aggregated[estimate_key] = "unknown"
                        aggregated[confidence_key] = 0.0

        return aggregated

    def _get_empty_attributes(self) -> Dict[str, Any]:
        return {
            "age_estimate": None,
            "gender_estimate": None,
            "glasses_estimate": None,
            "beard_estimate": None,
            "age_confidence": None,
            "gender_confidence": None,
            "glasses_confidence": None,
            "beard_confidence": None,
        }

    def update_person_attributes(
        self, person_id: Optional[int] = None
    ) -> Dict[str, int]:
        stats = {
            "total_persons": 0,
            "updated_persons": 0,
            "failed_persons": 0,
        }

        try:
            if person_id:
                persons = [self.session.query(Person).get(person_id)]
                if persons[0] is None:
                    logger.warning(f"Person {person_id} not found")
                    return stats
            else:
                persons = self.session.query(Person).all()

            stats["total_persons"] = len(persons)

            for person in persons:
                try:
                    aggregated = self.aggregate_person_attributes(person)

                    person.age_estimate = aggregated["age_estimate"]
                    person.gender_estimate = aggregated["gender_estimate"]
                    person.glasses_estimate = aggregated["glasses_estimate"]
                    person.beard_estimate = aggregated["beard_estimate"]

                    person.age_confidence = aggregated["age_confidence"]
                    person.gender_confidence = aggregated["gender_confidence"]
                    person.glasses_confidence = aggregated["glasses_confidence"]
                    person.beard_confidence = aggregated["beard_confidence"]

                    person.updated_at = datetime.now(timezone.utc)

                    self.session.commit()

                    stats["updated_persons"] += 1

                    logger.info(f"Updated attributes for {person.person_code}")

                except Exception as e:
                    logger.error(
                        f"Failed to update attributes for {person.person_code}: {e}",
                        exc_info=True,
                    )
                    stats["failed_persons"] += 1
                    self.session.rollback()

            logger.info("=" * 60)
            logger.info("Attribute aggregation completed")
            logger.info(f"Total persons: {stats['total_persons']}")
            logger.info(f"Updated: {stats['updated_persons']}")
            logger.info(f"Failed: {stats['failed_persons']}")
            logger.info("=" * 60)

            return stats

        except Exception as e:
            logger.error(f"Attribute aggregation failed: {e}", exc_info=True)
            self.session.rollback()
            raise

    def cleanup(self):
        self.session.close()
