from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import text
from volve import events

ROOT = Path(__file__).resolve().parents[1]
OIL = "Oil produced (million\u00a0Sm³)"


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
    assert [(m.label, m.value) for m in app.metric] == [
        (OIL, "10.04"),
        ("Water injected (million\u00a0Sm³)", "30.33"),
        ("Voidage replacement ratio", "1.20"),
        ("Oil rate (Sm³/d)", "805"),
        ("Water cut (%)", "80.2"),
        ("Voidage replacement ratio", "1.05"),
    ]
    body = [m.value for m in app.markdown]
    assert "**Field life: 12 Feb 2008 to 17 Sep 2016**" in body
    assert "**Last full month: August 2016**" in body
    assert text.summary_caption("F-12, F-11, F-5", "F-4", True) in [c.value for c in app.caption]


def test_field_overview_draws_five_sections_of_charts(app):
    headings = [m.value for m in app.markdown if m.value.startswith("### ")]
    assert headings == [
        "### Field Summary",
        "### 1. Production",
        "### 2. Voidage Replacement",
        "### 3. Water Cut and Gas-Oil Ratio",
        "### 4. Injection Efficiency",
        "### 5. Oil Rate Against Cumulative Oil",
    ]
    assert len(app.get("plotly_chart")) == 6


def test_daily_view_runs_and_keeps_the_cards(app):
    app.sidebar.radio[1].set_value(text.DAILY).run()
    assert not app.exception
    assert metrics(app)["Oil rate (Sm³/d)"] == "805"


def test_cards_follow_the_date_range(app):
    app.sidebar.slider[0].set_value((date(2012, 1, 1), date(2012, 12, 31))).run()
    assert not app.exception
    assert metrics(app)["Oil rate (Sm³/d)"] == "1,498"
    assert metrics(app)["Water cut (%)"] == "82.9"
    assert metrics(app)[OIL] == "0.57"
    body = [m.value for m in app.markdown]
    assert "**Chosen dates: 01 Jan 2012 to 31 Dec 2012**" in body
    assert "**Last full month: December 2012**" in body


def _well_page(app):
    app.sidebar.radio[0].set_value("2. Well Diagnostics").run()
    assert not app.exception
    return app


def _choose(app, well_type, well):
    next(r for r in app.radio if r.label == "Well type:").set_value(well_type).run()
    app.selectbox[0].set_value(well).run()
    assert not app.exception


def test_well_page_opens_on_f14_over_its_life(app):
    page = _well_page(app)
    assert metrics(page) == {
        "Oil produced (million\u00a0Sm³)": "3.94",
        "Uptime (% of hours)": "89.5",
        "Oil rate while flowing (Sm³/d)": "1,507",
    }
    assert "13 Jul 2008 to 13 Jul 2016" in " ".join(c.value for c in page.caption)
    headings = [m.value for m in page.markdown if m.value.startswith("### ")]
    assert headings == [
        "### F-14",
        "### 1. Production",
        "### 2. Water Cut and Gas-Oil Ratio",
        "### 3. Water Cut Against Cumulative Oil",
        "### 4. Downhole Pressure",
        "### 1. Oil Rate by Well",
        "### 2. Water Cut by Well",
        "### 3. Well Rankings",
        "### 4. Oil Rate While Flowing, by Year",
        "### 5. Activity by Well",
        "### 1. Shut-In Pressure by Well",
        "### 2. Build-Up After Shutting In",
        "### 3. Same-Day Shut-In Readings",
    ]
    assert len(page.get("plotly_chart")) == 13


def test_well_lists_follow_each_wells_role(app):
    page = _well_page(app)
    assert page.selectbox[0].options == ["F-12", "F-14", "F-11", "F-15 D", "F-1 C", "F-5"]
    next(r for r in page.radio if r.label == "Well type:").set_value("Injectors").run()
    assert page.selectbox[0].options == ["F-4", "F-5"]


@pytest.mark.parametrize("resolution", [text.MONTHLY, text.DAILY])
def test_every_well_draws_in_both_views(app, resolution):
    page = _well_page(app)
    page.sidebar.radio[1].set_value(resolution).run()
    for well in ["F-1 C", "F-11", "F-12", "F-15 D", "F-5"]:
        _choose(page, "Producers", well)
        assert len(page.get("plotly_chart")) == (12 if well == "F-5" else 13)
    for well in ["F-4", "F-5"]:
        _choose(page, "Injectors", well)
        assert len(page.get("plotly_chart")) == 1


def test_injector_cards(app):
    page = _well_page(app)
    _choose(page, "Injectors", "F-4")
    assert metrics(page) == {
        "Water injected (million\u00a0Sm³)": "16.24",
        "Uptime (% of hours)": "87.2",
        "Injection rate while injecting (Sm³/d)": "6,063",
    }


def test_a_well_outside_the_range_says_when_it_was_active(app):
    page = _well_page(app)
    page.sidebar.slider[0].set_value((date(2009, 1, 1), date(2009, 12, 31))).run()
    _choose(page, "Producers", "F-11")
    note = " ".join(i.value for i in page.info)
    assert "no days as a producer" in note and "24 Jul 2013" in note


def test_the_old_well_page_claims_are_gone(app):
    page = _well_page(app)
    text = " ".join(m.value for m in page.markdown)
    for phrase in ["Leucuta", "Forensic", "Influence", "Connectivity", "Productivity Index", "Performance Matrix"]:
        assert phrase not in text


def test_sidebar_credits_the_data(app):
    assert [c.value for c in app.sidebar.caption] == [text.CREDIT]


def test_every_card_carries_a_definition(app):
    assert {m.help for m in app.metric} == set(text.FIELD_CARD_HELP.values())
    page = _well_page(app)
    assert [m.help for m in page.metric] == [text.WELL_CARD_HELP[m.label.split(" (")[0]] for m in page.metric]


def test_each_field_section_says_what_is_plotted_and_what_it_shows(app):
    captions = [c.value for c in app.caption]
    for plotted in [text.field_production_plotted(True), text.voidage_plotted(True), text.phase_plotted(True)]:
        assert plotted in captions
    body = [m.value for m in app.markdown]
    for shows in [text.FIELD_PRODUCTION_SHOWS, text.VOIDAGE_SHOWS, text.PHASE_SHOWS, text.PHASE_MAY_2008]:
        assert shows in body
    assert text.EFFICIENCY_SHOWS in body and text.RATE_CUMULATIVE_SHOWS in body


def test_f12_page_carries_its_events_and_its_gauge_record(app):
    page = _well_page(app)
    _choose(page, "Producers", "F-12")
    body = [m.value for m in page.markdown]
    for event in events.EVENTS:
        assert f"**{event.when}.** {event.note}" in body
    assert any("rose by a median of 0.34 bar over 5 shut-in periods" in m for m in body)
    assert text.gauge_failed(pd.Timestamp("2010-10-12")) in body
