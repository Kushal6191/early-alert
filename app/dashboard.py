"""Single-advisor workspace for a synthetic university term."""

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data.generate import COURSES, REVIEW_WEEK, WEEKS
from data.store import contact_history, database, log_contact, snapshot
from evaluation.analysis import review
from evaluation.metrics import BASE, segments
from riskengine.queue import review_card
from riskengine.ranking import (
    CUTOFFS,
    DEFAULT_K,
    GBM,
    LOGIT,
    METHODS,
    RULES,
    default_method,
    rank,
    validation_hits,
)
from riskengine.rules import ESCALATE, GUIDANCE, MONITOR, THRESHOLD

st.set_page_config(page_title="Early Alert · Advisor workspace", layout="wide")
st.markdown(
    """
<style>
.block-container {padding-top: 3.1rem; max-width: 1560px;}
[data-testid="stMetric"] {background: white; border: 1px solid #dce5eb;
border-radius: 12px; padding: 12px 16px; }
[data-testid="stVerticalBlockBorderWrapper"] {background: white; }
.eyebrow {font-size: .74rem; color: #116B66; letter-spacing: .14em; font-weight: 750;}
h1, h2, h3 {letter-spacing: -.025em;}
</style>
""",
    unsafe_allow_html=True,
)


def trend(history, column, title, color):
    rows = pd.DataFrame([{"Week": w.week, title: getattr(w, column)} for w in history])
    chart = (
        alt.Chart(rows)
        .mark_line(
            color=color,
            point=alt.OverlayMarkDef(filled=True, size=42),
            invalid="break-paths-show-domains",
        )
        .encode(
            x=alt.X(
                "Week:Q", axis=alt.Axis(tickMinStep=1, grid=False), scale=alt.Scale(zero=False)
            ),
            y=alt.Y(
                f"{title}:Q",
                scale=alt.Scale(domain=[0, 100]) if column == "score" else alt.Scale(zero=True),
            ),
            tooltip=["Week:Q", alt.Tooltip(f"{title}:Q", format=".0f")],
        )
        .properties(height=140)
    )
    st.altair_chart(chart, use_container_width=True)


def detail(case, log, week, ranking, method, position, budget, in_plan):
    sid = case.student.student_id
    decision = case.decision
    last = case.history[-1]
    st.markdown('<div class="eyebrow">CASE REVIEW</div>', unsafe_allow_html=True)
    st.subheader(f"{sid} · {decision.score} points")
    st.caption(f"{case.student.course}  /  Week {week} of {WEEKS}")
    st.markdown(f"**{decision.action}**")
    st.write(GUIDANCE[decision.action])
    with st.expander("Why this rank", expanded=True):
        model = GBM if method == RULES else method
        probability = ranking.probabilities[model][sid]
        label = (
            f"Rank {position} of {len(ranking.orders[method])}"
            if position
            else "Below the rule threshold"
        )
        st.markdown(f"**{label}** · {probability:.1%} estimated risk ({model})")
        if position and method != RULES:
            rule_position = ranking.orders[RULES].index(sid) + 1
            cutoff = ranking.top(method, budget)[-1]
            floor = ranking.probabilities[method][cutoff]
            st.caption(
                f"Rank by points alone · {rule_position}. Original top-{budget} cutoff · {floor:.1%}."
            )
        if method == RULES:
            st.caption("Sorted by points. The probability is shown for reference only.")
        else:
            st.caption(
                "Probability of two upcoming missed or low grades. Eligible cases sort by probability, then points and ID. The rules below explain the action."
            )
        for reason in decision.reasons:
            st.markdown(f"- {reason}")
        if not decision.reasons:
            st.caption("No rule triggered this week.")
        if decision.score == 100:
            st.caption("Rule points are capped at 100.")
    st.markdown("**Recent observations**")
    st.caption(review_card(case).observations.replace("\n", "  \n"))
    if log and log[0][0] == week:
        st.success(f"Contact recorded by {log[0][2].lower()} for week {week}.")
    elif decision.flagged and not in_plan:
        st.info("Outside the current contact plan. Review the weekly limit before logging.")
    elif decision.flagged:
        with st.form(f"contact-{sid}-{week}"):
            choices = [a for a in GUIDANCE if a != MONITOR]
            action = st.selectbox(
                "Action taken",
                choices,
                index=choices.index(decision.action),
            )
            channel = st.radio("Channel", ["Email", "Phone", "In person", "Video"], horizontal=True)
            if st.form_submit_button("Mark as contacted", type="primary", width="stretch"):
                with database() as db:
                    saved = log_contact(db, sid, week, action, channel, capacity=budget)
                st.session_state.notice = f"{sid} · Week {week} · " + (
                    "Contact saved." if saved else "Already recorded or budget reached."
                )
                st.session_state.revision += 1
                st.rerun()
        st.caption("Logs a completed contact locally. No message is sent.")
    if log:
        with st.expander(f"Contact history ({len(log)})"):
            for period, action, channel, timestamp in log:
                st.write(f"**Week {period}** · {action} via {channel}")
                st.caption(f"{timestamp} UTC")
    st.divider()
    st.markdown("**Learning history**")
    st.caption(f"This week · {last.logins} logins · {last.attended}/2 sessions · {last.submission}")
    minutes, grades = st.tabs(["LMS activity", "Grades"])
    with minutes:
        trend(case.history, "minutes", "Minutes", "#116B66")
    with grades:
        trend(case.history, "score", "Score", "#4264AB")
        st.caption("Gaps indicate missed assignments.")
    with st.expander("Weekly records"):
        st.dataframe(
            pd.DataFrame([vars(w) for w in case.history]), hide_index=True, width="stretch"
        )


def headline(week, method, budget):
    if week not in CUTOFFS:
        st.info("Two future weeks are unavailable. No retrospective performance is shown.")
        return
    r = review(week)
    c = r.counts(method, budget)
    for col, label, value in zip(
        st.columns(4),
        [f"Precision@{budget}", f"Recall@{budget}", "Est. helped / hour", "False flags"],
        [f"{c.precision:.1%}", f"{c.recall:.1%}", f"{BASE.per_hour(c):.3f}", str(c.fp)],
    ):
        col.metric(label, value)
    st.caption(
        f"Week {week} backtest · {c.tp} of {len(r.positives)} future cases identified in the original top {budget}. "
        "Estimated additional recoveries assume 70% reach, 20% uplift and 10 minutes per attempt. "
        "Course filters and contact logs do not change this benchmark."
    )


def compare_page(week, method, budget):
    st.title("Model comparison")
    if week not in CUTOFFS:
        st.info("Choose week 4–12 for complete follow-up.")
        return
    r = review(week)
    st.caption(
        f"Week {week} · {len(r.ranking.orders[method])} eligible learners · Common threshold of {THRESHOLD} points"
    )
    headline(week, method, budget)
    st.subheader("Capacity tradeoffs")
    frame = pd.DataFrame(r.comparison())
    chart = (
        alt.Chart(frame)
        .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(
            x=alt.X("K:O", title="Weekly contacts"),
            xOffset="Method:N",
            y=alt.Y("True:Q", title="Future cases identified"),
            color=alt.Color(
                "Method:N",
                scale=alt.Scale(domain=list(METHODS), range=["#95A8BE", "#4467AA", "#08756B"]),
                legend=alt.Legend(orient="bottom"),
            ),
            tooltip=["K:O", "Method:N", "True:Q", "False flags:Q"],
        )
        .properties(height=200)
    )
    st.altair_chart(chart, use_container_width=True)
    for col in ["Precision@K", "Recall@K"]:
        frame[col] = frame[col].map("{:.1%}".format)
    frame["Est. helped/h"] = frame["Est. helped/h"].map("{:.3f}".format)
    st.dataframe(frame, hide_index=True, width="stretch", height=360)
    st.subheader("Calibration and model choice")
    scores = r.scores()
    st.write(
        f"**Brier score** · Logistic regression {scores[LOGIT]:.4f} · Calibrated GBM {scores[GBM]:.4f}"
    )
    st.caption(
        "Lower is better. This uses all 600 synthetic learners. Rule points are not probabilities."
    )
    st.write(
        f"**Default** · {default_method()} led the separate validation term at 40 slots per week."
    )
    st.caption(
        "True positives over nine validation weeks · "
        + " · ".join(f"{name} {n}" for name, n in validation_hits().items())
    )
    st.subheader("Who gets a slot?")
    st.caption(
        f"{method} · Top {budget} globally · Attendance counts the last eight scheduled sessions. A dash indicates an empty denominator."
    )

    def percent(v):
        return "—" if v is None else f"{v:.1%}"

    rows = []
    for dimension, label, n, flags, c in segments(r.ranking, r.positives, method, budget):
        rows.append(
            {
                "Slice": dimension,
                "Group": label,
                "Learners": n,
                "Flag rate": percent(flags / n),
                "Selected": c.tp + c.fp,
                "Cases": c.tp + c.fn,
                "Precision": percent(c.precision),
                "Recall": percent(c.recall),
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption(
        "Check for differences in access or offline study. Small synthetic groups cannot establish fairness."
    )


def main():
    st.session_state.setdefault("revision", 0)
    default = default_method()
    with st.sidebar:
        st.markdown(
            '<div class="eyebrow">EARLY ALERT &nbsp; / &nbsp; V3</div>', unsafe_allow_html=True
        )
        page = st.radio("Workspace", ["Outreach queue", "Model comparison"])
        week = st.slider("Completed week", 4, WEEKS, REVIEW_WEEK)
        budget = st.slider("Weekly contact capacity", 5, 100, DEFAULT_K, step=5)
        method = st.selectbox("Ranking", METHODS, index=METHODS.index(default))
        st.caption(f"Validation choice · {default}")
        if page == "Outreach queue":
            st.divider()
            status = st.radio("View", ["This week's plan", "Waitlist", "Contacted", "All learners"])
            course = st.selectbox("Course", ["All courses", *COURSES])
            action = st.selectbox("Next action", ["All actions", *GUIDANCE])
            minimum = st.slider("Minimum points", 0, 100, 0, step=5)
            query = st.text_input("Student ID", placeholder="e.g. S0167").strip().upper()
            st.caption(
                f"Eligibility starts at {THRESHOLD} points. Filters narrow the view without reallocating slots."
            )
        st.caption("Synthetic data only · Local demo")
    st.markdown(
        f'<div class="eyebrow">ADVISING &nbsp; / &nbsp; WEEK {week} &nbsp; / &nbsp; SYNTHETIC TERM</div>',
        unsafe_allow_html=True,
    )
    if page == "Model comparison":
        compare_page(week, method, budget)
        return
    with database() as db:
        ranking = rank(snapshot(db, week))
        logs = contact_history(db, week)
    cases = ranking.cases
    contacted = {sid for sid, records in logs.items() if records[0][0] == week}
    order = ranking.orders[method]
    positions = {sid: i for i, sid in enumerate(order, 1)}
    plan = ranking.pending(method, budget, contacted)
    waitlist = [sid for sid in order if sid not in plan and sid not in contacted]
    st.title("Outreach queue")
    st.caption(
        f"{method} · {len(order)} flagged · {len(contacted)} logged · {len(plan)} slots pending · {len(waitlist)} on waitlist"
    )
    st.progress(
        min(1.0, len(contacted) / budget), text=f"Weekly contacts · {len(contacted)} / {budget}"
    )
    if len(contacted) > budget:
        st.warning("The new limit is below contacts already recorded. Existing logs are preserved.")
    headline(week, method, budget)
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"))

    unflagged = [sid for sid in cases if sid not in positions]
    views = {
        "This week's plan": plan,
        "Waitlist": waitlist,
        "Contacted": [sid for sid in order + unflagged if sid in contacted],
        "All learners": order + unflagged,
    }
    visible = []
    for sid in views[status]:
        case = cases[sid]
        decision = case.decision
        if (
            course not in ("All courses", case.student.course)
            or query not in sid
            or decision.score < minimum
            or action not in ("All actions", decision.action)
        ):
            continue
        visible.append(
            {
                "Rank": positions.get(sid),
                "Student": sid,
                "Points": decision.score,
                "Next action": decision.action,
                "Course": case.student.course,
            }
        )
    left, right = st.columns([1.55, 1], gap="medium")
    with left:
        st.subheader(f"{status} · {len(visible)}")
        if not visible:
            st.info("No matching learners. Change filters or switch to All learners.")
        else:
            st.caption("Select a row to inspect the evidence and record outreach.")
            event = st.dataframe(
                pd.DataFrame(visible),
                height=min(458, 42 + 35 * len(visible)),
                hide_index=True,
                width="stretch",
                on_select="rerun",
                selection_mode="single-row",
                key=f"queue-{week}-{method}-{budget}-{course}-{status}-{action}-{minimum}-{query}-{st.session_state.revision}",
                column_config={"Rank": st.column_config.NumberColumn(format="%d")},
            )
            selected = event.selection.rows
            index = selected[0] if selected and selected[0] < len(visible) else 0
            sid = visible[index]["Student"]
            with right, st.container(border=True):
                detail(
                    cases[sid],
                    logs.get(sid, []),
                    week,
                    ranking,
                    method,
                    positions.get(sid),
                    budget,
                    sid in plan,
                )
        st.markdown("**Remaining plan by action**")
        counts = pd.DataFrame(
            [
                {"Action": a, "Cases": sum(cases[s].decision.action == a for s in plan)}
                for a in GUIDANCE
                if a != MONITOR
            ]
        )
        chart = alt.Chart(counts).encode(
            y=alt.Y("Action:N", sort="-x", title=None),
            x=alt.X(
                "Cases:Q",
                axis=alt.Axis(tickMinStep=1),
                scale=alt.Scale(domain=[0, max(1, counts["Cases"].max() * 1.2)]),
            ),
            tooltip=["Action", "Cases"],
        )
        st.altair_chart(
            (
                chart.mark_bar(color="#207D78", cornerRadiusEnd=4, size=19)
                + chart.mark_text(align="left", dx=6).encode(text="Cases:Q")
            ).properties(height=145),
            use_container_width=True,
        )
        urgent = sum(cases[s].decision.action == ESCALATE for s in waitlist)
        if urgent:
            st.warning(
                f"{urgent} escalation recommendations are on the waitlist. Review them with the advising lead."
            )
        st.caption("Use Model comparison to review 20, 40 and 60 contacts side by side.")


main()
