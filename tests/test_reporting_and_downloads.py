import io
import unittest

from fastapi.testclient import TestClient
from PIL import Image

import app.web.routes as routes
from app.config import artifacts_dir
from app.db import GeneratedReport, Person, SessionLocal, init_db
from app.main import app
from app.services.reporting import ReportGenerator


class ReportingAndDownloadsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

        cls.person_code = "Person_Test_Report"
        cls.person_dir = artifacts_dir / "persons" / cls.person_code
        cls.preview_dir = artifacts_dir / "previews"
        cls.preview_path = cls.preview_dir / f"{cls.person_code}.jpg"
        cls.sample_image_path = cls.person_dir / "sample.jpg"

        cls.person_dir.mkdir(parents=True, exist_ok=True)
        cls.preview_dir.mkdir(parents=True, exist_ok=True)

        image = Image.new("RGB", (64, 64), color="green")
        image.save(cls.sample_image_path)
        image.save(cls.preview_path)

        db = SessionLocal()
        try:
            person = (
                db.query(Person).filter(Person.person_code == cls.person_code).first()
            )
            if not person:
                person = Person(
                    person_code=cls.person_code,
                    preview_path=str(cls.preview_path),
                    face_count=1,
                    image_count=1,
                    age_estimate=30,
                    gender_estimate="male",
                    glasses_estimate="unknown",
                    beard_estimate="unknown",
                )
                db.add(person)
                db.commit()
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        db = SessionLocal()
        try:
            db.query(Person).filter(Person.person_code == cls.person_code).delete(
                synchronize_session=False
            )
            db.commit()
        finally:
            db.close()

        if cls.sample_image_path.exists():
            cls.sample_image_path.unlink()
        if cls.preview_path.exists():
            cls.preview_path.unlink()
        if cls.person_dir.exists():
            cls.person_dir.rmdir()

    def test_generate_search_results_report_saves_file_and_metadata(self):
        generator = ReportGenerator()
        result = {
            "success": True,
            "threshold": 0.74,
            "results": [
                {
                    "person_code": self.person_code,
                    "preview_path": str(self.preview_path),
                    "score": 0.93,
                    "image_count": 1,
                    "age_estimate": 30,
                    "gender_estimate": "male",
                    "glasses_estimate": "unknown",
                    "beard_estimate": "unknown",
                }
            ],
        }
        report_path = generator.generate_search_results_report(
            result, {"threshold": 0.74}
        )

        self.assertTrue(report_path.exists())
        self.assertGreater(report_path.stat().st_size, 0)

        db = SessionLocal()
        try:
            saved_report = (
                db.query(GeneratedReport)
                .filter(GeneratedReport.file_path == str(report_path))
                .first()
            )
            self.assertIsNotNone(saved_report)
            self.assertEqual(saved_report.report_type, "search_results")
            self.assertEqual(saved_report.person_count, 1)
        finally:
            db.close()

        report_path.unlink(missing_ok=True)

    def test_download_person_returns_zip(self):
        response = self.client.get(f"/downloads/person/{self.person_code}")

        self.assertEqual(response.status_code, 200)
        self.assertIn("application/zip", response.headers.get("content-type", ""))

        import zipfile

        with io.BytesIO(response.content) as data:
            with zipfile.ZipFile(data, "r") as archive:
                names = archive.namelist()
                self.assertIn("sample.jpg", names)

    def test_download_search_results_returns_grouped_zip(self):
        routes._search_cache["results"] = {
            "success": True,
            "results": [{"person_code": self.person_code}],
        }

        response = self.client.get("/downloads/search-results")

        self.assertEqual(response.status_code, 200)
        self.assertIn("application/zip", response.headers.get("content-type", ""))

        import zipfile

        with zipfile.ZipFile(io.BytesIO(response.content), "r") as archive:
            self.assertIn(f"{self.person_code}/sample.jpg", archive.namelist())

    def test_temp_archive_cleanup_helper_removes_file(self):
        archive_path = routes._build_zip_archive(
            "temp_test", [(self.sample_image_path, "sample.jpg")]
        )
        self.assertTrue(archive_path.exists())

        routes._cleanup_temp_file(archive_path)
        self.assertFalse(archive_path.exists())

    def test_download_name_sanitization(self):
        self.assertEqual(
            routes._sanitize_download_name("bad:name/?.zip"), "badname.zip"
        )


if __name__ == "__main__":
    unittest.main()
