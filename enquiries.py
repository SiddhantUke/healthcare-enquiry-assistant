"""Approval inbox store for the Healthcare Enquiry Assistant.

Every enquiry that comes in through POST /enquiry is saved here
with its LLM classification and LLM draft, with status pending.
A human reviewer then approves or rejects it. Only an approved
enquiry is marked as sent. Nothing is auto-sent.

Tables live in the same clinic.db as beds and patients.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "clinic.db"


def init_enquiries(db_path: Path | str = DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS enquiries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                message TEXT NOT NULL,
                channel TEXT NOT NULL,
                consent INTEGER NOT NULL DEFAULT 0,
                category TEXT NOT NULL,
                confidence REAL NOT NULL,
                escalate INTEGER NOT NULL DEFAULT 0,
                assigned_to TEXT NOT NULL,
                follow_up_due TEXT,
                sources TEXT NOT NULL,
                draft_reply TEXT NOT NULL,
                draft_source TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'approved', 'rejected')),
                reviewer TEXT,
                reviewed_at TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS enquiry_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                enquiry_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                reviewer TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def add_enquiry(name, message, channel, consent, classification, sources, draft_reply, draft_source, db_path: Path | str = DB_PATH) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO enquiries
            (name, message, channel, consent, category, confidence, escalate,
             assigned_to, follow_up_due, sources, draft_reply, draft_source, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                name, message, channel, int(consent),
                classification.category.value, classification.confidence,
                int(classification.escalate), classification.assigned_to,
                classification.follow_up_due, json.dumps(sources),
                draft_reply, draft_source, now,
            ),
        )
        enquiry_id = cur.lastrowid
        conn.execute(
            "INSERT INTO enquiry_audit (enquiry_id, action, reviewer, created_at) VALUES (?, 'created', NULL, ?)",
            (enquiry_id, now),
        )
        conn.commit()
    finally:
        conn.close()
    return get_enquiry(enquiry_id, db_path)


def get_enquiry(enquiry_id: int, db_path: Path | str = DB_PATH) -> dict | None:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM enquiries WHERE id = ?", (enquiry_id,)).fetchone()
        if not row:
            return None
        item = dict(row)
        item["sources"] = json.loads(item["sources"])
        item["consent"] = bool(item["consent"])
        item["escalate"] = bool(item["escalate"])
        return item
    finally:
        conn.close()


def list_enquiries(status: str | None = None, db_path: Path | str = DB_PATH) -> list[dict]:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        if status:
            rows = conn.execute(
                "SELECT * FROM enquiries WHERE status = ? ORDER BY id", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM enquiries ORDER BY id").fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item["sources"] = json.loads(item["sources"])
            item["consent"] = bool(item["consent"])
            item["escalate"] = bool(item["escalate"])
            items.append(item)
        return items
    finally:
        conn.close()


def review_enquiry(enquiry_id: int, action: str, reviewer: str, db_path: Path | str = DB_PATH) -> dict | None:
    if action not in ("approved", "rejected"):
        raise ValueError("action must be approved or rejected")
    if not (reviewer or "").strip():
        raise ValueError("reviewer name is required")
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "UPDATE enquiries SET status = ?, reviewer = ?, reviewed_at = ? WHERE id = ? AND status = 'pending'",
            (action, reviewer, now, enquiry_id),
        )
        conn.execute(
            "INSERT INTO enquiry_audit (enquiry_id, action, reviewer, created_at) VALUES (?, ?, ?, ?)",
            (enquiry_id, action, reviewer, now),
        )
        conn.commit()
    finally:
        conn.close()
    return get_enquiry(enquiry_id, db_path)


if __name__ == "__main__":
    init_enquiries()
    print("enquiries table ready")
