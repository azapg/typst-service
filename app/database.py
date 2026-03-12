from contextlib import contextmanager
from datetime import datetime, timezone
import sqlite3
from typing import TypedDict

from .config import DB_PATH


class TemplateRecord(TypedDict):
    template_id: str
    name: str
    typst_code: str
    created_at: str


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS templates (
                template_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                typst_code TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


@contextmanager
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def insert_template(template_id: str, name: str, typst_code: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO templates (template_id, name, typst_code, created_at) VALUES (?, ?, ?, ?)",
            (template_id, name, typst_code, now),
        )
        conn.commit()


def get_template_code(template_id: str) -> str | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT typst_code FROM templates WHERE template_id = ?",
            (template_id,),
        ).fetchone()
    if row is None:
        return None
    return str(row["typst_code"])


def list_templates() -> list[TemplateRecord]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT template_id, name, typst_code, created_at FROM templates ORDER BY created_at DESC"
        ).fetchall()
    return [TemplateRecord(**dict(row)) for row in rows]


def get_template(template_id: str) -> TemplateRecord | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT template_id, name, typst_code, created_at FROM templates WHERE template_id = ?",
            (template_id,),
        ).fetchone()
    if row is None:
        return None
    return TemplateRecord(**dict(row))


def update_template(template_id: str, name: str, typst_code: str) -> TemplateRecord | None:
    with get_conn() as conn:
        cursor = conn.execute(
            "UPDATE templates SET name = ?, typst_code = ? WHERE template_id = ?",
            (name, typst_code, template_id),
        )
        conn.commit()
    if cursor.rowcount == 0:
        return None
    return get_template(template_id)


def delete_template(template_id: str) -> bool:
    with get_conn() as conn:
        cursor = conn.execute("DELETE FROM templates WHERE template_id = ?", (template_id,))
        conn.commit()
    return cursor.rowcount > 0

