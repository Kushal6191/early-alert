"""Shared case preparation for the advisor view and workflow replay."""

from dataclasses import dataclass

from data.generate import Student, Week
from riskengine.rules import Decision, assess


@dataclass(frozen=True)
class Case:
    student: Student
    history: tuple[Week, ...]
    decision: Decision


def prepare(student, history):
    return Case(student, tuple(history), assess(history))


def build_queue(histories):
    """Include unflagged cases for lookups. Break score ties by student ID."""
    cases = [prepare(student, history) for student, history in histories.items()]
    cases.sort(key=lambda case: (-case.decision.score, case.student.student_id))
    return {case.student.student_id: case for case in cases}


@dataclass(frozen=True)
class ReviewCard:
    student_id: str
    observations: str
    reasons: tuple[str, ...]
    action: str


def review_card(case):
    """Condense the four-week rubric window, including the last active week."""
    recent = case.history[-4:]
    active = next((w.week for w in reversed(case.history) if w.logins or w.minutes), None)

    def series(values):
        return " / ".join(map(str, values))

    lines = [
        f"Weeks {recent[0].week}–{recent[-1].week} · oldest first",
        "Minutes · " + series(w.minutes for w in recent),
        "Logins · " + series(w.logins for w in recent),
        "Attendance out of 2 · " + series(w.attended for w in recent),
        "Work · " + series(w.submission for w in recent),
        "Grades · " + series(w.score if w.score is not None else "—" for w in recent),
        f"Last active · week {active}" if active else "No activity recorded",
    ]
    return ReviewCard(
        case.student.student_id, "\n".join(lines), case.decision.reasons, case.decision.action
    )
