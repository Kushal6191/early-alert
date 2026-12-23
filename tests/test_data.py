import sqlite3

import pytest

from data.generate import LEARNERS, WEEKS, generate
from data.store import contact_history, database, log_contact, snapshot


def test_seed_is_local_and_repeatable():
    a = list(generate(42, 5))
    assert a == list(generate(42, 5))
    assert a != list(generate(43, 5))


def test_term_invariants():
    roster = dict(generate())
    assert len({s.student_id for s in roster}) == LEARNERS == 600
    for history in roster.values():
        assert [w.week for w in history] == list(range(1, WEEKS + 1))
        for w in history:
            assert 0 <= w.attended <= 2
            assert w.minutes >= 0 and w.logins >= 0
            assert (w.score is None) == (w.submission == "missed")
            assert w.score is None or 0 <= w.score <= 100


def test_loader_does_not_duplicate_or_erase_contacts(tmp_path):
    path = tmp_path / "test.sqlite"
    with database(path) as db:
        assert log_contact(db, "S0001", 8, "Advisor meeting", "Phone")
        assert not log_contact(db, "S0001", 8, "Email nudge", "Email")
        assert not contact_history(db, 7)
    with database(path) as db:
        assert db.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 8400
        assert db.execute("SELECT DISTINCT source FROM students").fetchall() == [("synthetic",)]
        assert contact_history(db, 9)["S0001"][0][:3] == [8, "Advisor meeting", "Phone"]
        assert log_contact(db, "S0001", 9, "Email nudge", "Email")
        assert len(contact_history(db, 9)["S0001"]) == 2


def test_cutoff_and_foreign_key():
    with database(":memory:") as db:
        rows = snapshot(db, 8)
        assert len(rows) == 600
        assert all(len(h) == 8 and h[-1].week == 8 for h in rows.values())
        with pytest.raises(sqlite3.IntegrityError):
            log_contact(db, "UNKNOWN", 8, "Email nudge", "Phone")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE observations SET submission='missed', score=80 WHERE week=1")
