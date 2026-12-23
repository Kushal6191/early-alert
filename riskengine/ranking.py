"""Rank rule-eligible learners using only their completed weekly observations."""

from dataclasses import dataclass
from functools import lru_cache
from statistics import mean

from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from data.generate import SEED, WEEKS, generate
from data.outcomes import outcome
from riskengine.queue import build_queue

RULES = "Rules"
LOGIT = "Logistic regression"
GBM = "Calibrated GBM"
METHODS = (RULES, LOGIT, GBM)
CAPACITIES = (20, 40, 60)
DEFAULT_K = 40
TRAIN_SEED = SEED + 1
VALIDATION_SEED = SEED + 2
CUTOFFS = range(4, WEEKS - 1)


def features(history):
    """Shared predictors for both models. Missing grades have a separate indicator."""
    recent = history[-2:]
    grades = [w.score for w in history[-4:] if w.score is not None]
    baseline = mean(w.minutes for w in history[-4:-1])
    streak = 0
    for w in reversed(history):
        if w.logins or w.minutes:
            break
        streak += 1
    return [
        sum(w.submission == "missed" for w in recent),
        sum(w.submission == "late" for w in recent),
        sum(w.attended for w in recent),
        streak,
        history[-1].minutes / max(1, baseline),
        len(grades),
        grades[-1] if grades else 0,
        grades[-1] - grades[0] if grades else 0,
        int(history[-1].submission == "missed"),
        history[-1].attended,
        history[-1].minutes,
        min(grades) if grades else 0,
        history[-1].week,
    ]


def training_data():
    x, y, groups = [], [], []
    for student, history in generate(seed=TRAIN_SEED):
        for cutoff in CUTOFFS:
            x.append(features(history[:cutoff]))
            y.append(outcome(history, cutoff))
            groups.append(student.student_id)
    return x, y, groups


def grouped_folds(x, y, groups):
    # Overlapping windows from one person must stay together during calibration.
    # Shuffling unique learner IDs avoids an implicit NumPy sort of equal group sizes.
    splitter = GroupKFold(n_splits=5, shuffle=True, random_state=TRAIN_SEED)
    return list(splitter.split(x, y, groups))


@lru_cache(maxsize=1)
def fit_models():
    x, y, groups = training_data()
    logit = make_pipeline(
        StandardScaler(), LogisticRegression(max_iter=1000, random_state=TRAIN_SEED)
    )
    tree = HistGradientBoostingClassifier(
        max_iter=85,
        learning_rate=0.065,
        max_leaf_nodes=12,
        min_samples_leaf=30,
        l2_regularization=2,
        early_stopping=False,
        random_state=TRAIN_SEED,
    )
    # CalibratedClassifierCV has no seed argument. Both the underlying estimator
    # and the precomputed folds are seeded. Sigmoid fitting is deterministic.
    gbm = CalibratedClassifierCV(
        tree, method="sigmoid", cv=grouped_folds(x, y, groups), ensemble=True, n_jobs=1
    )
    with threadpool_limits(limits=1):
        return {LOGIT: logit.fit(x, y), GBM: gbm.fit(x, y)}


@dataclass
class Ranking:
    cases: dict
    probabilities: dict
    orders: dict

    def top(self, method, k):
        if k < 1:
            raise ValueError("Capacity must be positive.")
        return self.orders[method][:k]

    def pending(self, method, capacity, contacted):
        """One global budget, including any contacts logged before a capacity change."""
        remaining = max(0, capacity - len(contacted))
        return [s for s in self.orders[method] if s not in contacted][:remaining]


def order_by_probability(eligible, scores, cases):
    # Ignore machine-level roundoff when comparing otherwise identical estimates.
    return sorted(
        eligible, key=lambda sid: (-round(scores[sid], 12), -cases[sid].decision.score, sid)
    )


def rank(histories):
    cases = build_queue(histories)
    eligible = [sid for sid, case in cases.items() if case.decision.flagged]
    orders = {RULES: eligible}
    x = [features(case.history) for case in cases.values()]
    probabilities = {}
    for name, model in fit_models().items():
        with threadpool_limits(limits=1):
            values = model.predict_proba(x)[:, 1]
        scores = dict(zip(cases, values.tolist()))
        probabilities[name] = scores
        orders[name] = order_by_probability(eligible, scores, cases)
    return Ranking(cases, probabilities, orders)


@lru_cache(maxsize=1)
def validation_hits():
    """Select once on a third term, independently of the term shown to advisors."""
    term = dict(generate(seed=VALIDATION_SEED))
    hits = dict.fromkeys(METHODS, 0)
    for week in CUTOFFS:
        ranking = rank({s: h[:week] for s, h in term.items()})
        positives = {s.student_id for s, h in term.items() if outcome(h, week)}
        for method in METHODS:
            hits[method] += len(positives.intersection(ranking.top(method, DEFAULT_K)))
    return hits


def default_method():
    hits = validation_hits()
    # A tie favors the simpler policy by insertion order.
    return max(METHODS, key=hits.get)
