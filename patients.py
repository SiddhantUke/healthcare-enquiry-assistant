"""Patient records for the Enquiry Assistant demo.

Stores the patient data collected for a bed / enquiry flow:
name, age group, contact, department, doctor if any, urgency,
channel, consent for follow-up, and the bed they were given, if any.

All data here is fictional demo data entered by staff in the demo.
This project has no real patients and no connection to a real
hospital system. Patient records are staff-only: they are never
returned by /search and never auto-sent anywhere. A name is
required; contact is kept only if the patient gave consent.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "clinic.db"

URGENT = ("low", "medium", "high", "emergency")

# Fictional demo patients only, never real patient data.
SEED_PATIENTS = [
    # (name, age_group, contact, department, doctor, urgency, channel, consent, bed_number)
    ("Rahul Deshmukh", "adult", "98XXXXXXXX", "Orthopaedics", "Dr. Meera Shah", "high", "phone", 1, "ICU-01"),
    ("Priya Nair", "adult", "97XXXXXXXX", "Paediatrics", "Dr. Anil Rao", "high", "website", 1, "ICU-02"),
    ("Amit Joshi", "senior", "96XXXXXXXX", "General Medicine", "Dr. Kavita Patil", "medium", "walk_in", 0, "GEN-01"),
]


def init_patients(db_path: Path | str = DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                age_group TEXT,
                contact TEXT,
                department TEXT,
                doctor TEXT,
                urgency TEXT NOT NULL DEFAULT 'medium'
                    CHECK (urgency IN ('low', 'medium', 'high', 'emergency')),
                channel TEXT NOT NULL DEFAULT 'website',
                consent INTEGER NOT NULL DEFAULT 0,
                bed_number TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        for name, age_group, contact, department, doctor, urgency, channel, consent, bed_number in SEED_PATIENTS:
            conn.execute(
                """
                INSERT OR IGNORE INTO patients
                (id, name, age_group, contact, department, doctor, urgency, channel, consent, bed_number, created_at)
                VALUES ((SELECT id FROM patients WHERE name = ? AND bed_number = ?), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name, bed_number,
                    name, age_group, contact, department, doctor, urgency, channel, consent, bed_number,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        conn.commit()
    finally:
        conn.close()


def add_patient(
    name: str,
    age_group: str | None = None,
    contact: str | None = None,
    department: str | None = None,
    doctor: str | None = None,
    urgency: str = "medium",
    channel: str = "website",
    consent: bool = False,
    bed_number: str | None = None,
    db_path: Path | str = DB_PATH,
) -> dict:
    """Store one patient record and return it with its new id."""
    name = (name or "").strip()
    if not name:
        raise ValueError("patient name is required")
    urgency = urgency.lower()
    if urgency not in URGENT:
        raise ValueError("urgency must be low, medium, high, or emergency")
    if not consent:
        contact = None

    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO patients
            (name, age_group, contact, department, doctor, urgency, channel, consent, bed_number, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, age_group, contact, department, doctor, urgency, channel, int(consent), bed_number, now),
        )
        conn.commit()
        patient_id = cur.lastrowid
    finally:
        conn.close()
    return {
        "id": patient_id,
        "name": name,
        "age_group": age_group,
        "contact": contact,
        "department": department,
        "doctor": doctor,
        "urgency": urgency,
        "channel": channel,
        "consent": consent,
        "bed_number": bed_number,
        "created_at": now,
    }


def list_patients(db_path: Path | str = DB_PATH) -> list[dict]:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM patients ORDER BY id").fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_patient(patient_id: int, db_path: Path | str = DB_PATH) -> dict | None:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


if __name__ == "__main__":
    init_patients()
    print("seeded patients:", list_patients())
