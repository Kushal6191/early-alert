import re
from itertools import permutations

import pytest

from data.generate import SEED
from data.store import ROOT, database, log_contact
from evaluation.analysis import review
from evaluation.metrics import BASE, Counts, Scenario, brier, segments
from riskengine.ranking import (
    CAPACITIES,
    GBM,
    LOGIT,
    METHODS,
    RULES,
    TRAIN_SEED,
    VALIDATION_SEED,
    default_method,
    grouped_folds,
    order_by_probability,
    rank,
    training_data,
    validation_hits,
)


def test_training_calibration_and_evaluation_are_separate():
    assert len({SEED, TRAIN_SEED, VALIDATION_SEED}) == 3
    x, y, groups = training_data()
    assert len(x) == len(y) == len(groups) == 5400
    seen = []
    folds = grouped_folds(x, y, groups)
    repeated = grouped_folds(x, y, groups)
    for (_, a), (_, b) in zip(folds, repeated):
        assert a.tolist() == b.tolist()
    for train, calibration in folds:
        assert not {groups[i] for i in train}.intersection(groups[i] for i in calibration)
        seen.extend(calibration)
    assert sorted(seen) == list(range(len(x)))


def test_validation_policy():
    hits = validation_hits()
    assert hits[RULES] == 157
    assert hits[GBM] > max(hits[RULES], hits[LOGIT])
    assert default_method() == max(hits, key=hits.get)


@pytest.fixture(scope="module")
def published():
    """Read the committed reference before CI regenerates either document."""
    text = (ROOT / "evaluation" / "report.md").read_text(encoding="utf-8")
    hits = {}
    for row in text.splitlines():
        if not row.startswith("| "):
            continue
        cells = [v.strip() for v in row.strip("|").split("|")]
        if len(cells) == 8 and cells[1] in METHODS:
            hits[int(cells[0]), cells[1]] = int(cells[2])
    assert len(hits) == len(METHODS) * len(CAPACITIES)
    briers = {
        name: float(re.search(re.escape(name) + r" \*\*(0\.\d+)\*\*", text)[1])
        for name in (GBM, LOGIT)
    }
    return hits, briers


@pytest.mark.parametrize("method", METHODS)
def test_common_pool_and_nested_budgets(method, published):
    hits, _ = published
    r = review(8)
    assert set(r.ranking.orders[method]) == set(r.ranking.orders[RULES])
    previous = set()
    for k in CAPACITIES:
        ids = set(r.ranking.top(method, k))
        assert len(ids) == k and previous < ids
        counts = r.counts(method, k)
        assert counts.tp == len(ids & r.positives)
        assert counts.precision == counts.tp / k
        assert counts.recall == counts.tp / len(r.positives)
        if method == RULES:
            assert counts.tp == {20: 9, 40: 14, 60: 21}[k]
        else:
            assert abs(counts.tp - hits[k, method]) <= 1
        previous = ids


@pytest.mark.parametrize("k", CAPACITIES)
def test_relative_performance(k, published):
    hits, _ = published
    actual = {m: review(8).counts(m, k).tp for m in METHODS}
    for first, second in permutations(METHODS, 2):
        lead = hits[k, first] - hits[k, second]
        if lead > 1:
            assert actual[first] >= actual[second]
        elif lead == 0:
            assert abs(actual[first] - actual[second]) <= 1


def test_full_universe_recall_and_brier(published):
    r = review(8)
    _, briers = published
    assert r.counts(RULES, 600) == Counts(59, 152, 15, 374)
    assert brier({"a": 0.8, "b": 0.1}, {"a"}) == pytest.approx(0.025)
    scores = r.scores()
    assert scores[GBM] < scores[LOGIT]
    for method in (GBM, LOGIT):
        assert scores[method] == pytest.approx(briers[method], abs=0.001)
    assert all(0 <= p <= 1 for model in r.ranking.probabilities.values() for p in model.values())
    with pytest.raises(ValueError):
        r.ranking.top(GBM, 0)
    with pytest.raises(ValueError):
        review(13)


def test_input_permutation_and_id_tiebreak():
    original = review(8).ranking
    shuffled = rank({c.student: c.history for c in reversed(list(original.cases.values()))})
    for m in METHODS:
        assert shuffled.orders[m] == original.orders[m]
    tied = {sid: 0.5 for sid in original.orders[RULES]}
    assert order_by_probability(reversed(tied), tied, original.cases) == original.orders[RULES]


@pytest.mark.parametrize("k", CAPACITIES)
def test_group_metrics_preserve_global_slots(k):
    r = review(8)
    rows = list(segments(r.ranking, r.positives, GBM, k))
    for dimension in ("Course", "Attendance"):
        pieces = [x for x in rows if x[0] == dimension]
        assert sum(row[2] for row in pieces) == 600
        assert sum(row[3] for row in pieces) == 211
        assert sum(row[4].tp + row[4].fp for row in pieces) == k
        assert sum(row[4].tp for row in pieces) == r.counts(GBM, k).tp
        assert sum(row[4].tp + row[4].fn for row in pieces) == 74


def test_scenario_math():
    c = review(8).counts(default_method(), 40)
    expected = c.tp * 0.70 * 0.20
    assert BASE.recovered(c) == pytest.approx(expected)
    assert BASE.per_hour(c) == pytest.approx(expected / (40 * 10 / 60))
    assert Scenario(reach=0).per_hour(c) == 0
    assert BASE.per_hour(Counts(0, 0, 0, 600)) is None
    for args in [(-1, 0.2, 10), (0.7, 2, 10), (0.7, 0.2, 0)]:
        with pytest.raises(ValueError):
            Scenario(*args)


def test_contacts_use_slots_across_rankers_and_weeks(tmp_path):
    ranking = review(8).ranking
    with database(tmp_path / "contacts.sqlite") as db:
        assert log_contact(db, "S0001", 8, "Email nudge", "Email", capacity=1)
        assert not log_contact(db, "S0002", 8, "Email nudge", "Email", capacity=1)
        assert log_contact(db, "S0002", 9, "Email nudge", "Email", capacity=1)
    assert ranking.pending(GBM, 1, {"S0001"}) == []
    for m in METHODS:
        remaining = ranking.pending(m, 40, {"S0001", "S0167"})
        assert len(remaining) == 38
        assert not set(remaining) & {"S0001", "S0167"}


def test_independent_refit_preserves_probabilities():
    from riskengine.ranking import fit_models

    reference = review(8).ranking
    histories = {c.student: c.history for c in reference.cases.values()}
    fit_models.cache_clear()
    fresh = rank(histories)
    for method in (GBM, LOGIT):
        assert fresh.probabilities[method] == pytest.approx(
            reference.probabilities[method], abs=1e-10, rel=0
        )
