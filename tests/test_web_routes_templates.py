import io
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from app.db import SessionLocal, Person, init_db
from app.main import app


class _FakeSearcher:
    def __init__(self, result):
        self._result = result

    def search(self, file_bytes, threshold=None):
        return self._result

    def cleanup(self):
        return None


class WebRoutesTemplateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        cls.person_code = "Person_Test_Template"

        db = SessionLocal()
        try:
            person = (
                db.query(Person).filter(Person.person_code == cls.person_code).first()
            )
            if not person:
                person = Person(
                    person_code=cls.person_code,
                    preview_path="artifacts/previews/nonexistent.jpg",
                    face_count=1,
                    image_count=1,
                    gender_estimate="unknown",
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

    @staticmethod
    def _image_bytes():
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), color="blue").save(buf, format="JPEG")
        return buf.getvalue()

    def test_person_list_page_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("All Persons", response.text)

    def test_search_form_page_renders(self):
        response = self.client.get("/search")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Search by Face", response.text)

    def test_search_results_template_renders_error_state(self):
        fake_result = {
            "success": False,
            "error": "No faces detected in the uploaded image",
            "face_count": 0,
        }
        with patch(
            "app.web.routes.FaceSearcher", return_value=_FakeSearcher(fake_result)
        ):
            response = self.client.post(
                "/search",
                files={"file": ("query.jpg", self._image_bytes(), "image/jpeg")},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("No faces detected", response.text)


if __name__ == "__main__":
    unittest.main()
