import pytest
from fastapi.testclient import TestClient
from main import app, todos

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset():
    todos.clear()
    yield
    todos.clear()


def make(title="Buy milk", description="Semi-skimmed") -> dict:
    r = client.post("/todos", json={"title": title, "description": description})
    assert r.status_code == 201
    return r.json()


# ── POST /todos ───────────────────────────────────────────────────────────────
class TestCreate:
    def test_happy_path(self):
        body = make("Learn FastAPI", "Read the docs")
        assert body["title"] == "Learn FastAPI"
        assert body["description"] == "Read the docs"
        assert body["completed"] is False
        assert "id" in body
        assert "createdAt" in body

    def test_description_optional(self):
        r = client.post("/todos", json={"title": "No desc"})
        assert r.status_code == 201
        assert r.json()["description"] == ""

    def test_missing_title_is_422(self):
        assert client.post("/todos", json={}).status_code == 422

    def test_blank_title_is_422(self):
        assert client.post("/todos", json={"title": "  "}).status_code == 422

    def test_title_whitespace_stripped(self):
        assert make("  Trim  ")["title"] == "Trim"

    def test_unique_ids(self):
        ids = {make(f"T{i}")["id"] for i in range(5)}
        assert len(ids) == 5


# ── GET /todos ────────────────────────────────────────────────────────────────
class TestList:
    def test_empty(self):
        r = client.get("/todos")
        assert r.status_code == 200
        assert r.json() == []

    def test_all_returned(self):
        make("A"); make("B")
        assert len(client.get("/todos").json()) == 2

    def test_insertion_order(self):
        for t in ("X", "Y", "Z"):
            make(t)
        assert [t["title"] for t in client.get("/todos").json()] == ["X", "Y", "Z"]


# ── GET /todos/:id ────────────────────────────────────────────────────────────
class TestGet:
    def test_found(self):
        todo = make()
        r = client.get(f"/todos/{todo['id']}")
        assert r.status_code == 200
        assert r.json()["id"] == todo["id"]

    def test_not_found_is_404(self):
        assert client.get("/todos/missing").status_code == 404


# ── PUT /todos/:id ────────────────────────────────────────────────────────────
class TestUpdate:
    def test_update_title(self):
        todo = make("Old")
        r = client.put(f"/todos/{todo['id']}", json={"title": "New"})
        assert r.status_code == 200
        assert r.json()["title"] == "New"

    def test_mark_complete(self):
        todo = make()
        r = client.put(f"/todos/{todo['id']}", json={"completed": True})
        assert r.json()["completed"] is True

    def test_partial_update_preserves_fields(self):
        todo = make("Keep", "Keep desc")
        client.put(f"/todos/{todo['id']}", json={"completed": True})
        body = client.get(f"/todos/{todo['id']}").json()
        assert body["title"] == "Keep"
        assert body["description"] == "Keep desc"

    def test_blank_title_is_422(self):
        todo = make()
        assert client.put(f"/todos/{todo['id']}", json={"title": " "}).status_code == 422

    def test_not_found_is_404(self):
        assert client.put("/todos/ghost", json={"title": "x"}).status_code == 404


# ── DELETE /todos/:id ─────────────────────────────────────────────────────────
class TestDelete:
    def test_delete_returns_204(self):
        todo = make()
        assert client.delete(f"/todos/{todo['id']}").status_code == 204

    def test_deleted_todo_gone(self):
        todo = make()
        client.delete(f"/todos/{todo['id']}")
        assert client.get(f"/todos/{todo['id']}").status_code == 404

    def test_not_found_is_404(self):
        assert client.delete("/todos/ghost").status_code == 404

    def test_deletes_correct_item(self):
        a, b, c = make("A"), make("B"), make("C")
        client.delete(f"/todos/{b['id']}")
        titles = [t["title"] for t in client.get("/todos").json()]
        assert titles == ["A", "C"]