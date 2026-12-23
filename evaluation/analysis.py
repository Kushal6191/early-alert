"""Retrospective comparisons. Keep follow-up outcomes outside the ranking pipeline."""

from dataclasses import dataclass
from functools import lru_cache

from data.generate import WEEKS
from data.outcomes import outcome
from data.store import database, snapshot
from evaluation.metrics import BASE, at_k, brier
from riskengine.ranking import CAPACITIES, CUTOFFS, METHODS, Ranking, rank


@dataclass
class Review:
    week: int
    ranking: Ranking
    positives: set

    def counts(self, method, k):
        return at_k(self.ranking, method, k, self.positives)

    def scores(self):
        return {
            name: brier(scores, self.positives)
            for name, scores in self.ranking.probabilities.items()
        }

    def comparison(self):
        for k in CAPACITIES:
            for method in METHODS:
                c = self.counts(method, k)
                yield {
                    "K": k,
                    "Method": method,
                    "True": c.tp,
                    "False flags": c.fp,
                    "Missed": c.fn,
                    "Precision@K": c.precision,
                    "Recall@K": c.recall,
                    "Est. helped/h": BASE.per_hour(c),
                }


@lru_cache(maxsize=len(CUTOFFS))
def review(week):
    if week not in CUTOFFS:
        raise ValueError("Review requires four past and two follow-up weeks.")
    with database(":memory:") as db:
        ranking = rank(snapshot(db, week))
        positives = {
            s.student_id for s, history in snapshot(db, WEEKS).items() if outcome(history, week)
        }
    return Review(week, ranking, positives)
