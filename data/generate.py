"""Simulate a term of weekly observations. All records and identities are synthetic."""

from dataclasses import dataclass
from random import Random

SEED = 6191
LEARNERS = 600
WEEKS = 14
REVIEW_WEEK = 8
COURSES = ("Data Analytics", "Product Design", "Applied Statistics", "Operations")


@dataclass(frozen=True)
class Student:
    student_id: str
    course: str


@dataclass(frozen=True)
class Week:
    week: int
    logins: int
    minutes: int
    attended: int  # Two scheduled sessions per week
    submission: str
    score: int | None


def generate(seed: int = SEED, count: int = LEARNERS):
    """Yield a student and their observations. No risk labels enter the records."""
    rng = Random(seed)
    for i in range(1, count + 1):
        student = Student(f"S{i:04d}", COURSES[(i - 1) % len(COURSES)])
        ability = rng.gauss(81, 6)
        usual_minutes = rng.randint(95, 320)
        episode = rng.choices(
            ["steady", "access", "coursework", "withdrawal", "schedule"],
            weights=[44, 16, 18, 9, 13],
        )[0]
        start = rng.randint(3, 11)
        duration = rng.randint(3, 7)
        history = []
        for week in range(1, WEEKS + 1):
            # Short interruptions and recovery make early signals imperfect.
            age = week - start
            state = episode if 0 <= age < duration else "steady"
            severity = min(1, (age + 1) / 3) if state != "steady" else 0
            engagement, penalty, miss, late = 1.0, 0.0, 0.018, 0.07
            if state == "access":
                engagement -= 0.8 * severity
                miss += 0.55 * severity
                penalty = 20 * severity
            elif state == "coursework":
                penalty = 30 * severity
                engagement += 0.1
                late += 0.25
            elif state == "withdrawal":
                engagement = 0.45 if age == 0 else 0
                miss = 0.6 if age == 0 else 1
            elif state == "schedule":
                engagement -= 0.38
                miss, late, penalty = 0.22, 0.38, 9
            if rng.random() < 0.035 and engagement > 0:
                engagement *= 0.25
                miss = max(miss, 0.35)

            minutes = max(0, round(usual_minutes * engagement * rng.gauss(1, 0.18)))
            logins = max(1, round(minutes / rng.uniform(18, 36))) if minutes else 0
            attended = sum(rng.random() < min(0.96, 0.93 * engagement) for _ in range(2))
            draw = rng.random()
            status = "missed" if draw < miss else "late" if draw < miss + late else "on time"
            score = (
                None
                if status == "missed"
                else min(100, max(0, round(rng.gauss(ability - penalty, 6))))
            )
            history.append(Week(week, logins, minutes, attended, status, score))
        yield student, tuple(history)
