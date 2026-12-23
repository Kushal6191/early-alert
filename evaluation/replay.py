"""Replay the same case requests against a CSV sheet and the dashboard backend."""

import csv
from dataclasses import astuple, fields
from pathlib import Path

from data.generate import Student, Week
from riskengine.queue import ReviewCard, prepare, review_card

TASKS = Path(__file__).with_name("tasks.csv")


def write_sheet(histories, path):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["source", "student_id", "course", *[f.name for f in fields(Week)]])
        for student, history in sorted(histories.items(), key=lambda pair: pair[0].student_id):
            for obs in history:
                writer.writerow(["synthetic", *astuple(student), *astuple(obs)])


def read_sheet(path):
    """Open the unscored sheet once, just as an advisor would before a batch."""
    with path.open(encoding="utf-8", newline="") as stream:
        return [
            (
                Student(row["student_id"], row["course"]),
                Week(
                    int(row["week"]),
                    int(row["logins"]),
                    int(row["minutes"]),
                    int(row["attended"]),
                    row["submission"],
                    int(row["score"]) if row["score"] else None,
                ),
            )
            for row in csv.DictReader(stream)
        ]


def from_sheet(rows, sid):
    # Emulate a plain column filter. Apply the identical rubric to the matching rows.
    matches = [(s, w) for s, w in rows if s.student_id == sid]
    return prepare(matches[0][0], [w for _, w in matches])


# Count decision fields only. The export's course and provenance are metadata.
RAW_FIELDS = ("student_id", *(field.name for field in fields(Week)))
CARD_FIELDS = tuple(field.name for field in fields(ReviewCard))
SHEET_STEPS = (
    "filter by ID",
    "locate review window",
    "check submissions",
    "compare activity to baseline",
    "check grades",
    "check inactivity",
    "check attendance",
    "combine points",
    "choose action",
)
CARD_STEPS = (
    "find ID",
    "check summarized observations",
    "check rule reasons",
    "confirm or override action",
)


def required_rows(history):
    """Four rows cover all rules unless a long silent spell needs an earlier boundary."""
    last_active = next((w.week for w in reversed(history) if w.logins or w.minutes), None)
    return max(4, history[-1].week - last_active + 1) if last_active else len(history)


def replay(ranking, folder):
    """Audit what the two defined protocols expose, without estimating human time."""
    path = folder / "synthetic_week8.csv"
    write_sheet({c.student: c.history for c in ranking.cases.values()}, path)
    rows = read_sheet(path)
    with TASKS.open(encoding="utf-8", newline="") as stream:
        tasks = list(csv.DictReader(stream))
    if len(tasks) != 30 or len({t["student_id"] for t in tasks}) != 30:
        raise ValueError("Expected 30 distinct review cases.")
    trace = []
    for task in tasks:
        sid = task["student_id"]
        case = ranking.cases[sid]
        sheet = from_sheet(rows, sid)
        count = required_rows(sheet.history)
        # Confirm the inspected rows suffice to reconstruct the entire review card.
        trimmed = prepare(sheet.student, sheet.history[-count:])
        if sheet != case or review_card(trimmed) != review_card(case):
            raise ValueError(f"Insufficient or inconsistent evidence for {sid}")
        trace.append(
            {
                **task,
                "action": case.decision.action,
                "points": case.decision.score,
                "sheet_rows": count,
                "sheet_columns": len(RAW_FIELDS),
                "sheet_steps": len(SHEET_STEPS),
                "card_rows": 1,
                "card_fields": len(CARD_FIELDS),
                "card_steps": len(CARD_STEPS),
            }
        )
    with (folder / "workflow.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=trace[0])
        writer.writeheader()
        writer.writerows(trace)
    return trace
