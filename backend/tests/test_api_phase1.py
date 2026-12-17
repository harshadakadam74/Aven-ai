import unittest

from app.api.main import create_app
from app.core.config import Settings
from app.database.store import Store


class ApiPhase1Tests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.settings = Settings(api_key="test-api-key-at-least-16")
        self.app = create_app(self.settings, store=self.store)

    def tearDown(self):
        self.store.close()

    def _route(self, path: str):
        for route in self.app.routes:
            if getattr(route, "path", None) == path:
                return route
        self.fail(f"Route not found: {path}")

    def test_phase1_routes_are_registered(self):
        for path in ("/", "/health", "/api/v1/health", "/api/v1/system/info"):
            self.assertIsNotNone(self._route(path))

    def test_root_identifies_app_and_languages(self):
        endpoint = self._route("/").endpoint
        response = endpoint()
        self.assertEqual(response["app"], "Aven AI")
        self.assertEqual(response["status"], "online")
        self.assertIn("Marathi", response["supported_languages"])

    def test_phase1_health_response(self):
        endpoint = self._route("/api/v1/health").endpoint
        response = endpoint()
        self.assertEqual(response["app"], "Aven AI")
        self.assertEqual(response["status"], "healthy")
        self.assertEqual(response["backend"], "FastAPI")
        self.assertIn("English", response["supported_languages"])

    def test_phase1_system_info_response(self):
        endpoint = self._route("/api/v1/system/info").endpoint
        response = endpoint()
        self.assertEqual(response["app"], "Aven AI")
        self.assertEqual(response["status"], "healthy")
        self.assertIn("timestamp", response)
        self.assertIn("python", response)
        self.assertEqual(
            response["supported_languages"],
            ["English", "Hindi", "Marathi", "Urdu"],
        )


if __name__ == "__main__":
    unittest.main()
