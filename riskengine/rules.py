"""A points-based triage policy. Scores are priorities, not probabilities."""

import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import mean

from data.generate import Week

THRESHOLD = 30
MONITOR = "Monitor"
NUDGE = "Email nudge"
TUTOR = "Refer to tutoring"
MEET = "Advisor meeting"
ESCALATE = "Escalate"
GUIDANCE = {
    MONITOR: "Check again after the next deadline. No outreach is suggested this week.",
    NUDGE: "Send a short check-in with the next deadline and ask about access or scheduling issues.",
    TUTOR: "Offer a tutoring appointment and ask which topic was hardest on the last assignment.",
    MEET: "Offer a private meeting this week to agree on a catch-up plan and check for barriers.",
    ESCALATE: "Verify the activity feed and any approved leave. Review with the advising lead today before further outreach.",
}


@dataclass(frozen=True)
class Decision:
    score: int
    reasons: tuple[str, ...]
    action: str

    @property
    def flagged(self):
        return self.score >= THRESHOLD


def assess(history: Sequence[Week]) -> Decision:
    """Score a consecutive history ending at the review cutoff."""
    if len(history) < 4 or any(b.week != a.week + 1 for a, b in itertools.pairwise(history)):
        raise ValueError("Provide at least four consecutive weeks in ascending order.")
    points = 0
    reasons = []

    def add(value, reason):
        nonlocal points
        points += value
        reasons.append(f"+{value} · {reason}")

    last = history[-1]
    recent = history[-2:]
    missed = sum(w.submission == "missed" for w in recent)
    late = sum(w.submission == "late" for w in recent)
    if missed:
        add(30 * missed, f"Missed {missed} of the last 2 assignments.")
    if late:
        add(15 * late, f"Submitted {late} of the last 2 assignments late.")

    baseline = mean(w.minutes for w in history[-4:-1])
    if baseline > 0 and last.minutes <= baseline / 2:
        add(
            20,
            f"LMS activity fell to {last.minutes} min from a 3-week average of {baseline:.1f} min.",
        )

    grades = [w.score for w in history[-4:] if w.score is not None]
    falling = (
        len(grades) >= 3 and grades[-3] > grades[-2] > grades[-1] and grades[-3] - grades[-1] >= 12
    )
    repeated_low = len(grades) >= 2 and max(grades[-2:]) < 60
    if falling:
        add(30, f"Three successive grades fell from {grades[-3]} to {grades[-2]} to {grades[-1]}.")
    elif repeated_low:
        add(30, f"The last 2 graded assignments both fell below 60 ({grades[-2]}, {grades[-1]}).")

    streak = 0
    for w in reversed(history):
        if w.logins or w.minutes:
            break
        streak += 1
    if streak:
        add(
            40 if streak >= 2 else 15,
            "No LMS activity this week."
            if streak == 1
            else f"No LMS activity for {streak} consecutive weeks.",
        )
    if not sum(w.attended for w in recent):
        add(10, "Absent from all 4 sessions in the last 2 weeks.")

    if streak >= 2 or (missed == 2 and points >= 80):
        action = ESCALATE
    elif missed == 2 or (missed and points >= 50) or points >= 65:
        action = MEET
    elif falling or repeated_low:
        action = TUTOR
    elif points >= THRESHOLD:
        action = NUDGE
    else:
        action = MONITOR
    return Decision(min(100, points), tuple(reasons), action)
