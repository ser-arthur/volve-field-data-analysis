import ast
import inspect
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pytest

from dashboard import figures, well_figures
from volve import data, field, pressure, wells

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = json.loads((ROOT / "volve-walkthrough.ipynb").read_text(encoding="utf-8"))
CODE = [c for c in NOTEBOOK["cells"] if c["cell_type"] == "code"]
SOURCE = "\n".join("".join(c["source"]) for c in CODE)
TEXT = "\n".join("".join(c["source"]) for c in NOTEBOOK["cells"] if c["cell_type"] == "markdown")
START, END = pd.Timestamp("2008-02-12"), pd.Timestamp("2016-09-17")
CHARTS = 44


def run(source, namespace):
    """Run a cell the way Jupyter does and return the value of its last line."""
    tree = ast.parse(source)
    last = tree.body.pop() if isinstance(tree.body[-1], ast.Expr) else None
    exec(compile(tree, "volve-walkthrough.ipynb", "exec"), namespace)
    if last is not None:
        return eval(compile(ast.Expression(last.value), "volve-walkthrough.ipynb", "eval"), namespace)


def test_notebook_code_fits_the_width_github_shows():
    assert max(len(line) for line in SOURCE.splitlines()) <= 100


def test_notebook_was_saved_run_from_the_top_without_errors():
    assert [c["execution_count"] for c in CODE] == list(range(1, len(CODE) + 1))
    outputs = [o for c in CODE for o in c["outputs"]]
    assert not [o for o in outputs if o["output_type"] == "error" or o.get("name") == "stderr"]
    assert len([o for o in outputs if "image/png" in o.get("data", {})]) == CHARTS


def test_notebook_runs_on_the_package_and_its_saved_output_is_current(monkeypatch, capsys):
    shown = []
    monkeypatch.setattr(go.Figure, "show", lambda fig, *args, **kwargs: shown.append(fig))
    namespace = {}
    # The notebook sets both options; the context puts them back for the tests that follow.
    with pd.option_context("display.precision", 6, "display.max_colwidth", 50):
        for cell in CODE:
            result = run("".join(cell["source"]), namespace)
            printed = "".join("".join(o["text"]) for o in cell["outputs"] if o["output_type"] == "stream")
            assert capsys.readouterr().out == printed
            tables = ["".join(o["data"].get("text/html", "")) for o in cell["outputs"] if "data" in o]
            if isinstance(result, pd.DataFrame):
                assert result._repr_html_() == tables[0]
    assert len(shown) == CHARTS


def test_notebook_draws_every_kind_of_chart_for_every_well(days):
    for module in (figures, well_figures):
        for name, function in inspect.getmembers(module, inspect.isfunction):
            if function.__module__ == module.__name__ and not name.startswith("_"):
                assert f"{module.__name__.removeprefix('dashboard.')}.{name}(" in SOURCE
    roles = wells.wells_by_role(days)
    assert all(f'producer_charts("{well}")' in SOURCE for well in roles[wells.PRODUCER])
    assert all(f'injection_chart("{well}")' in SOURCE for well in roles[wells.INJECTOR])


# Figures quoted in the notebook's text that docs/evidence-register.md doesn't list.


@pytest.fixture(scope="module")
def monthly_series(days):
    return {w: wells.well_series(days, w, "producer", True) for w in wells.wells_by_role(days)[wells.PRODUCER]}


@pytest.fixture(scope="module")
def shut_in(days):
    return pressure.shut_in_readings(days)


def test_quoted_columns_and_labels(days):
    sheet = pd.read_excel(data.DATA_PATH, sheet_name=data.DAILY_SHEET, nrows=1)
    assert f"{len(data.COLUMNS)} of the daily sheet's {sheet.shape[1]} columns" in TEXT

    full = (days["hours_state"] == "full").groupby(days["well"]).mean()[["F-12", "F-14", "F-11", "F-15 D"]]
    assert f"on {full.min():.0%} to {full.max():.0%} of their days" in TEXT
    f1c = days[days["well"] == "F-1 C"]
    assert f"F-1 C was shut in on {(f1c['hours_state'] == 'zero').sum()} of its {len(f1c)}" in TEXT

    gauged = days[days["has_row"] & ~days["gauge"].isin(["absent"])]
    assert f"{(gauged['gauge'] == 'live').mean():.0%} of the downhole readings are live" in TEXT
    f12 = gauged[gauged["well"] == "F-12"]
    assert f"zero for the {(f12['gauge'] == 'failed').sum():,} rows that follow" in TEXT
    assert f"a downhole pressure of {f12['dhp'].mean():.0f} bar" in TEXT
    assert f"live readings average {f12.loc[f12['gauge'] == 'live', 'dhp'].mean():.0f} bar" in TEXT

    regimes = field.gor_regimes(days)
    shared = regimes.loc[regimes["common_ratio"], "months"].sum()
    assert f"covers {shared} of the {regimes['months'].sum()} months from July 2008 to August 2016" in TEXT


def test_quoted_f12_and_f14_figures(days, monthly_series, shut_in):
    f12 = monthly_series["F-12"]["cum_oil"]
    before = f12[pd.Timestamp("2014-11-01")]
    assert f"had produced {before:.2f} million Sm³" in TEXT
    assert f"produced another {f12.iloc[-1] - before:.2f} million after it reopened" in TEXT
    readings = shut_in[shut_in["well"] == "F-12"].set_index("date")["dhp"]
    first, last = readings["2008-09"], readings["2010-08-22":"2010-08-31"]
    assert (round(first.min()), round(last.max())) == (277, 318)
    assert "from 277 bar in September 2008 to 318 in August 2010" in TEXT

    assert f"{monthly_series['F-14']['water_cut'].iloc[-1]:.0f}% by the end of its life" in TEXT
    flowing = pressure.flowing(days)
    flowing = flowing[flowing["well"] == "F-14"].set_index("date")["dhp"]
    assert f"a median of {flowing['2008'].median():.0f} bar in 2008 to {flowing['2016'].median():.0f} in 2016" in TEXT
    between = shut_in[(shut_in["well"] == "F-14") & shut_in["date"].between("2010-01-01", "2010-07-31")]
    assert between["date"].dt.strftime("%B %Y").tolist() == ["April 2010"]
    assert f"in April 2010, was {between['dhp'].iloc[0]:.0f} bar" in TEXT


def test_quoted_figures_for_the_newer_wells(days, monthly_series):
    f11 = monthly_series["F-11"]
    assert f"peaked at {f11['oil'].max():,.0f} Sm³/d that {f11['oil'].idxmax():%B}" in TEXT
    assert (f11.index[f11["water_cut"] > 50][0], round(f11["water_cut"]["2016-08-01"])) == (
        pd.Timestamp("2015-08-01"),
        86,
    )
    assert "passed 50% in August 2015 and was 86% a year later" in TEXT
    oil = pd.DataFrame({well: series["oil"] for well, series in monthly_series.items()}).loc["2013-08":"2016-09"]
    assert (oil.idxmax(axis=1) == "F-11").sum() == len(oil) - 2

    first_year = f11["oil"]["2013-08":"2014-07"]
    assert first_year.median() == pytest.approx(1100, abs=10)
    choke = days[(days["well"] == "F-11") & (days["hours"] > 0)].set_index("date")["choke"]
    assert f"only about {choke[:'2014-12'].median():.0f}% open" in TEXT

    curve = field.well_rate_vs_cumulative(days)
    rate = curve[curve["well"] == "F-11"].set_index("month")["oil_rate"].to_timestamp()
    assert f"whole life the correlation is {rate.corr(1 - f11['water_cut'] / 100):.2f}" in TEXT

    f15 = monthly_series["F-15 D"]
    assert f15.index[f15["water"] > 0][0] == pd.Timestamp("2014-10-01")
    july, august = f15["water_cut"]["2015-07-01"], f15["water_cut"]["2015-08-01"]
    assert f"from {july:.0f}% in July 2015 to {august:.0f}% in August" in TEXT
    stops = wells.stops(days, "F-15 D", "producer").set_index("start")["days"]
    assert f"after a {stops[pd.Timestamp('2015-07-19')]}-day shut-in" in TEXT

    f1c = monthly_series["F-1 C"]["oil"]
    assert f1c["2014-08-01"] < f1c["2014-04-01"] / 4
    assert f"with {len(wells.stops(days, 'F-1 C', 'producer'))} shut-ins of five days or more" in TEXT

    f5 = monthly_series["F-5"]["water_cut"]
    assert f"from {f5.iloc[0]:.0f}% in its first month" in TEXT
    assert f5.iloc[2:].between(19, 21).all()


def test_quoted_comparisons(days, monthly_series, shut_in):
    cut = field.field_series(days, monthly=True)["water_cut"]
    july, january = cut["2013-07-01"], cut["2014-01-01"]
    assert f"from {july:.0f}% in July 2013 to {january:.0f}% in January 2014" in TEXT
    assert min(monthly_series[w]["water_cut"]["2014-01-01"] for w in ("F-12", "F-14")) > 85

    total = days["oil"].sum() / 1e6
    main = days.loc[days["well"].isin(["F-12", "F-14"]), "oil"].sum() / 1e6
    assert f"{main:.2f} of the field's {total:.2f} million Sm³, or {main / total:.0%}" in TEXT
    uptime = wells.uptime(days, "producer", START, END).set_index("well")["uptime"]
    others = uptime.drop("F-1 C")
    assert f"on stream for {others.min():.0f}% to {others.max():.0f}% of their hours" in TEXT
    assert f"F-1 C was on stream for {uptime['F-1 C']:.0f}%" in TEXT
    rates = wells.rate_while_flowing(days, START, END).pivot(index="year", columns="well", values="rate")
    assert (rates.loc[2013:].idxmax(axis=1) == "F-11").all()
    at_end = rates.ffill().iloc[-1] / rates.max()
    assert at_end[["F-12", "F-14"]].max() < 0.05
    assert at_end["F-11"] == pytest.approx(0.49, abs=0.01)

    pairs = pressure.same_day(shut_in)
    pair = pairs[(pairs["well_a"] == "F-12") & (pairs["well_b"] == "F-14")]
    assert f"a median of {pair['difference'].median():.1f} bar above F-14 over their {len(pair)} shared days" in TEXT
    assert (pair[["dhp_a", "dhp_b"]].iloc[-1] - pair[["dhp_a", "dhp_b"]].iloc[0]).min() > 30
    for well in wells.wells_by_role(days)[wells.INJECTOR]:
        summary = wells.summary(days, well, wells.INJECTOR, START, END)
        assert round(summary["uptime"]) == 87
        assert summary["rate"] == pytest.approx(6000, abs=200)
