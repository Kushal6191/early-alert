# Six-person advisor study

**Status — planned.** No human timing or action-choice data have been collected. This protocol defines what would count as success before the first session.

## Set up

1. Run `python -m evaluation.report` and `python -m evaluation.study` in the project environment. The second command creates a blank `local/trials.csv` without overwriting prior work.
2. Ask two advisors to independently review the 30 [prompts](tasks.csv) using only the unscored `local/synthetic_week8.csv` and the support options below. Resolve differences before recruiting testers. Freeze a two-column `local/reference.csv` with header `task,action` and one decision per task, numbered 1–30. Keep reviewers blind to the queue, the report and future grades.
3. Use these exact decision names in both files.

| Choice | Intended use |
|---|---|
| Monitor | Recheck after the next due date |
| Email nudge | Check on an isolated delay or access issue |
| Refer to tutoring | Offer academic help when coursework appears to be the central difficulty |
| Advisor meeting | Make a recovery plan when several issues overlap |
| Escalate | Ask the advising lead to review sustained disengagement after checking context |

## Run the sessions

Recruit six consenting testers familiar with advising. Use only participant codes P1–P6. Give everyone the same instructions, a practice task outside the 30 cases and a brief break between workflows.

The worksheet assigns 15 cases per workflow to each tester. Three testers start with each workflow. Every case appears three times in each condition, with no repeated case for an individual. The facilitator controls the sheet. Keep the reference key, outcomes and other participants' choices hidden.

- **Spreadsheet** — Open the raw CSV in a spreadsheet application. Allow filters and sorting. Provide the decision definitions above without precomputed scores.
- **Dashboard** — Start in week 8 with All learners and no filters. Allow search, case details and charts. Do not log contacts during the study.
- **Timing** — Start when the ID and prompt appear. Stop when the tester states a decision and cites one supporting observation. Record the exact choice and elapsed seconds. Reset the view between tasks. Pause for unrelated interruptions and note exclusions separately. Do not treat an interrupted trial as zero.

## Score the results

Rerun `python -m evaluation.study` after all 180 trials and the independent key are complete. Keep study files in the ignored local folder.

- **Action choice** — The proposed tester-level criterion is at least 12 correct choices in 15 dashboard cases. The target is at least 5 of 6 testers meeting that criterion. Report each workflow's total correct out of 90 as well.
- **Preparation time** — For each tester calculate one minus their median dashboard seconds divided by their median spreadsheet seconds. The target is a median reduction across testers of at least 30%. Include all valid decisions, even incorrect ones.

Six testers provide exploratory usability evidence. Review disagreements qualitatively. A defensible override may reveal a weakness in the reference key or in a rule. Keep this exercise separate from the synthetic future-outcome evaluation.
