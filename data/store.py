"""Storage boundary. Only completed weeks are visible to the advisor."""

import os
import sqlite3
from contextlib import contextmanager
from dataclasses import astuple
from pathlib import Path

from data.generate import Student, Week, generate

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def database(path=None):
    if path is None:
        path = Path(os.environ.get("EARLY_ALERT_DB", ROOT / "local" / "synthetic.sqlite"))
        path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    try:
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        with db:
            # Serialize first-time initialization across simultaneous browser sessions.
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM students LIMIT 1").fetchone():
                for student, history in generate():
                    db.execute(
                        "INSERT INTO students(student_id, course) VALUES (?, ?)", astuple(student)
                    )
                    db.executemany(
                        "INSERT INTO observations VALUES (?, ?, ?, ?, ?, ?, ?)",
                        [(student.student_id, *astuple(row)) for row in history],
                    )
        yield db
    finally:
        db.close()


def snapshot(db, week):
    """Return histories in chronological order with a hard upper bound in SQL."""
    result = {}
    for sid, course, *values in db.execute(
        """SELECT student_id, course, week, logins, minutes, attended, submission, score
           FROM observations JOIN students USING(student_id)
           WHERE week <= ? ORDER BY student_id, week""",
        (week,),
    ):
        result.setdefault(Student(sid, course), []).append(Week(*values))
    return result


def log_contact(db, sid, week, action, channel, capacity=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if capacity is not None:
            used = db.execute("SELECT COUNT(*) FROM contacts WHERE week=?", (week,)).fetchone()[0]
            if used >= capacity:
                return False
        cursor = db.execute(
            """INSERT INTO contacts(student_id, week, action, channel)
               VALUES (?, ?, ?, ?) ON CONFLICT(student_id, week) DO NOTHING""",
            (sid, week, action, channel),
        )
    return cursor.rowcount == 1


def contact_history(db, week):
    logs = {}
    for sid, *entry in db.execute(
        """SELECT student_id, week, action, channel, contacted_at
           FROM contacts WHERE week <= ? ORDER BY week DESC, contacted_at DESC""",
        (week,),
    ):
        logs.setdefault(sid, []).append(entry)
    return logs
