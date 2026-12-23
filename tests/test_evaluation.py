import csv

import pytest

from data.generate import Week, generate
from data.outcomes import outcome
from data.store import database, snapshot
from evaluation.analysis import review
from evaluation.metrics import Counts, measure
from evaluation.replay import read_sheet, replay
from evaluation.report import evaluate
from riskengine.ranking import DEFAULT_K, default_method, features, rank
from riskengine.rules import assess


def test_confusion_matrix_and_denominators():
    counts = measure([(30, True), (40, False), (45, False), (0, True), (20, False)])
    assert counts == Counts(1, 2, 1, 1)
    assert counts.precision == 1 / 3 and counts.recall == 1 / 2
    assert counts.false_positive_rate == 2 / 3
    assert measure([(30, False), (0, False)]).false_flag_share == 1
    assert measure([]).recall is None
    assert measure([(0, True)]).precision is None


@pytest.mark.parametrize(("grade", "positive"), [(None, True), (59, True), (60, False)])
def test_forward_outcome(grade, positive):
    future = [
        Week(9, 0, 0, 0, "missed", None),
        Week(10, 1, 30, 1, "missed" if grade is None else "late", grade),
    ]
    assert outcome(future, 8) is positive
    with pytest.raises(ValueError):
        outcome(future, 9)


def test_future_does_not_change_evidence():
    with database(":memory:") as db:
        student, history = next(iter(snapshot(db, 8).items()))
        db.execute(
            "UPDATE observations SET score=0, submission='late' WHERE student_id=? AND week>8",
            (student.student_id,),
        )
        modified = snapshot(db, 8)[student]
        assert assess(modified) == assess(history)
        assert features(modified) == features(history)
        assert outcome(snapshot(db, 14)[student], 8)


def test_replay_all_actions_and_no_lookahead(tmp_path):
    histories = {s: h[:8] for s, h in generate()}
    trace = replay(rank(histories), tmp_path)
    assert len({t["student_id"] for t in trace}) == 30
    assert len({t["action"] for t in trace}) == 5
    assert sum(t["sheet_rows"] for t in trace) == 121
    assert sum(t["card_rows"] for t in trace) == 30
    assert sum(t["sheet_steps"] for t in trace) == 270
    assert sum(t["card_steps"] for t in trace) == 120
    assert all((t["sheet_columns"], t["card_fields"]) == (7, 4) for t in trace)
    rows = read_sheet(tmp_path / "synthetic_week8.csv")
    assert len(rows) == 4800 and max(w.week for _, w in rows) == 8


def test_report_and_false_flag_audit(tmp_path):
    report = evaluate(tmp_path)
    for row in review(8).comparison():
        assert (
            f"| {row['K']} | {row['Method']} | {row['True']} | {row['False flags']} | {row['Missed']} |"
            in report
        )
    with (tmp_path / "synthetic_audit.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 5400
    false_flags = {
        r["student_id"] for r in rows if r["week"] == "8" and r["classification"] == "FP"
    }
    snapshot = review(8)
    assert (
        false_flags == set(snapshot.ranking.top(default_method(), DEFAULT_K)) - snapshot.positives
    )


def test_balanced_study_and_scoring(tmp_path):
    from collections import Counter

    from evaluation.study import APP, SHEET, create_template, summarize

    path = tmp_path / "trials.csv"
    create_template(path)
    with pytest.raises(FileExistsError):
        create_template(path)
    with path.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len({(r["participant"], r["task"]) for r in rows}) == 180
    assert set(Counter((r["workflow"], r["task"]) for r in rows).values()) == {3}
    # Artificial fixtures exercise the math only. Never write observations to the demo.
    for row in rows:
        row["seconds"] = "10" if row["workflow"] == SHEET else "8"
        row["choice"] = "Monitor" if row["workflow"] == APP else "Email nudge"
    key = {r["task"]: "Monitor" for r in rows}
    assert summarize(rows, key) == {
        "passed": 6,
        "time_reduction": pytest.approx(0.2),
        "dashboard_correct": 90,
        "sheet_correct": 0,
    }
    with pytest.raises(ValueError):
        summarize(rows[:-1], key)
    with pytest.raises(ValueError):
        summarize(rows + rows[:1], key)
