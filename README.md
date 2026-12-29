# Early Alert

**[Try the live demo](https://kushalankush-early-alert.streamlit.app/)** (free hosting: if it is asleep, press the wake button and wait about a minute)

**Problem:** An advising team can contact 40 students a week, but far more are flagged. Who comes first?  
**What I built:** A risk ranking, a weekly outreach queue with the reason for each case, and a contact log.  
**Result:** With the same 40 contacts, the model found 19 of 74 future cases; the next best method found 14.  
**Data:** Synthetic: 600 generated learners.

![Early Alert outreach queue](docs/screenshot.png)

A weekly advising queue for a team with **40 outreach slots**. It ranks learners, explains the evidence behind each suggested action and keeps a weekly contact log.

<!-- results:start -->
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
<!-- results:end -->

[Evaluation and sensitivity tables](evaluation/report.md) · [Run locally](#run-locally) · [Six-person study](evaluation/study.md)

## The decision behind the design

I worked as a product manager on learning programs serving 2,000+ students across 27 partner universities. For this portfolio project, I designed the review workflow, the risk rules and the evaluation around one question. **Who should an advisor contact before the next deadline when there are more flags than available hours?**

I kept the waitlist visible and added a warning for escalation recommendations that did not get a slot. Every record is simulated. No institutional records are included.

## Run locally

**Supported interpreters** — CPython 3.11, 3.12 and 3.13 with pip and venv. From the extracted project folder, run

```bash
python run.py
```

Use `python3 run.py` if your system uses that executable. The first launch installs the exact dependencies in `.venv` and needs internet access. The launcher checks the active interpreter, the project environment and installed package versions on each run. Open [the local dashboard](http://127.0.0.1:8501) if necessary. It initializes SQLite, fits both models locally and selects the default using a separate validation term. Stop with Ctrl+C.

**Try the workflow**

1. Leave week 8 and capacity 40 selected. Open `S0167` and expand **Why this rank**. Compare the probability with the cutoff, inspect the rule reasons and check the four-week summary.
2. Choose the action actually taken and a channel. **Mark as contacted** saves a local record. No message is sent. Verify it in **Contacted**.
3. Switch the ranking to **Rules** or lower capacity. Previously logged contacts still consume slots. Course and action filters only narrow the view. Use **All learners** to inspect any case.
4. Open **Model comparison** for results at 20, 40 and 60 contacts, calibration and subgroup breakdowns. Backtest metrics describe the original weekly list before any contacts. Weeks 13–14 have no complete follow-up.

## How ranking works

```mermaid
flowchart TD
    A["Training term 6192"] --> B["Logistic regression and calibrated GBM"]
    B --> C["Validation term 6193"]
    C --> D["Default ranking policy"]
    E["Review term 6191 in SQLite"] --> F["Completed weeks only"]
    F --> G["Rules, reasons and actions"]
    F --> H["Model probabilities"]
    B --> H
    G --> I["Eligible pool"]
    H --> J["Order eligible learners"]
    D --> J
    I --> J
    J --> K["Weekly plan and waitlist"]
    K --> L["Advisor review and contact log"]
    E --> M["Two future assignments"]
    M --> N["Offline evaluation"]
    J --> N
```

The [generator](data/generate.py) creates 600 learners, four courses and 14 weeks per term. Each week contains two scheduled sessions, one assignment, logins and LMS minutes. The [loader](data/store.py) restricts visible records to the selected week and earlier.

The [ranker](riskengine/ranking.py) fits logistic regression and a histogram-based gradient boosting classifier on the same predictors. Five grouped calibration folds keep each learner's overlapping weeks together. The validation criterion is total true positives at 40 slots per week over weeks 4–12. Week 8 of a third seed is the main evaluation. The model orders eligible learners by probability, with rule points and learner ID breaking ties. The rules determine eligibility and suggested actions. **Rule reasons explain the recommendation, not the model's internal feature contributions.**

| Signal | Points |
|---|---:|
| Each missed or late assignment in the last two weeks | 30 missed, 15 late |
| LMS minutes at or below half the learner's positive average over the prior three weeks | 20 |
| Last three grades decline strictly by at least 12 points overall, or the last two are both below 60, within four weeks | 30 once |
| No logins and zero LMS minutes for one week or at least two consecutive weeks | 15 or 40 |
| Absent from the last four scheduled sessions | 10 |

The [rule policy](riskengine/rules.py) caps the score at 100. The first applicable action wins.

1. **Escalate** after at least two inactive weeks, or two misses with at least 80 points.
2. **Advisor meeting** for two misses, one miss with at least 50 points, or any score of 65 or more.
3. **Refer to tutoring** when the grade rule fires.
4. **Email nudge** for other scores of 30 or more. **Monitor** below 30.

## Business case and workflow

The estimate is true positives × contact success × recovery uplift. All attempts consume time, including false flags. The [business case](evaluation/report.md#business-case-under-assumed-intervention-effects) varies the three assumptions across each capacity. A higher risk estimate does not establish that a learner will respond better to outreach.

The [30-case replay](evaluation/report.md#workflow-replay) reconstructs the same evidence and decision using either a plain spreadsheet or a review card. The prescribed workflows inspect 121 weekly rows versus 30 summary cards, seven versus four decision fields per task and 270 versus 120 checklist steps in total. A single summary field can contain many values. These counts cannot establish time savings. The [study protocol](evaluation/study.md) reserves the 30% preparation-time and 5-of-6 decision targets for human testing.

## Reproduce the results

[requirements.txt](requirements.txt) pins the full runtime and test dependency graph. [constraints.txt](constraints.txt) mirrors the pins, including platform markers. Install with `python -m pip install -r requirements.txt` in a clean environment, or use the launcher above. For the reference run, use the pinned stack instead of upgrading individual packages.

Training uses seed 6192 for the estimator and the shuffled, learner-grouped calibration folds. The sigmoid calibrator uses the supplied folds and has no separate random state. Native thread pools are limited to one worker. The ranking compares probabilities rounded to 12 decimal places, then rule points, then learner ID.

After launch, run these commands from the project root. On Windows use `.venv\Scripts\python.exe` as the interpreter.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m evaluation.report
.venv/bin/python -m evaluation.study
```

CI runs the tests first, then rebuilds both Markdown files on each supported Python version. It requires a clean `git diff --exit-code -- README.md evaluation/report.md`. Unit tests separately allow one case of variation per model and budget and 0.001 absolute Brier error relative to the committed report. They also check model ordering, calibration group separation and nested budgets.

The report command refreshes the headline table above and [evaluation/report.md](evaluation/report.md). It writes the raw week 8 spreadsheet, workflow counts and weekly classification audit to `local/`. Study files and contact logs stay local. The study command creates a blank worksheet or scores completed trials against an independent reference key.

## Limitations and ethics

- **Fairness.** The [group audit](evaluation/report.md#fairness-audit-for-calibrated-gbm) compares recall by course and attendance. Attendance also feeds the ranking. Check offline study, access barriers and approved leave before interpreting differences. Small groups and a single simulator limit inference.
- **Privacy.** This local demo has no institutional access controls. Keep real learner records out of it.
- **False flags.** A student who recovers independently may count as a false positive. Unflagged learners can still need help. The future outcome is a proxy for need.
- **Human review.** Check context, inspect the waitlist and override recommendations where appropriate. Never automate a penalty, grade or withdrawal from this queue.

[Kushal Swaraj Ankush](https://github.com/Kushal6191) · [MIT license](LICENSE)
