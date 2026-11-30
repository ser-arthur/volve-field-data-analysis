import math
import re
from pathlib import Path

import pandas as pd
import pytest

from dashboard import text
from volve import events

ROOT = Path(__file__).resolve().parents[1]
START, END = pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17")


def computed_text():
    """Every sentence a text function can build, over the cases the page can reach."""
    found = [
        text.summary_caption("August 2016", True, "F-12, F-11, F-5", "F-4", pd.Timestamp("2016-08-31")),
        text.summary_caption("1 to 17 September 2016", False, "F-11", "F-4", END),
        text.well_caption("F-12", "producer", START, END),
        text.well_caption("F-4", "injector", START, END),
        text.well_outside_range("F-5", "producer", pd.Timestamp("2016-04-20"), pd.Timestamp("2016-08-26")),
        text.well_phase_plotted("F-14"),
        text.gauge_failed(pd.Timestamp("2010-10-12")),
        text.no_gauge("F-5"),
        text.build_up_sentence("F-12", 5, 0.34, 0.28),
        text.build_up_sentence("F-11", 3, 6.32, 2.32),
        text.build_up_sentence("F-11", 1, 6.32, math.nan),
    ]
    for monthly in (True, False):
        found += [
            text.field_production_plotted(monthly),
            text.voidage_plotted(monthly),
            text.phase_plotted(monthly),
            text.comparison_rate_plotted(monthly),
            text.comparison_cut_plotted(monthly),
            text.injection_plotted(monthly),
        ]
        for has_arrival in (True, False):
            for has_events in (True, False):
                found.append(text.well_production_plotted("F-12", monthly, has_arrival, has_events))
    found += [text.well_cut_cumulative_plotted(has_events) for has_events in (True, False)]
    for event in events.EVENTS:
        found += [event.tag, event.label, event.when, event.note]
    return found


ALL_TEXT = text.all_fixed_text() + computed_text()
EMOJI = re.compile("[\U0001f000-\U0001faff☀-➿️]")
US_SPELLINGS = re.compile(r"\b(colou?r|center|analyz\w*|behavior\w*|stabiliz\w*|meters?|liters?)\b", re.IGNORECASE)


def test_the_page_uses_every_piece_of_text_and_no_other():
    used = set(re.findall(r"text\.(\w+)", (ROOT / "app.py").read_text(encoding="utf-8")))
    public = {n: v for n, v in vars(text).items() if not n.startswith("_")}
    defined = {n for n, v in public.items() if n.isupper() or getattr(v, "__module__", None) == text.__name__}
    assert used == defined - {"LEVELS_OFF_BELOW", "all_fixed_text"}
    assert all(isinstance(t, str) and t.strip() for t in ALL_TEXT)


@pytest.mark.parametrize("sentence", ALL_TEXT, ids=lambda s: s[:30])
def test_copy_standard(sentence):
    assert "\u2014" not in sentence
    assert not EMOJI.search(sentence)
    assert "rather than" not in sentence.lower()
    assert not re.search(r"\bnot\b[^.;:]*\bbut\b", sentence)
    spelled = US_SPELLINGS.findall(sentence)
    assert all(word.lower() == "colour" for word in spelled), spelled


def test_no_em_dash_in_code_tests_or_docs():
    files = [ROOT / "app.py", *ROOT.glob("dashboard/*.py"), *ROOT.glob("volve/*.py"), *ROOT.glob("tests/*.py")]
    files += [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]
    assert len(files) > 20
    assert all("\u2014" not in f.read_text(encoding="utf-8") for f in files)


def test_build_up_sentence_says_when_a_well_levels_off_within_a_day():
    assert text.build_up_sentence("F-12", 5, 0.34, 0.28) == (
        "From the first to the second full day shut in, F-12's pressure rose by a median of 0.34 bar over 5 "
        "shut-in periods: it levels off within a day."
    )
    assert text.build_up_sentence("F-11", 3, 6.32, 2.32) == (
        "F-11's pressure was still rising on the second day shut in, by a median of 6.3 bar, and by 2.3 bar on the "
        "third, over 3 shut-in periods."
    )
    assert text.build_up_sentence("F-11", 1, 6.32, math.nan) == (
        "F-11's pressure was still rising on the second day shut in, by a median of 6.3 bar, over 1 shut-in period."
    )
    assert text.build_up_sentence("F-12", 0, math.nan, math.nan) is None


def test_summary_caption_names_the_period_and_the_wells():
    assert text.summary_caption("August 2016", True, "F-12, F-11, F-5", "F-4", pd.Timestamp("2016-08-31")) == (
        "August 2016, the last complete month in the selected range. Producers: F-12, F-11, F-5. Injectors: F-4. "
        "Cumulative figures run from the start of the record to 31 August 2016."
    )
    inside_a_month = text.summary_caption("1 to 17 September 2016", False, "F-11", "F-4", END)
    assert inside_a_month.startswith("1 to 17 September 2016, the selected range.")


def test_daily_view_notes_appear_only_in_the_daily_view():
    assert "stops at 4" in text.voidage_plotted(monthly=False)
    assert "stops at 4" not in text.voidage_plotted(monthly=True)
    assert "blank on days" in text.phase_plotted(monthly=False)
    assert "blank on days" not in text.phase_plotted(monthly=True)


def readme_paragraphs():
    """The README's prose, without code blocks."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    prose = re.sub(r"```.*?```", "", readme, flags=re.DOTALL)
    return [p.strip() for p in prose.split("\n\n") if p.strip()]


@pytest.mark.parametrize("paragraph", readme_paragraphs(), ids=lambda p: p[:30])
def test_readme_follows_the_copy_standard(paragraph):
    test_copy_standard(paragraph)
