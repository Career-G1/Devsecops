import unittest
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


class TaskApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_index_and_headers(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn('/docs', page.text)
        self.assertEqual(page.headers["X-Content-Type-Options"], "nosniff")

    def test_database_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    def test_create_and_retrieve(self):
        title = f"Coverage test {uuid4()}"
        created = self.client.post("/tasks", json={"title": title})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["title"], title)
        self.assertIn(created.json(), self.client.get("/tasks").json())

    def test_invalid_title(self):
        self.assertEqual(self.client.post("/tasks", json={"title": " "}).status_code, 422)
