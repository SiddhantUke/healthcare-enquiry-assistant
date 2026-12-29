"""Private staff email reminders for the Healthcare Enquiry Assistant.

When an enquiry is saved, a reminder is created in SQLite with
only the enquiry number, category, and follow-up due time.
No patient name, message, or contact details are stored in
the reminder, and none are sent in the email.

Sending is free with a Gmail account: Gmail SMTP, no paid
service. The sender login and the staff address come only
from environment variables, never from the code, never from
chat, and never from the UI:

    STAFF_EMAIL      - who the reminder goes to, e.g. your own email
    SMTP_USER        - the Gmail address that sends it
    SMTP_PASSWORD    - a Gmail app password, not your normal password
    SMTP_HOST        - default smtp.gmail.com
    SMTP_PORT        - default 587

If those are not set, send_staff_email returns sent=False
with reason "email not configured" and the reminder stays
queued in the database. It never claims an email was sent
when it was not.
"""

from __future__ import annotations

import os
import smtplib
import sqlite3
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

DB_PATH = Path(__file__).parent / "clinic.db"


def init_reminders(db_path: Path | str = DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                enquiry_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                due_at TEXT,
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK (status IN ('queued', 'sent', 'failed')),
                created_at TEXT NOT NULL,
                sent_at TEXT
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def add_reminder(enquiry_id: int, kind: str, due_at: str | None, db_path: Path | str = DB_PATH) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute(
            "INSERT INTO reminders (enquiry_id, kind, due_at, status, created_at) VALUES (?, ?, ?, 'queued', ?)",
            (enquiry_id, kind, due_at, now),
        )
        reminder_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()
    return get_reminder(reminder_id, db_path)


def get_reminder(reminder_id: int, db_path: Path | str = DB_PATH) -> dict | None:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (reminder_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_reminders(status: str | None = None, db_path: Path | str = DB_PATH) -> list[dict]:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        if status:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE status = ? ORDER BY id", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM reminders ORDER BY id").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def _mark(reminder_id: int, status: str, db_path: Path | str = DB_PATH) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        if status == "sent":
            conn.execute(
                "UPDATE reminders SET status = ?, sent_at = ? WHERE id = ?",
                (status, now, reminder_id),
            )
        else:
            conn.execute(
                "UPDATE reminders SET status = ? WHERE id = ?",
                (status, reminder_id),
            )
        conn.commit()
    finally:
        conn.close()


def send_staff_email(enquiry: dict, reminder_id: int | None = None, db_path: Path | str = DB_PATH) -> dict:
    """Send the staff reminder email for one enquiry.

    The email contains only the enquiry number, category, and
    follow-up due time. No patient name, message, or contact.
    Returns {"sent": True} or {"sent": False, "reason": ...}.
    """
    staff_email = os.environ.get("STAFF_EMAIL", "").strip()
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    # Gmail shows an app password as 4 groups with spaces,
    # like "abcd efgh ijkl mnop". Gmail login needs it with
    # no spaces, so remove them here. Never print this value.
    smtp_password = os.environ.get("SMTP_PASSWORD", "").replace(" ", "").strip()
    if not staff_email or not smtp_user or not smtp_password:
        return {"sent": False, "reason": "email not configured: set STAFF_EMAIL, SMTP_USER and SMTP_PASSWORD in .env"}
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("SMTP_PORT", "587"))

    msg = EmailMessage()
    msg["Subject"] = f"Enquiry #{enquiry['id']} needs review — {enquiry['category']}"
    msg["From"] = smtp_user
    msg["To"] = staff_email
    msg.set_content(
        "A new enquiry needs human review.\n\n"
        f"Enquiry number: {enquiry['id']}\n"
        f"Category: {enquiry['category']}\n"
        f"Follow up by: {enquiry.get('follow_up_due')}\n"
        f"Status: {enquiry.get('status')}\n\n"
        "Open the approval inbox to review it. "
        "No patient details are included in this email."
    )
    try:
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
    except Exception as exc:
        if reminder_id is not None:
            _mark(reminder_id, "failed", db_path)
        return {"sent": False, "reason": str(exc)}
    if reminder_id is not None:
        _mark(reminder_id, "sent", db_path)
    return {"sent": True}


if __name__ == "__main__":
    init_reminders()
    print("reminders table ready")
