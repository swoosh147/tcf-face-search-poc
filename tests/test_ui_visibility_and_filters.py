import asyncio
import unittest
from types import SimpleNamespace

from starlette.requests import Request

from app.web.routes import _parse_optional_int, person_list
from app.web.templates_engine import templates


class UiVisibilityAndFiltersTests(unittest.TestCase):
    @staticmethod
    def _request(path: str = "/") -> Request:
        return Request(
            {
                "type": "http",
                "method": "GET",
                "path": path,
                "headers": [],
                "query_string": b"",
                "client": ("testclient", 50000),
                "server": ("testserver", 80),
                "scheme": "http",
            }
        )

    def test_parse_optional_int_accepts_empty_string(self):
        self.assertIsNone(_parse_optional_int(""))

    def test_parse_optional_int_converts_number(self):
        self.assertEqual(_parse_optional_int("42"), 42)

    def test_person_list_accepts_empty_query_values(self):
        response = asyncio.run(
            person_list(
                self._request("/?min_age=&max_age=&glasses=yes&beard="),
                min_age="",
                max_age="",
                glasses="yes",
                beard="",
            )
        )

        self.assertEqual(response.status_code, 200)

    def test_person_list_template_hides_age_and_gender(self):
        html = templates.get_template("person_list.html").render(
            {
                "request": self._request(),
                "persons": [
                    SimpleNamespace(
                        person_code="Person_1",
                        preview_path="artifacts/previews/1_preview.jpg",
                        image_count=2,
                        glasses_estimate="yes",
                        beard_estimate="no",
                    )
                ],
                "glasses": None,
                "beard": None,
            }
        )

        self.assertNotIn("Age:", html)
        self.assertNotIn("Gender:", html)
        self.assertNotIn("Age (est):", html)
        self.assertNotIn("Gender (est):", html)
        self.assertIn("Glasses (est):", html)

    def test_person_detail_template_hides_age_and_gender(self):
        html = templates.get_template("person_detail.html").render(
            {
                "request": self._request("/persons/Person_1"),
                "person": SimpleNamespace(
                    person_code="Person_1",
                    preview_path="artifacts/previews/1_preview.jpg",
                    glasses_estimate="yes",
                    beard_estimate="no",
                    face_count=1,
                    image_count=2,
                    person_images=[],
                ),
            }
        )

        self.assertNotIn("<label>Age:</label>", html)
        self.assertNotIn("<label>Gender:</label>", html)
        self.assertIn("<label>Glasses:</label>", html)

    def test_search_results_template_hides_age_and_gender(self):
        html = templates.get_template("search_results.html").render(
            {
                "request": self._request("/search"),
                "result": {
                    "success": True,
                    "threshold": 0.74,
                    "results": [
                        {
                            "person_code": "Person_1",
                            "preview_path": "artifacts/previews/1_preview.jpg",
                            "score": 0.91,
                            "image_count": 2,
                            "glasses_estimate": "yes",
                            "beard_estimate": "no",
                        }
                    ],
                },
            }
        )

        self.assertNotIn("Age (est):", html)
        self.assertNotIn("Gender (est):", html)
        self.assertIn("Glasses (est):", html)


if __name__ == "__main__":
    unittest.main()
