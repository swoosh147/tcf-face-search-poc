from pathlib import Path
from typing import List, Dict, Set, Any, Tuple
import logging
import shutil
from datetime import datetime, timezone
import numpy as np
from sqlalchemy.orm import Session

from app.db import SessionLocal, Face, Person, PersonFace, PersonImage, SourceImage
from app.config import artifacts_dir, similarity_threshold
from app.services.attributes import AttributeEstimator

logger = logging.getLogger(__name__)

persons_dir = artifacts_dir / "persons"
previews_dir = artifacts_dir / "previews"


class PersonClusterer:
    def __init__(self, threshold: float = None):
        self.threshold = threshold if threshold is not None else similarity_threshold
        self.session = SessionLocal()

    def _load_face_embeddings(self) -> List[Tuple[int, np.ndarray, float, List[int]]]:
        faces = self.session.query(Face).filter(Face.detector_score > 0).all()
        embeddings = []

        for face in faces:
            try:
                embedding = np.load(face.embedding_path)
                bbox = face.bbox
                if isinstance(bbox, list):
                    bbox = bbox
                embeddings.append((face.id, embedding, face.detector_score, bbox))
            except Exception as e:
                logger.error(f"Failed to load embedding for face {face.id}: {e}")

        logger.info(f"Loaded {len(embeddings)} face embeddings")
        return embeddings

    def _calculate_cosine_similarity(self, emb1: np.ndarray, emb2: np.ndarray) -> float:
        norm1 = np.linalg.norm(emb1)
        norm2 = np.linalg.norm(emb2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(emb1, emb2) / (norm1 * norm2)

    def _build_similarity_graph(
        self, embeddings: List[Tuple[int, np.ndarray, float, List[int]]]
    ) -> Dict[int, Set[int]]:
        graph: Dict[int, Set[int]] = {}
        face_data = {
            face_id: (emb, score, bbox) for face_id, emb, score, bbox in embeddings
        }
        face_ids = list(face_data.keys())
        n = len(face_ids)

        logger.info(f"Building similarity graph with {n} faces...")
        logger.info(f"Threshold: {self.threshold}")

        for i in range(n):
            face_id_i = face_ids[i]
            if face_id_i not in graph:
                graph[face_id_i] = set()

            for j in range(i + 1, n):
                face_id_j = face_ids[j]
                emb_i = face_data[face_id_i][0]
                emb_j = face_data[face_id_j][0]

                sim = self._calculate_cosine_similarity(emb_i, emb_j)

                if sim >= self.threshold:
                    graph[face_id_i].add(face_id_j)
                    if face_id_j not in graph:
                        graph[face_id_j] = set()
                    graph[face_id_j].add(face_id_i)

        logger.info(f"Built graph with {len(graph)} nodes")
        return graph

    def _find_connected_components(self, graph: Dict[int, Set[int]]) -> List[Set[int]]:
        visited: Set[int] = set()
        components: List[Set[int]] = []

        for node in graph:
            if node not in visited:
                component = self._dfs_component(node, graph, visited)
                components.append(component)

        logger.info(f"Found {len(components)} connected components")
        return components

    def _dfs_component(
        self, node: int, graph: Dict[int, Set[int]], visited: Set[int]
    ) -> Set[int]:
        component = set()
        stack = [node]

        while stack:
            current = stack.pop()
            if current in visited:
                continue

            visited.add(current)
            component.add(current)

            for neighbor in graph.get(current, set()):
                if neighbor not in visited:
                    stack.append(neighbor)

        return component

    def _clear_existing_persons(self):
        self.session.query(PersonFace).delete()
        self.session.query(PersonImage).delete()
        self.session.query(Person).delete()
        self.session.commit()

        for person_dir in persons_dir.iterdir():
            if person_dir.is_dir():
                shutil.rmtree(person_dir)

        for preview_file in previews_dir.iterdir():
            if preview_file.is_file():
                preview_file.unlink()

        logger.info("Cleared existing person data")

    def _create_persons_from_components(
        self,
        components: List[Set[int]],
        embeddings: List[Tuple[int, np.ndarray, float, List[int]]],
    ):
        face_info = {
            face_id: {"score": score, "bbox": bbox}
            for face_id, emb, score, bbox in embeddings
        }

        person_code_counter = 1
        persons_created = []

        for component in components:
            if not component:
                continue

            person_code = f"Person_{person_code_counter}"
            person_code_counter += 1

            best_face_id = self._find_best_face_in_component(component, face_info)

            preview_path = self._generate_preview(best_face_id)

            person = Person(
                person_code=person_code,
                preview_path=str(preview_path),
                face_count=len(component),
                image_count=0,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )

            self.session.add(person)
            self.session.commit()
            self.session.refresh(person)

            persons_created.append((person, component))

            logger.info(
                f"Created {person_code} with {len(component)} face(s), "
                f"preview from face {best_face_id}"
            )

        return persons_created

    def _find_best_face_in_component(
        self, component: Set[int], face_info: Dict[int, Dict[str, Any]]
    ) -> int:
        best_face_id = None
        best_score = -1.0

        for face_id in component:
            face = self.session.query(Face).get(face_id)
            if not face:
                continue

            bbox = face.bbox
            if isinstance(bbox, list):
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                area = width * height
            else:
                area = 0

            score = face.detector_score * area

            if score > best_score:
                best_score = score
                best_face_id = face_id

        return best_face_id

    def _generate_preview(self, face_id: int) -> Path:
        face = self.session.query(Face).get(face_id)
        if not face:
            raise ValueError(f"Face {face_id} not found")

        crop_source = Path(face.crop_path)
        preview_path = previews_dir / f"{face_id}_preview.jpg"

        if crop_source.exists():
            shutil.copy2(crop_source, preview_path)
        else:
            raise ValueError(f"Crop not found: {crop_source}")

        return preview_path

    def _link_person_faces_and_images(self, persons_created):
        for person, component in persons_created:
            images_in_person = set()

            for face_id in component:
                person_face = PersonFace(
                    person_id=person.id,
                    face_id=face_id,
                    added_at=datetime.now(timezone.utc),
                )
                self.session.add(person_face)

                face = self.session.query(Face).get(face_id)
                if face:
                    images_in_person.add(face.image_id)

            for image_id in images_in_person:
                person_image = PersonImage(
                    person_id=person.id,
                    image_id=image_id,
                    face_count_in_image=0,
                    added_at=datetime.now(timezone.utc),
                )
                self.session.add(person_image)

            person.image_count = len(images_in_person)
            self.session.commit()

            logger.info(
                f"Linked {person.person_code}: {len(component)} faces, "
                f"{len(images_in_person)} images"
            )

    def _materialize_person_images(self, persons_created):
        for person, component in persons_created:
            person_dir = persons_dir / person.person_code
            person_dir.mkdir(parents=True, exist_ok=True)

            copied_files = set()

            for face_id in component:
                face = self.session.query(Face).get(face_id)
                if not face:
                    continue

                source_image = self.session.query(SourceImage).get(face.image_id)
                if not source_image:
                    continue

                source_path = Path(source_image.file_path)
                if not source_path.exists():
                    logger.warning(f"Source image not found: {source_path}")
                    continue

                dest_path = person_dir / source_path.name

                if dest_path.exists():
                    counter = 1
                    while dest_path.exists():
                        stem = source_path.stem
                        suffix = source_path.suffix
                        dest_path = person_dir / f"{stem}_{counter}{suffix}"
                        counter += 1

                try:
                    shutil.copy2(source_path, dest_path)
                    copied_files.add(str(source_path))
                    logger.debug(f"Copied {source_path.name} to {person.person_code}")
                except Exception as e:
                    logger.error(f"Failed to copy {source_path}: {e}")

            logger.info(
                f"Materialized {person.person_code}: "
                f"{len(copied_files)} images copied to {person_dir}"
            )

    def update_person_previews(self):
        persons = self.session.query(Person).all()

        for person in persons:
            person_faces = (
                self.session.query(PersonFace).filter_by(person_id=person.id).all()
            )

            if not person_faces:
                continue

            best_face_id = self._find_best_face_in_person(person_faces)

            if best_face_id:
                new_preview_path = self._generate_preview(best_face_id)
                old_preview_path = Path(person.preview_path)

                if old_preview_path.exists() and old_preview_path != new_preview_path:
                    old_preview_path.unlink()

                person.preview_path = str(new_preview_path)
                person.updated_at = datetime.now(timezone.utc)

        self.session.commit()
        logger.info("Updated person previews")

    def _find_best_face_in_person(self, person_faces: List[PersonFace]) -> int:
        best_face_id = None
        best_score = -1.0

        for person_face in person_faces:
            face = self.session.query(Face).get(person_face.face_id)
            if not face:
                continue

            bbox = face.bbox
            if isinstance(bbox, list):
                width = bbox[2] - bbox[0]
                height = bbox[3] - bbox[1]
                area = width * height
            else:
                area = 0

            score = face.detector_score * area

            if score > best_score:
                best_score = score
                best_face_id = face.id

        return best_face_id

    def cluster_faces(self, clear_existing: bool = True) -> Dict[str, int]:
        stats = {
            "total_faces": 0,
            "persons_created": 0,
            "total_person_faces": 0,
            "total_person_images": 0,
        }

        try:
            if clear_existing:
                self._clear_existing_persons()

            embeddings = self._load_face_embeddings()
            stats["total_faces"] = len(embeddings)

            if stats["total_faces"] == 0:
                logger.warning("No faces to cluster")
                return stats

            graph = self._build_similarity_graph(embeddings)
            components = self._find_connected_components(graph)

            persons_created = self._create_persons_from_components(
                components, embeddings
            )
            stats["persons_created"] = len(persons_created)

            self._link_person_faces_and_images(persons_created)
            self._materialize_person_images(persons_created)

            for _, component in persons_created:
                stats["total_person_faces"] += len(component)

            stats["total_person_images"] = sum(
                p.image_count for p, _ in persons_created
            )

            logger.info("=" * 60)
            logger.info("Clustering completed successfully")
            logger.info(f"Total faces processed: {stats['total_faces']}")
            logger.info(f"Persons created: {stats['persons_created']}")
            logger.info(f"Total person-face links: {stats['total_person_faces']}")
            logger.info(f"Total person-image links: {stats['total_person_images']}")
            logger.info("=" * 60)

            logger.info("Aggregating attributes for persons...")
            estimator = AttributeEstimator()
            attr_stats = estimator.update_person_attributes()
            estimator.cleanup()
            logger.info(
                f"Attribute aggregation: {attr_stats['updated_persons']} persons updated"
            )

            return stats

        except Exception as e:
            logger.error(f"Clustering failed: {e}", exc_info=True)
            self.session.rollback()
            raise

    def cleanup(self):
        self.session.close()
