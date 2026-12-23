from dataclasses import replace

import pytest

from data.generate import Week, generate
from riskengine.queue import build_queue
from riskengine.rules import ESCALATE, MEET, MONITOR, NUDGE, TUTOR, assess


@pytest.fixture
def weeks():
    return [Week(i, 4, 100, 2, "on time", 80) for i in range(1, 5)]


@pytest.mark.parametrize(
    ("first", "second", "score", "action"),
    [
        ("on time", "on time", 0, MONITOR),
        ("on time", "late", 15, MONITOR),
        ("late", "late", 30, NUDGE),
        ("on time", "missed", 30, NUDGE),
        ("missed", "missed", 60, MEET),
    ],
)
def test_submission_window(weeks, first, second, score, action):
    for i, status in [(-2, first), (-1, second)]:
        weeks[i] = replace(weeks[i], submission=status, score=None if status == "missed" else 80)
    decision = assess(weeks)
    assert (decision.score, decision.action) == (score, action)
    assert bool(decision.reasons) == (score > 0)


@pytest.mark.parametrize(("minutes", "expected"), [(50, 20), (51, 0)])
def test_drop_uses_own_prior_weeks(weeks, minutes, expected):
    weeks[-1] = replace(weeks[-1], minutes=minutes)
    assert assess(weeks).score == expected


def test_decline_and_low_grades_count_once(weeks):
    weeks[-2] = replace(weeks[-2], score=58)
    weeks[-1] = replace(weeks[-1], score=52)
    decision = assess(weeks)
    assert decision.action == TUTOR
    assert decision.score == 30
    assert "80 to 58 to 52" in decision.reasons[0]


def test_repeated_low_grades(weeks):
    weeks[-2] = replace(weeks[-2], score=54)
    weeks[-1] = replace(weeks[-1], score=59)
    assert assess(weeks).action == TUTOR
    weeks[-1] = replace(weeks[-1], score=60)
    assert assess(weeks).action == MONITOR


def test_absence_and_activity_drop(weeks):
    weeks[-2] = replace(weeks[-2], attended=0)
    weeks[-1] = replace(weeks[-1], attended=0, minutes=40, submission="missed", score=None)
    decision = assess(weeks)
    assert (decision.score, decision.action) == (60, MEET)
    assert len(decision.reasons) == 3


def test_streak_reset_and_zero_baseline(weeks):
    silent = [replace(w, logins=0, minutes=0) for w in weeks]
    assert assess(silent).action == ESCALATE
    assert assess(silent).score == 40
    assert assess(silent[:-1] + weeks[-1:]).score == 0
    assert assess(weeks[:-1] + silent[-1:]).score == 35


def test_priority_cap_and_precedence(weeks):
    absent = [
        replace(w, logins=0, minutes=0, attended=0, submission="missed", score=None) for w in weeks
    ]
    result = assess(absent)
    assert result.score == 100 and result.action == ESCALATE


def test_invalid_history(weeks):
    with pytest.raises(ValueError):
        assess(weeks[:3])
    with pytest.raises(ValueError):
        assess(weeks[::-1])


def test_queue_order_and_consistency():
    queue = build_queue(dict(generate(count=100)))
    order = [(-case.decision.score, sid) for sid, case in queue.items()]
    assert order == sorted(order)
    assert all(c.decision.flagged == (c.decision.action != MONITOR) for c in queue.values())
