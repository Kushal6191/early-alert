"""Rebuild the Markdown report, README results and local row-level audit."""

import csv
from importlib.metadata import version
from pathlib import Path

from data.generate import LEARNERS, REVIEW_WEEK, SEED
from data.store import ROOT
from evaluation.analysis import review
from evaluation.metrics import BASE, Scenario, segments
from evaluation.replay import CARD_FIELDS, CARD_STEPS, RAW_FIELDS, SHEET_STEPS, replay
from riskengine.ranking import (
    CAPACITIES,
    CUTOFFS,
    DEFAULT_K,
    METHODS,
    TRAIN_SEED,
    VALIDATION_SEED,
    default_method,
    validation_hits,
)
from riskengine.rules import THRESHOLD


def pct(x):
    return "—" if x is None else f"{x:.1%}"


def table(headers, rows):
    def row(values):
        return "| " + " | ".join(map(str, values)) + " |"

    return "\n".join([row(headers), row(["---"] * len(headers)), *(row(r) for r in rows)])


def comparison(r):
    rows = []
    for result in r.comparison():
        rows.append(
            [
                result["K"],
                result["Method"],
                result["True"],
                result["False flags"],
                result["Missed"],
                pct(result["Precision@K"]),
                pct(result["Recall@K"]),
                f"{result['Est. helped/h']:.3f}",
            ]
        )
    return table(
        ["K", "Ranking", "TP", "FP", "FN", "Precision@K", "Recall@K", "Est. helped/hour"], rows
    )


def headline(r):
    method = default_method()
    c = r.counts(method, DEFAULT_K)
    other_best = max(r.counts(m, DEFAULT_K).tp for m in METHODS if m != method)
    return f"""**{method} at {DEFAULT_K} contacts per week** identified {c.tp} of {len(r.positives)} future cases in week {r.week}. Precision@{DEFAULT_K} was **{pct(c.precision)}**, recall@{DEFAULT_K} was **{pct(c.recall)}** and the base scenario projects **{BASE.per_hour(c):.3f} students helped per advisor hour**. The list included {c.fp} false flags and missed {c.fn} future cases. The strongest alternative identified {other_best} cases with the same budget.

{comparison(r)}

All {LEARNERS} learners are synthetic. A future case means both upcoming assignments are missing or below 60. Precision divides true positives by selections. Recall divides by all future cases, including learners below the rule threshold.

**Helped/hour is a scenario estimate.** It counts additional recoveries under assumed {BASE.reach:.0%} successful contact, {BASE.uplift:.0%} incremental recovery among reached true cases and {BASE.minutes} minutes per attempt. The base scenario projects {BASE.recovered(c):.2f} additional recoveries over {BASE.hours(c):.2f} hours. The simulation contains no observed intervention effects."""


def reliability(r):
    rows = []
    for name, scores in r.ranking.probabilities.items():
        for i in range(5):
            group = {sid: p for sid, p in scores.items() if min(int(p * 5), 4) == i}
            if group:
                rows.append(
                    [
                        name,
                        f"{20 * i}–{20 * i + 20}%",
                        len(group),
                        pct(sum(group.values()) / len(group)),
                        pct(len(group.keys() & r.positives) / len(group)),
                    ]
                )
    return table(["Model", "Probability", "N", "Mean prediction", "Observed"], rows)


def group_report(r, method, k):
    rows, ranges = [], {}
    for group, label, n, flagged, c in segments(r.ranking, r.positives, method, k):
        selected = c.tp + c.fp
        rows.append(
            [
                group,
                label,
                n,
                pct(flagged / n),
                selected,
                pct(selected / n),
                c.tp,
                c.tp + c.fn,
                pct(c.precision),
                pct(c.recall),
            ]
        )
        if c.recall is not None:
            ranges.setdefault(group, []).append((c.recall, label))
    text = table(
        [
            "Slice",
            "Group",
            "N",
            "Rule flag rate",
            "Selected",
            "Selection rate",
            "TP",
            "Future cases",
            "Precision@K",
            "Recall@K",
        ],
        rows,
    )
    if k == DEFAULT_K:
        for group, values in ranges.items():
            lo, low = min(values)
            hi, high = max(values)
            text += f"\n\n{group} recall spans {pct(lo)} ({low}) to {pct(hi)} ({high}), a {(hi - lo) * 100:.1f} percentage-point gap."
    return text


def scenarios(r, method):
    rows = []
    for k in CAPACITIES:
        c = r.counts(method, k)
        for name, scenario in [
            ("Conservative", Scenario(0.50, 0.10, 15)),
            ("Base", BASE),
            ("Optimistic", Scenario(0.85, 0.30, 8)),
        ]:
            rows.append(
                [
                    k,
                    name,
                    pct(scenario.reach),
                    pct(scenario.uplift),
                    scenario.minutes,
                    f"{scenario.hours(c):.2f}",
                    f"{scenario.recovered(c):.2f}",
                    f"{scenario.per_hour(c):.3f}",
                ]
            )
    return table(
        [
            "K",
            "Scenario",
            "Reach",
            "Uplift",
            "Min/case",
            "Hours",
            "Est. helped",
            "Est. helped/hour",
        ],
        rows,
    )


def workflow(trace):
    def total(field):
        return sum(t[field] for t in trace)

    summary = table(
        [
            "Protocol",
            "Records read",
            "Distinct decision fields",
            "Field checks across tasks",
            "Checklist steps",
        ],
        [
            [
                "Raw spreadsheet",
                total("sheet_rows"),
                len(RAW_FIELDS),
                total("sheet_columns"),
                total("sheet_steps"),
            ],
            [
                "Review card",
                total("card_rows"),
                len(CARD_FIELDS),
                total("card_fields"),
                total("card_steps"),
            ],
        ],
    )
    return f"""## Workflow replay

The [30 tasks](tasks.csv) cover all five decisions. Each task starts with a learner ID and ends with one action and supporting evidence. All {len(trace)} review cards matched the spreadsheet reconstruction, including the observations and reasons. Both paths use the same policy, so agreement checks implementation consistency only.

{summary}

- Spreadsheet fields — {", ".join(RAW_FIELDS)}. Inspect the last four weekly records and continue backward only if needed to establish the last active week. The export is sorted by ID and week. Course and data provenance are metadata.
- Card fields — {", ".join(CARD_FIELDS)}. One record groups the same underlying signals in a summary. Rank, course and model probability are optional context for these action-choice tasks.
- Spreadsheet checklist — {" → ".join(SHEET_STEPS)}.
- Card checklist — {" → ".join(CARD_STEPS)}.

The protocol counts each field once per task, regardless of how many rows use it. These are structural counts, not observations of clicks, effort or time. A summary field can contain several values. Opening the full history would add work. The [human study](study.md) is still required for the 30% time reduction and 5-of-6 action-choice targets.

### Per-task trace

{table(["Task", "ID", "Decision", "Points", "Sheet rows", "Card rows"], [[t["task"], t["student_id"], t["action"], t["points"], t["sheet_rows"], t["card_rows"]] for t in trace])}"""


def audit(folder, method):
    rows = []
    with (folder / "synthetic_audit.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "week",
                "student_id",
                "score",
                "rule_flag",
                "rank",
                "selected",
                "future_outcome",
                "classification",
                "action",
                "reasons",
            ]
        )
        for week in CUTOFFS:
            r = review(week)
            ranks = {sid: i for i, sid in enumerate(r.ranking.orders[method], 1)}
            for sid, case in r.ranking.cases.items():
                selected = sid in ranks and ranks[sid] <= DEFAULT_K
                actual = sid in r.positives
                label = ("T" if actual == selected else "F") + ("P" if selected else "N")
                d = case.decision
                writer.writerow(
                    [
                        week,
                        sid,
                        d.score,
                        d.flagged,
                        ranks.get(sid, ""),
                        selected,
                        actual,
                        label,
                        d.action,
                        " / ".join(d.reasons),
                    ]
                )
            c = r.counts(method, DEFAULT_K)
            rows.append(
                [
                    week,
                    len(r.positives),
                    *[r.counts(m, DEFAULT_K).tp for m in METHODS],
                    pct(c.precision),
                    pct(c.recall),
                    f"{BASE.per_hour(c):.3f}",
                ]
            )
    return table(
        [
            "Week",
            "Cases",
            *[m + " TP" for m in METHODS],
            "Default P@40",
            "Default R@40",
            "Est. helped/hour",
        ],
        rows,
    )


def evaluate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    method = default_method()
    r = review(REVIEW_WEEK)
    eligible = set(r.ranking.orders[method])
    flags = r.counts(method, len(eligible))
    trace = replay(r.ranking, folder)
    hits = ", ".join(f"{m} **{n}**" for m, n in validation_hits().items())
    scores = ", ".join(f"{m} **{score:.4f}**" for m, score in r.scores().items())
    groups = "\n\n".join(f"### K = {k}\n\n{group_report(r, method, k)}" for k in CAPACITIES)
    stability = audit(folder, method)
    packages = ", ".join(
        f"{name} {version(name)}"
        for name in ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")
    )
    return f"""# Early Alert · Capacity evaluation

{headline(r)}

## Reproduction settings

Supported CPython versions are 3.11–3.13. This run used {packages}. Install the full [pinned requirements](../requirements.txt) with the [constraints](../constraints.txt). All numerical thread pools use one worker. Probability ties at 12 decimal places break by descending rule points, then ascending ID.

## How the weekly list is built

At {THRESHOLD} points the policy flags {len(eligible)} learners, including {len(eligible & r.positives)} future cases. The threshold alone excludes {len(r.positives - eligible)} future cases. The full list has {flags.fp} false flags, {pct(flags.precision)} precision, {pct(flags.recall)} recall and a {pct(flags.false_positive_rate)} false-positive rate across unaffected learners. All rankers compete for the same seats in this pool. Rules sort by points, models sort by probability, then points. Final ties use learner ID. Each learner can use at most one slot per week.

- **Training** uses seed {TRAIN_SEED}, with weekly cutoffs 4–12. Each feature window ends before the two outcome weeks. Both models see the same predictors. The GBM and the shuffled five-fold learner split use seed {TRAIN_SEED}. The sigmoid calibrator receives these fixed folds. Each estimator and its calibrator use disjoint learners.
- **Selection** uses a separate term, seed {VALIDATION_SEED}. Sum true positives in the first {DEFAULT_K} across nine weekly reviews ({len(CUTOFFS) * DEFAULT_K} opportunities). Results were {hits}. The highest total selects {method}. Ties favor rules, then logistic regression. Repeated learner-weeks count separately.
- **Evaluation** uses seed {SEED}. Week {REVIEW_WEEK} is the main snapshot. Outcome labels and simulated disruption types never enter the scoring inputs. All terms share a simulator, so the figures cannot establish external validity.

## Calibration

Week {REVIEW_WEEK} Brier scores across all {LEARNERS} learners were {scores}. The Brier score averages squared probability errors. Lower is better. Rule points have no probability interpretation. Bins include the lower bound, with 100% included in the final bin. Empty bins are omitted.

{reliability(r)}

## Stability at {DEFAULT_K} contacts

{stability}

These are overlapping windows of the same cohort. Weeks 13–14 have no complete follow-up. The dashboard still ranks those weeks without showing retrospective metrics.

## Fairness audit for {method}

Each table slices one globally ranked list. Flag rate measures eligibility before the budget. Selection rate measures actual inclusion. Precision uses selected group members and recall uses all future cases in that group. Attendance counts sessions attended in the last four weeks out of eight. A dash means the denominator is zero.

{groups}

Low attendance contributes directly to the rules and model features. Investigate offline study, scheduling and missing logs before treating the gap as evidence of need. Small group counts and synthetic data limit inference. This audit cannot establish demographic fairness.

## Business case under assumed intervention effects

For each budget, expected additional recoveries equal true positives × contact success × incremental recovery probability. Advisor hours equal all attempts × minutes / 60, including unsuccessful contacts and false flags. The model assigns zero incremental benefit to false flags, assumes constant costs and excludes fixed overhead. Fractional results are expected values for one week. Scenarios change all three assumptions together.

{scenarios(r, method)}

{workflow(trace)}

Regenerate with `python -m evaluation.report`. The local folder receives the unscored spreadsheet, the per-task workflow counts and the weekly top-40 classification audit.
"""


if __name__ == "__main__":
    report = evaluate(ROOT / "local")
    Path(__file__).with_name("report.md").write_text(report, encoding="utf-8")
    readme = ROOT / "README.md"
    start, end = "<!-- results:start -->", "<!-- results:end -->"
    before, rest = readme.read_text(encoding="utf-8").split(start)
    _, after = rest.split(end)
    summary = headline(review(REVIEW_WEEK))
    readme.write_text(f"{before}{start}\n{summary}\n{end}{after}", encoding="utf-8")
    print(summary)
