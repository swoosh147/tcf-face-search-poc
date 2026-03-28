import asyncio
import unittest

from starlette.requests import Request

from app.db import SessionLocal, Person, init_db
from app.web.routes import person_detail


class PersonDetailRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.person_code = "Person_Test_Detail"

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

    def test_person_detail_renders_existing_person(self):
        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": f"/persons/{self.person_code}",
                "headers": [],
                "query_string": b"",
                "client": ("testclient", 50000),
                "server": ("testserver", 80),
                "scheme": "http",
            }
        )

        response = asyncio.run(person_detail(request, self.person_code))

        self.assertEqual(response.status_code, 200)
        self.assertIn(self.person_code, response.body.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
