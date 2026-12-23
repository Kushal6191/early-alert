"""Prepare balanced task assignments and summarize completed human observations."""

import csv
from collections import defaultdict
from math import isfinite
from random import Random
from statistics import median

from data.store import ROOT
from evaluation.replay import TASKS
from riskengine.rules import GUIDANCE

FOLDER = ROOT / "local"
SHEET = "Spreadsheet"
APP = "Dashboard"


def schedule():
    with TASKS.open(encoding="utf-8", newline="") as stream:
        tasks = list(csv.DictReader(stream))
    rng = Random(6191)
    # Paired participants see complementary sets. Every task is reviewed three
    # times in each workflow and no one sees the same record twice.
    for pair in range(3):
        rng.shuffle(tasks)
        for second in (False, True):
            participant = f"P{2 * pair + 1 + second}"
            methods = [SHEET, APP] if second else [APP, SHEET]
            for i, task in enumerate(tasks):
                yield (
                    participant,
                    methods[i // 15],
                    task["task"],
                    task["student_id"],
                    task["review_prompt"],
                )


def create_template(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["participant", "workflow", "task", "student_id", "prompt", "choice", "seconds"]
        )
        writer.writerows((*row, "", "") for row in schedule())


def summarize(rows, key):
    """Require a full design and a separate, facilitator-approved reference key."""
    expected = {tuple(row[:4]) for row in schedule()}
    if set(key) != {row[2] for row in expected} or not set(key.values()) <= set(GUIDANCE):
        raise ValueError("Provide an independent reference action for every task.")
    times = defaultdict(list)
    correct = defaultdict(int)
    for row in rows:
        identity = tuple(row[col] for col in ("participant", "workflow", "task", "student_id"))
        if identity not in expected:
            raise ValueError("Duplicate or unexpected trial.")
        expected.remove(identity)
        participant, workflow, task, _ = identity
        seconds = float(row["seconds"])
        if not isfinite(seconds) or seconds <= 0 or row["choice"] not in GUIDANCE:
            raise ValueError("Each trial requires positive seconds and a valid choice.")
        times[participant, workflow].append(seconds)
        correct[participant, workflow] += row["choice"] == key[task]
    if expected:
        raise ValueError("Complete all 180 trials before scoring.")
    participants = sorted({p for p, _ in times})
    savings = [1 - median(times[p, APP]) / median(times[p, SHEET]) for p in participants]
    return {
        "passed": sum(correct[p, APP] >= 12 for p in participants),
        "time_reduction": median(savings),
        "dashboard_correct": sum(correct[p, APP] for p in participants),
        "sheet_correct": sum(correct[p, SHEET] for p in participants),
    }


def main():
    trials = FOLDER / "trials.csv"
    key_path = FOLDER / "reference.csv"
    if not trials.exists():
        create_template(trials)
        print("Created local/trials.csv. Follow evaluation/study.md before collecting responses.")
        return
    if not key_path.exists():
        print(
            "Existing trials preserved. Supply local/reference.csv as described in evaluation/study.md."
        )
        return
    with key_path.open(encoding="utf-8-sig", newline="") as stream:
        answers = list(csv.DictReader(stream))
        if len(answers) != 30:
            raise ValueError("Expected exactly 30 reference actions.")
        key = {r["task"]: r["action"] for r in answers}
    with trials.open(encoding="utf-8-sig", newline="") as stream:
        result = summarize(csv.DictReader(stream), key)
    print(f"Dashboard criterion met by {result['passed']}/6 testers")
    print(f"Median within-person time reduction {result['time_reduction']:.1%}")
    print(
        f"Correct choices out of 90 per workflow · dashboard {result['dashboard_correct']} · spreadsheet {result['sheet_correct']}"
    )


if __name__ == "__main__":
    main()
