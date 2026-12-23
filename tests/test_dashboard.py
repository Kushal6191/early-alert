from streamlit.testing.v1 import AppTest

from data.store import ROOT, contact_history, database
from evaluation.analysis import review
from evaluation.metrics import BASE
from riskengine.ranking import DEFAULT_K, default_method


def dashboard(tmp_path, monkeypatch):
    monkeypatch.setenv("EARLY_ALERT_DB", str(tmp_path / "demo.sqlite"))
    return AppTest.from_file(str(ROOT / "app/dashboard.py"), default_timeout=40).run()


def test_queue_filters_and_contact_persistence(tmp_path, monkeypatch):
    app = dashboard(tmp_path, monkeypatch)
    assert not app.exception
    assert app.dataframe[0].value.Rank.is_monotonic_increasing
    sid = app.dataframe[0].value.iloc[0]["Student"]
    action = app.dataframe[0].value.iloc[0]["Next action"]
    app.text_input[0].set_value(sid.lower()).run()
    assert len(app.dataframe[0].value) == 1
    assert app.selectbox[0].value == action
    app.radio[0].set_value("Phone")
    app.button[0].click().run()
    assert not app.exception
    assert app.subheader[0].value.endswith("· 0")
    assert not app.button
    app.sidebar.radio[1].set_value("Contacted").run()
    assert app.dataframe[0].value.Student.tolist() == [sid]
    with database() as db:
        assert contact_history(db, 8)[sid][0][:3] == [8, action, "Phone"]
    app.sidebar.slider[0].set_value(7).run()
    assert not app.dataframe
    assert not app.exception


def test_unflagged_lookup_and_no_results(tmp_path, monkeypatch):
    app = dashboard(tmp_path, monkeypatch)
    app.sidebar.radio[1].set_value("All learners")
    app.text_input[0].set_value("S0256").run()
    assert not app.exception
    assert app.dataframe[0].value["Next action"].tolist() == ["Monitor"]
    assert not app.button
    app.sidebar.selectbox[2].set_value("Escalate").run()
    assert not app.dataframe and app.info
    assert not app.exception


def test_all_replay_cases_in_streamlit(tmp_path, monkeypatch):
    import csv

    from data.generate import generate
    from evaluation.replay import TASKS, from_sheet, read_sheet, write_sheet

    app = dashboard(tmp_path, monkeypatch)
    app.sidebar.radio[1].set_value("All learners")
    path = tmp_path / "synthetic.csv"
    write_sheet({s: h[:8] for s, h in generate()}, path)
    sheet = read_sheet(path)
    with TASKS.open(encoding="utf-8") as stream:
        for task in csv.DictReader(stream):
            sid = task["student_id"]
            expected = from_sheet(sheet, sid).decision
            app.text_input[0].set_value(sid).run()
            assert not app.exception
            row = app.dataframe[0].value.iloc[0]
            assert (row["Student"], row["Points"], row["Next action"]) == (
                sid,
                expected.score,
                expected.action,
            )
            assert sid in app.subheader[1].value
            assert all(
                any(reason in item.value for item in app.markdown) for reason in expected.reasons
            )


def test_capacity_survives_filters_and_reranking(tmp_path, monkeypatch):
    app = dashboard(tmp_path, monkeypatch)
    assert len(app.dataframe[0].value) == 40
    counts = review(8).counts(default_method(), DEFAULT_K)
    assert [m.value for m in app.metric] == [
        f"{counts.precision:.1%}",
        f"{counts.recall:.1%}",
        f"{BASE.per_hour(counts):.3f}",
        str(counts.fp),
    ]
    assert app.expander[0].label == "Why this rank"
    app.sidebar.slider[1].set_value(20).run()
    original = app.dataframe[0].value
    assert len(original) == 20
    course = original.iloc[0]["Course"]
    app.sidebar.selectbox[1].set_value(course).run()
    assert set(app.dataframe[0].value.Student) == set(original[original.Course == course].Student)
    app.sidebar.selectbox[1].set_value("All courses").run()
    app.button[0].click().run()
    assert len(app.dataframe[0].value) == 19
    app.sidebar.selectbox[0].set_value("Rules").run()
    assert len(app.dataframe[0].value) == 19
    assert app.dataframe[0].value.Points.is_monotonic_decreasing
    app.sidebar.radio[1].set_value("Waitlist").run()
    assert not app.button
    assert not app.exception


def test_comparison_page_and_incomplete_followup(tmp_path, monkeypatch):
    app = dashboard(tmp_path, monkeypatch)
    app.sidebar.radio[0].set_value("Model comparison").run()
    assert not app.exception
    assert len(app.dataframe[0].value) == 9
    assert len(app.dataframe[1].value) == 7
    app.sidebar.slider[0].set_value(14).run()
    assert app.info and not app.metric
    app.sidebar.radio[0].set_value("Outreach queue").run()
    assert not app.metric and len(app.dataframe[0].value) == 40
    assert not app.exception
