import unittest

from fastapi.staticfiles import StaticFiles

from app.config import artifacts_dir, source_dir
from app.main import app


class StaticArtifactsMountTests(unittest.TestCase):
    def test_app_mounts_artifacts_static_files(self):
        mounted_paths = {
            route.path: route.app
            for route in app.routes
            if hasattr(route, "app") and isinstance(route.app, StaticFiles)
        }

        self.assertIn("/artifacts", mounted_paths)
        self.assertEqual(mounted_paths["/artifacts"].directory, str(artifacts_dir))

    def test_app_mounts_source_images_static_files(self):
        mounted_paths = {
            route.path: route.app
            for route in app.routes
            if hasattr(route, "app") and isinstance(route.app, StaticFiles)
        }

        self.assertIn("/tcf", mounted_paths)
        self.assertEqual(mounted_paths["/tcf"].directory, str(source_dir))


if __name__ == "__main__":
    unittest.main()
