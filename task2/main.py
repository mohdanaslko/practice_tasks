from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime, timezone
import uuid

app = FastAPI(title="Todo API", version="1.0.0", description="Simple CRUD API for managing todos")

# ── In-memory storage ─────────────────────────────────────────────────────────
todos: list[dict] = []


# ── Request / Response Schemas ────────────────────────────────────────────────
class TodoCreate(BaseModel):
    title: str
    description: Optional[str] = ""

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title must not be blank")
        return v.strip()


class TodoUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    completed: Optional[bool] = None

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("title must not be blank")
        return v.strip() if v else v


# ── Helper ────────────────────────────────────────────────────────────────────
def find_todo(todo_id: str) -> tuple[int, dict]:
    for i, todo in enumerate(todos):
        if todo["id"] == todo_id:
            return i, todo
    raise HTTPException(status_code=404, detail=f"Todo '{todo_id}' not found")


# ── GET /todos — list all todos ───────────────────────────────────────────────
@app.get("/todos", summary="List all todos")
def list_todos():
    return todos


# ── GET /todos/:id — get a specific todo ──────────────────────────────────────
@app.get("/todos/{todo_id}", summary="Get a todo by ID")
def get_todo(todo_id: str):
    _, todo = find_todo(todo_id)
    return todo


# ── POST /todos — create a todo ───────────────────────────────────────────────
@app.post("/todos", status_code=201, summary="Create a todo")
def create_todo(payload: TodoCreate):
    todo = {
        "id": str(uuid.uuid4()),
        "title": payload.title,
        "description": payload.description,
        "completed": False,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    todos.append(todo)
    return todo


# ── PUT /todos/:id — update a todo ────────────────────────────────────────────
@app.put("/todos/{todo_id}", summary="Update a todo (partial update supported)")
def update_todo(todo_id: str, payload: TodoUpdate):
    idx, todo = find_todo(todo_id)
    if payload.title is not None:
        todo["title"] = payload.title
    if payload.description is not None:
        todo["description"] = payload.description
    if payload.completed is not None:
        todo["completed"] = payload.completed
    todos[idx] = todo
    return todo


# ── DELETE /todos/:id — delete a todo ─────────────────────────────────────────
@app.delete("/todos/{todo_id}", status_code=204, summary="Delete a todo")
def delete_todo(todo_id: str):
    idx, _ = find_todo(todo_id)
    todos.pop(idx)