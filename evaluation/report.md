# Early Alert · Capacity evaluation

**Calibrated GBM at 40 contacts per week** identified 19 of 74 future cases in week 8. Precision@40 was **47.5%**, recall@40 was **25.7%** and the base scenario projects **0.399 students helped per advisor hour**. The list included 21 false flags and missed 55 future cases. The strongest alternative identified 14 cases with the same budget.

| K | Ranking | TP | FP | FN | Precision@K | Recall@K | Est. helped/hour |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 20 | Rules | 9 | 11 | 65 | 45.0% | 12.2% | 0.378 |
| 20 | Logistic regression | 6 | 14 | 68 | 30.0% | 8.1% | 0.252 |
| 20 | Calibrated GBM | 9 | 11 | 65 | 45.0% | 12.2% | 0.378 |
| 40 | Rules | 14 | 26 | 60 | 35.0% | 18.9% | 0.294 |
| 40 | Logistic regression | 14 | 26 | 60 | 35.0% | 18.9% | 0.294 |
| 40 | Calibrated GBM | 19 | 21 | 55 | 47.5% | 25.7% | 0.399 |
| 60 | Rules | 21 | 39 | 53 | 35.0% | 28.4% | 0.294 |
| 60 | Logistic regression | 25 | 35 | 49 | 41.7% | 33.8% | 0.350 |
| 60 | Calibrated GBM | 31 | 29 | 43 | 51.7% | 41.9% | 0.434 |

All 600 learners are synthetic. A future case means both upcoming assignments are missing or below 60. Precision divides true positives by selections. Recall divides by all future cases, including learners below the rule threshold.

**Helped/hour is a scenario estimate.** It counts additional recoveries under assumed 70% successful contact, 20% incremental recovery among reached true cases and 10 minutes per attempt. The base scenario projects 2.66 additional recoveries over 6.67 hours. The simulation contains no observed intervention effects.

## Reproduction settings

Supported CPython versions are 3.11–3.13. This run used numpy 2.2.6, scipy 1.15.3, scikit-learn 1.7.2, joblib 1.5.2, threadpoolctl 3.6.0. Install the full [pinned requirements](../requirements.txt) with the [constraints](../constraints.txt). All numerical thread pools use one worker. Probability ties at 12 decimal places break by descending rule points, then ascending ID.

## How the weekly list is built

At 30 points the policy flags 211 learners, including 59 future cases. The threshold alone excludes 15 future cases. The full list has 152 false flags, 28.0% precision, 79.7% recall and a 28.9% false-positive rate across unaffected learners. All rankers compete for the same seats in this pool. Rules sort by points, models sort by probability, then points. Final ties use learner ID. Each learner can use at most one slot per week.

- **Training** uses seed 6192, with weekly cutoffs 4–12. Each feature window ends before the two outcome weeks. Both models see the same predictors. The GBM and the shuffled five-fold learner split use seed 6192. The sigmoid calibrator receives these fixed folds. Each estimator and its calibrator use disjoint learners.
- **Selection** uses a separate term, seed 6193. Sum true positives in the first 40 across nine weekly reviews (360 opportunities). Results were Rules **157**, Logistic regression **152**, Calibrated GBM **193**. The highest total selects Calibrated GBM. Ties favor rules, then logistic regression. Repeated learner-weeks count separately.
- **Evaluation** uses seed 6191. Week 8 is the main snapshot. Outcome labels and simulated disruption types never enter the scoring inputs. All terms share a simulator, so the figures cannot establish external validity.

## Calibration

Week 8 Brier scores across all 600 learners were Logistic regression **0.0949**, Calibrated GBM **0.0825**. The Brier score averages squared probability errors. Lower is better. Rule points have no probability interpretation. Bins include the lower bound, with 100% included in the final bin. Empty bins are omitted.

| Model | Probability | N | Mean prediction | Observed |
| --- | --- | --- | --- | --- |
| Logistic regression | 0–20% | 494 | 5.2% | 6.1% |
| Logistic regression | 20–40% | 59 | 28.8% | 45.8% |
| Logistic regression | 40–60% | 33 | 46.6% | 42.4% |
| Logistic regression | 60–80% | 14 | 67.9% | 21.4% |
| Calibrated GBM | 0–20% | 460 | 3.9% | 4.1% |
| Calibrated GBM | 20–40% | 91 | 29.4% | 31.9% |
| Calibrated GBM | 40–60% | 42 | 47.3% | 50.0% |
| Calibrated GBM | 60–80% | 7 | 68.2% | 71.4% |

## Stability at 40 contacts

| Week | Cases | Rules TP | Logistic regression TP | Calibrated GBM TP | Default P@40 | Default R@40 | Est. helped/hour |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 4 | 33 | 11 | 12 | 17 | 42.5% | 51.5% | 0.357 |
| 5 | 56 | 13 | 11 | 18 | 45.0% | 32.1% | 0.378 |
| 6 | 66 | 21 | 16 | 24 | 60.0% | 36.4% | 0.504 |
| 7 | 72 | 14 | 11 | 15 | 37.5% | 20.8% | 0.315 |
| 8 | 74 | 14 | 14 | 19 | 47.5% | 25.7% | 0.399 |
| 9 | 74 | 13 | 12 | 18 | 45.0% | 24.3% | 0.378 |
| 10 | 63 | 20 | 19 | 23 | 57.5% | 36.5% | 0.483 |
| 11 | 58 | 17 | 16 | 18 | 45.0% | 31.0% | 0.378 |
| 12 | 42 | 16 | 14 | 15 | 37.5% | 35.7% | 0.315 |

These are overlapping windows of the same cohort. Weeks 13–14 have no complete follow-up. The dashboard still ranks those weeks without showing retrospective metrics.

## Fairness audit for Calibrated GBM

Each table slices one globally ranked list. Flag rate measures eligibility before the budget. Selection rate measures actual inclusion. Precision uses selected group members and recall uses all future cases in that group. Attendance counts sessions attended in the last four weeks out of eight. A dash means the denominator is zero.

### K = 20

| Slice | Group | N | Rule flag rate | Selected | Selection rate | TP | Future cases | Precision@K | Recall@K |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Course | Applied Statistics | 150 | 34.7% | 5 | 3.3% | 2 | 19 | 40.0% | 10.5% |
| Course | Data Analytics | 150 | 35.3% | 5 | 3.3% | 3 | 23 | 60.0% | 13.0% |
| Course | Operations | 150 | 37.3% | 4 | 2.7% | 2 | 17 | 50.0% | 11.8% |
| Course | Product Design | 150 | 33.3% | 6 | 4.0% | 2 | 15 | 33.3% | 13.3% |
| Attendance | 0–3 | 53 | 83.0% | 9 | 17.0% | 3 | 9 | 33.3% | 33.3% |
| Attendance | 4–6 | 169 | 49.7% | 4 | 2.4% | 4 | 30 | 100.0% | 13.3% |
| Attendance | 7–8 | 378 | 22.0% | 7 | 1.9% | 2 | 35 | 28.6% | 5.7% |

### K = 40

| Slice | Group | N | Rule flag rate | Selected | Selection rate | TP | Future cases | Precision@K | Recall@K |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Course | Applied Statistics | 150 | 34.7% | 9 | 6.0% | 5 | 19 | 55.6% | 26.3% |
| Course | Data Analytics | 150 | 35.3% | 9 | 6.0% | 6 | 23 | 66.7% | 26.1% |
| Course | Operations | 150 | 37.3% | 12 | 8.0% | 5 | 17 | 41.7% | 29.4% |
| Course | Product Design | 150 | 33.3% | 10 | 6.7% | 3 | 15 | 30.0% | 20.0% |
| Attendance | 0–3 | 53 | 83.0% | 12 | 22.6% | 5 | 9 | 41.7% | 55.6% |
| Attendance | 4–6 | 169 | 49.7% | 11 | 6.5% | 8 | 30 | 72.7% | 26.7% |
| Attendance | 7–8 | 378 | 22.0% | 17 | 4.5% | 6 | 35 | 35.3% | 17.1% |

Course recall spans 20.0% (Product Design) to 29.4% (Operations), a 9.4 percentage-point gap.

Attendance recall spans 17.1% (7–8) to 55.6% (0–3), a 38.4 percentage-point gap.

### K = 60

| Slice | Group | N | Rule flag rate | Selected | Selection rate | TP | Future cases | Precision@K | Recall@K |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Course | Applied Statistics | 150 | 34.7% | 15 | 10.0% | 9 | 19 | 60.0% | 47.4% |
| Course | Data Analytics | 150 | 35.3% | 14 | 9.3% | 11 | 23 | 78.6% | 47.8% |
| Course | Operations | 150 | 37.3% | 17 | 11.3% | 6 | 17 | 35.3% | 35.3% |
| Course | Product Design | 150 | 33.3% | 14 | 9.3% | 5 | 15 | 35.7% | 33.3% |
| Attendance | 0–3 | 53 | 83.0% | 15 | 28.3% | 6 | 9 | 40.0% | 66.7% |
| Attendance | 4–6 | 169 | 49.7% | 22 | 13.0% | 15 | 30 | 68.2% | 50.0% |
| Attendance | 7–8 | 378 | 22.0% | 23 | 6.1% | 10 | 35 | 43.5% | 28.6% |

Low attendance contributes directly to the rules and model features. Investigate offline study, scheduling and missing logs before treating the gap as evidence of need. Small group counts and synthetic data limit inference. This audit cannot establish demographic fairness.

## Business case under assumed intervention effects

For each budget, expected additional recoveries equal true positives × contact success × incremental recovery probability. Advisor hours equal all attempts × minutes / 60, including unsuccessful contacts and false flags. The model assigns zero incremental benefit to false flags, assumes constant costs and excludes fixed overhead. Fractional results are expected values for one week. Scenarios change all three assumptions together.

| K | Scenario | Reach | Uplift | Min/case | Hours | Est. helped | Est. helped/hour |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 20 | Conservative | 50.0% | 10.0% | 15 | 5.00 | 0.45 | 0.090 |
| 20 | Base | 70.0% | 20.0% | 10 | 3.33 | 1.26 | 0.378 |
| 20 | Optimistic | 85.0% | 30.0% | 8 | 2.67 | 2.29 | 0.861 |
| 40 | Conservative | 50.0% | 10.0% | 15 | 10.00 | 0.95 | 0.095 |
| 40 | Base | 70.0% | 20.0% | 10 | 6.67 | 2.66 | 0.399 |
| 40 | Optimistic | 85.0% | 30.0% | 8 | 5.33 | 4.84 | 0.908 |
| 60 | Conservative | 50.0% | 10.0% | 15 | 15.00 | 1.55 | 0.103 |
| 60 | Base | 70.0% | 20.0% | 10 | 10.00 | 4.34 | 0.434 |
| 60 | Optimistic | 85.0% | 30.0% | 8 | 8.00 | 7.90 | 0.988 |

## Workflow replay

The [30 tasks](tasks.csv) cover all five decisions. Each task starts with a learner ID and ends with one action and supporting evidence. All 30 review cards matched the spreadsheet reconstruction, including the observations and reasons. Both paths use the same policy, so agreement checks implementation consistency only.

| Protocol | Records read | Distinct decision fields | Field checks across tasks | Checklist steps |
| --- | --- | --- | --- | --- |
| Raw spreadsheet | 121 | 7 | 210 | 270 |
| Review card | 30 | 4 | 120 | 120 |

- Spreadsheet fields — student_id, week, logins, minutes, attended, submission, score. Inspect the last four weekly records and continue backward only if needed to establish the last active week. The export is sorted by ID and week. Course and data provenance are metadata.
- Card fields — student_id, observations, reasons, action. One record groups the same underlying signals in a summary. Rank, course and model probability are optional context for these action-choice tasks.
- Spreadsheet checklist — filter by ID → locate review window → check submissions → compare activity to baseline → check grades → check inactivity → check attendance → combine points → choose action.
- Card checklist — find ID → check summarized observations → check rule reasons → confirm or override action.

The protocol counts each field once per task, regardless of how many rows use it. These are structural counts, not observations of clicks, effort or time. A summary field can contain several values. Opening the full history would add work. The [human study](study.md) is still required for the 30% time reduction and 5-of-6 action-choice targets.

### Per-task trace

| Task | ID | Decision | Points | Sheet rows | Card rows |
| --- | --- | --- | --- | --- | --- |
| 1 | S0215 | Advisor meeting | 80 | 4 | 1 |
| 2 | S0361 | Email nudge | 30 | 4 | 1 |
| 3 | S0256 | Monitor | 0 | 4 | 1 |
| 4 | S0222 | Refer to tutoring | 45 | 4 | 1 |
| 5 | S0167 | Escalate | 95 | 4 | 1 |
| 6 | S0009 | Refer to tutoring | 30 | 4 | 1 |
| 7 | S0063 | Monitor | 0 | 4 | 1 |
| 8 | S0090 | Advisor meeting | 50 | 4 | 1 |
| 9 | S0289 | Escalate | 100 | 4 | 1 |
| 10 | S0085 | Email nudge | 30 | 4 | 1 |
| 11 | S0102 | Escalate | 90 | 4 | 1 |
| 12 | S0041 | Monitor | 15 | 4 | 1 |
| 13 | S0152 | Email nudge | 30 | 4 | 1 |
| 14 | S0040 | Refer to tutoring | 60 | 4 | 1 |
| 15 | S0043 | Advisor meeting | 70 | 4 | 1 |
| 16 | S0079 | Monitor | 0 | 4 | 1 |
| 17 | S0301 | Email nudge | 30 | 4 | 1 |
| 18 | S0217 | Escalate | 80 | 4 | 1 |
| 19 | S0520 | Advisor meeting | 50 | 4 | 1 |
| 20 | S0318 | Refer to tutoring | 45 | 4 | 1 |
| 21 | S0061 | Email nudge | 45 | 4 | 1 |
| 22 | S0054 | Escalate | 100 | 5 | 1 |
| 23 | S0104 | Refer to tutoring | 30 | 4 | 1 |
| 24 | S0046 | Advisor meeting | 50 | 4 | 1 |
| 25 | S0419 | Monitor | 0 | 4 | 1 |
| 26 | S0349 | Escalate | 100 | 4 | 1 |
| 27 | S0065 | Advisor meeting | 100 | 4 | 1 |
| 28 | S0122 | Monitor | 0 | 4 | 1 |
| 29 | S0032 | Email nudge | 40 | 4 | 1 |
| 30 | S0475 | Refer to tutoring | 60 | 4 | 1 |

Regenerate with `python -m evaluation.report`. The local folder receives the unscored spreadsheet, the per-task workflow counts and the weekly top-40 classification audit.
