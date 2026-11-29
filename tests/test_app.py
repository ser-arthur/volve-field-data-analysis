from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
CUM_OIL = "Cumulative oil (million\u00a0Sm³)"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.chdir(ROOT)
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
    test.run()
    assert not test.exception
    return test


def metrics(test):
    return {m.label: m.value for m in test.metric}


def test_field_overview_cards_for_the_full_record(app):
    assert metrics(app) == {
        "Oil rate (Sm³/d)": "805",
        "Water cut (%)": "80.2",
        "VRR, surface volumes": "1.05",
        "Cumulative VRR": "1.20",
        CUM_OIL: "10.03",
    }
    caption = " ".join(c.value for c in app.caption)
    assert "August 2016" in caption
    assert "Producers: F-11, F-12, F-5" in caption
    assert "to 31 August 2016" in caption


def test_field_overview_draws_five_sections_of_charts(app):
    headings = [m.value for m in app.markdown if m.value.startswith("### ")]
    assert headings == [
        "### Field-Wide Production Metrics",
        "### 1. Production",
        "### 2. Voidage Replacement",
        "### 3. Water Cut and Gas-Oil Ratio",
        "### 4. Injection Efficiency",
        "### 5. Oil Rate Against Cumulative Oil",
    ]
    assert len(app.get("plotly_chart")) == 6


def test_daily_view_runs_and_keeps_the_cards(app):
    app.sidebar.radio[1].set_value("Daily (Granular)").run()
    assert not app.exception
    assert metrics(app)["Oil rate (Sm³/d)"] == "805"


def test_cards_follow_the_date_range(app):
    app.sidebar.slider[0].set_value((date(2012, 1, 1), date(2012, 12, 31))).run()
    assert not app.exception
    assert metrics(app)["Oil rate (Sm³/d)"] == "1,498"
    assert metrics(app)["Water cut (%)"] == "82.9"
    assert metrics(app)[CUM_OIL] == "7.56"
    assert "December 2012" in " ".join(c.value for c in app.caption)


def test_well_diagnostics_page_still_runs(app):
    app.sidebar.radio[0].set_value("2. Well Diagnostics").run()
    assert not app.exception
