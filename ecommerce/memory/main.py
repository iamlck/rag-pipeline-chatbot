import sqlite3
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Conversation Memory Service")

DB_PATH = Path("/data/conversations.db")


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS turns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            query TEXT NOT NULL,
            answer TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    return connection


class Turn(BaseModel):
    session_id: str
    query: str
    answer: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/history/{session_id}")
def get_history(session_id: str):
    connection = get_connection()
    rows = connection.execute(
        "SELECT query, answer, created_at FROM turns WHERE session_id = ? ORDER BY id ASC",
        (session_id,),
    ).fetchall()
    connection.close()
    return {
        "turns": [
            {"query": row[0], "answer": row[1], "created_at": row[2]} for row in rows
        ]
    }


@app.post("/turn")
def save_turn(turn: Turn):
    connection = get_connection()
    connection.execute(
        "INSERT INTO turns (session_id, query, answer) VALUES (?, ?, ?)",
        (turn.session_id, turn.query, turn.answer),
    )
    connection.commit()
    connection.close()
    return {"status": "saved"}
