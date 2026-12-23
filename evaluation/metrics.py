"""Evaluate decisions against subsequent outcomes without exposing future rows."""

from dataclasses import dataclass

from riskengine.rules import THRESHOLD


@dataclass(frozen=True)
class Counts:
    tp: int
    fp: int
    fn: int
    tn: int

    @property
    def precision(self):
        return ratio(self.tp, self.tp + self.fp)

    @property
    def recall(self):
        return ratio(self.tp, self.tp + self.fn)

    @property
    def false_positive_rate(self):
        return ratio(self.fp, self.fp + self.tn)

    @property
    def false_flag_share(self):
        return ratio(self.fp, self.fp + self.tp)


def ratio(n, d):
    return n / d if d else None


def measure(pairs, threshold=THRESHOLD):
    tp = fp = fn = tn = 0
    for score, positive in pairs:
        if score >= threshold:
            if positive:
                tp += 1
            else:
                fp += 1
        elif positive:
            fn += 1
        else:
            tn += 1
    return Counts(tp, fp, fn, tn)


@dataclass(frozen=True)
class Scenario:
    reach: float = 0.70
    uplift: float = 0.20
    minutes: float = 10

    def __post_init__(self):
        if not (0 <= self.reach <= 1 and 0 <= self.uplift <= 1 and self.minutes > 0):
            raise ValueError("Invalid scenario inputs.")

    def recovered(self, counts):
        return counts.tp * self.reach * self.uplift

    def hours(self, counts):
        return (counts.tp + counts.fp) * self.minutes / 60

    def per_hour(self, counts):
        return ratio(self.recovered(counts), self.hours(counts))


BASE = Scenario()


def at_k(ranking, method, k, positives, members=None):
    """Intersect a global selection with a subgroup without reallocating slots."""
    selected = set(ranking.top(method, k))
    cohort = set(ranking.cases) if members is None else set(members)
    return measure(((sid in selected, sid in positives) for sid in cohort), threshold=1)


def brier(scores, positives):
    return sum((p - (sid in positives)) ** 2 for sid, p in scores.items()) / len(scores)


def attendance_band(case):
    total = sum(w.attended for w in case.history[-4:])
    return "0–3" if total < 4 else "4–6" if total < 7 else "7–8"


def segments(ranking, positives, method, k):
    for name, group in [("Course", lambda c: c.student.course), ("Attendance", attendance_band)]:
        members = {}
        for sid, case in ranking.cases.items():
            members.setdefault(group(case), set()).add(sid)
        for label, ids in sorted(members.items()):
            n_flags = sum(ranking.cases[sid].decision.flagged for sid in ids)
            yield name, label, len(ids), n_flags, at_k(ranking, method, k, positives, ids)
