import os

import psycopg
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

app = FastAPI(title="DevSecOps task list")


def connect():
    return psycopg.connect(
        host="db", dbname="tasks", user="task_api",
        password=os.environ["POSTGRES_PASSWORD"], row_factory=dict_row,
        connect_timeout=3,
    )


class TaskInput(BaseModel):
    title: str = Field(min_length=1, max_length=160, pattern=r"\S")


class Task(TaskInput):
    id: int


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index():
    return ('<title>Task API</title><h1>Task API</h1>'
            '<a href="/docs">Try the API</a> | <a href="/tasks">Tasks</a> | '
            '<a href="/health">Database health</a> | <a href="/openapi.json">Schema</a>')


@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT id FROM tasks LIMIT 1")
    return {"status": "ok"}


@app.post("/tasks", response_model=Task, status_code=201)
def create_task(task: TaskInput):
    with connect() as db:
        return db.execute(
            "INSERT INTO tasks (title) VALUES (%s) RETURNING id, title",
            (task.title,),
        ).fetchone()


@app.get("/tasks", response_model=list[Task])
def list_tasks():
    with connect() as db:
        return db.execute("SELECT id, title FROM tasks ORDER BY id DESC LIMIT 100").fetchall()
