from pathlib import Path
from typing import Optional
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    JSON,
    ForeignKey,
    DateTime,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from app.config import data_dir

DATABASE_URL = f"sqlite:///{data_dir}/app.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class SourceImage(Base):
    __tablename__ = "source_images"

    id = Column(Integer, primary_key=True, index=True)
    file_path = Column(String, unique=True, index=True, nullable=False)
    file_hash = Column(String, index=True)
    width = Column(Integer)
    height = Column(Integer)
    format = Column(String)
    processed_at = Column(DateTime, nullable=True)
    error_message = Column(String, nullable=True)
    face_count = Column(Integer, default=0)

    faces = relationship(
        "Face", back_populates="source_image", cascade="all, delete-orphan"
    )


class Face(Base):
    __tablename__ = "faces"

    id = Column(Integer, primary_key=True, index=True)
    image_id = Column(Integer, ForeignKey("source_images.id"), nullable=False)
    bbox = Column(JSON, nullable=False)
    landmarks = Column(JSON, nullable=False)
    crop_path = Column(String, nullable=False)
    embedding_path = Column(String, nullable=False)
    detector_score = Column(Float, nullable=False)
    age_estimate = Column(Integer, nullable=True)
    gender_estimate = Column(String, nullable=True)
    glasses_estimate = Column(String, nullable=True)
    beard_estimate = Column(String, nullable=True)
    attribute_confidence = Column(Float, nullable=True)
    processed_at = Column(DateTime, nullable=True)

    source_image = relationship("SourceImage", back_populates="faces")
    person_faces = relationship(
        "PersonFace", back_populates="face", cascade="all, delete-orphan"
    )


class Person(Base):
    __tablename__ = "persons"

    id = Column(Integer, primary_key=True, index=True)
    person_code = Column(String, unique=True, index=True, nullable=False)
    preview_path = Column(String, nullable=False)
    face_count = Column(Integer, default=0)
    image_count = Column(Integer, default=0)

    age_estimate = Column(Integer, nullable=True)
    gender_estimate = Column(String, nullable=True)
    glasses_estimate = Column(String, nullable=True)
    beard_estimate = Column(String, nullable=True)
    age_confidence = Column(Float, nullable=True)
    gender_confidence = Column(Float, nullable=True)
    glasses_confidence = Column(Float, nullable=True)
    beard_confidence = Column(Float, nullable=True)

    created_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=True)

    person_faces = relationship(
        "PersonFace", back_populates="person", cascade="all, delete-orphan"
    )
    person_images = relationship(
        "PersonImage", back_populates="person", cascade="all, delete-orphan"
    )


class PersonFace(Base):
    __tablename__ = "person_faces"

    id = Column(Integer, primary_key=True, index=True)
    person_id = Column(Integer, ForeignKey("persons.id"), nullable=False)
    face_id = Column(Integer, ForeignKey("faces.id"), nullable=False)
    added_at = Column(DateTime, nullable=True)

    person = relationship("Person", back_populates="person_faces")
    face = relationship("Face", back_populates="person_faces")


class PersonImage(Base):
    __tablename__ = "person_images"

    id = Column(Integer, primary_key=True, index=True)
    person_id = Column(Integer, ForeignKey("persons.id"), nullable=False)
    image_id = Column(Integer, ForeignKey("source_images.id"), nullable=False)
    face_count_in_image = Column(Integer, default=0)
    added_at = Column(DateTime, nullable=True)

    person = relationship("Person", back_populates="person_images")
    source_image = relationship("SourceImage")


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    filter_params = Column(JSON, nullable=True)
    person_count = Column(Integer, default=0)
    generated_at = Column(DateTime, nullable=True)
