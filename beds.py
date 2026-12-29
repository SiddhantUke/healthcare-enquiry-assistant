"""Live beds store for the Enquiry Assistant demo.

A staff member records a bed's status and, when it is occupied, the
patient's name. That record is saved in SQLite (clinic.db) at once,
no file editing and no restart.

Patient names here are fictional demo names only. This project has
no real patients and no real hospital data. The requirement it
meets is from the bed-availability flow: for a bed enquiry the
assistant collects the patient's name, age group, department,
doctor if any, and urgency, and the duty manager confirms
availability. A name is stored only on an occupied bed, and it is
cleared when the bed becomes available again.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "clinic.db"

# Fictional demo patients only, never real patient data.
SEED_BEDS = [
    # (bed_number, ward, bed_type, status, patient_name, updated_by)
    ("ICU-01", "ICU", "ICU", "occupied", "Rahul Deshmukh", "duty_manager"),
    ("ICU-02", "ICU", "ICU", "occupied", "Priya Nair", "duty_manager"),
    ("ICU-03", "ICU", "ICU", "available", None, "duty_manager"),
    ("GEN-01", "General Ward", "General", "occupied", "Amit Joshi", "front_desk"),
    ("GEN-02", "General Ward", "General", "available", None, "front_desk"),
    ("GEN-03", "General Ward", "General", "cleaning", None, "front_desk"),
]


def init_db(db_path: Path | str = DB_PATH) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS beds (
                bed_number TEXT PRIMARY KEY,
                ward TEXT NOT NULL,
                bed_type TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('available', 'occupied', 'cleaning')),
                patient_name TEXT,
                updated_by TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bed_audit (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bed_number TEXT NOT NULL,
                status TEXT NOT NULL,
                patient_name TEXT,
                updated_by TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        for bed_number, ward, bed_type, status, patient_name, updated_by in SEED_BEDS:
            conn.execute(
                """
                INSERT OR IGNORE INTO beds
                (bed_number, ward, bed_type, status, patient_name, updated_by, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bed_number,
                    ward,
                    bed_type,
                    status,
                    patient_name,
                    updated_by,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        conn.commit()
    finally:
        conn.close()


def upsert_bed(
    bed_number: str,
    ward: str,
    bed_type: str,
    status: str,
    patient_name: str | None,
    updated_by: str,
    db_path: Path | str = DB_PATH,
) -> dict:
    """Save one bed record. An occupied bed needs a patient name;
    an available or cleaning bed has its patient name cleared."""
    status = status.lower()
    if status not in ("available", "occupied", "cleaning"):
        raise ValueError("status must be available, occupied, or cleaning")
    if status == "occupied" and not (patient_name or "").strip():
        raise ValueError("an occupied bed needs a patient name")
    if status != "occupied":
        patient_name = None

    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO beds
            (bed_number, ward, bed_type, status, patient_name, updated_by, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(bed_number) DO UPDATE SET
                ward = excluded.ward,
                bed_type = excluded.bed_type,
                status = excluded.status,
                patient_name = excluded.patient_name,
                updated_by = excluded.updated_by,
                updated_at = excluded.updated_at
            """,
            (bed_number, ward, bed_type, status, patient_name, updated_by, now),
        )
        conn.execute(
            "INSERT INTO bed_audit (bed_number, status, patient_name, updated_by, updated_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (bed_number, status, patient_name, updated_by, now),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "bed_number": bed_number,
        "ward": ward,
        "bed_type": bed_type,
        "status": status,
        "patient_name": patient_name,
        "updated_by": updated_by,
        "updated_at": now,
    }


def list_beds(db_path: Path | str = DB_PATH) -> list[dict]:
    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM beds ORDER BY bed_type, bed_number"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def available_count(bed_type: str | None = None, db_path: Path | str = DB_PATH) -> int:
    conn = sqlite3.connect(db_path)
    try:
        if bed_type:
            row = conn.execute(
                "SELECT COUNT(*) FROM beds WHERE status = 'available' AND bed_type = ?",
                (bed_type,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT COUNT(*) FROM beds WHERE status = 'available'"
            ).fetchone()
        return row[0]
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print("seeded beds:", list_beds())
    print("available ICU:", available_count("ICU"))
    print("available total:", available_count())
