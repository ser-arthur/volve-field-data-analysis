import json
from pathlib import Path

import plotly.graph_objects as go
import pytest
from copy_standard import check as check_copy_standard

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = json.loads((ROOT / "volve-walkthrough.ipynb").read_text(encoding="utf-8"))
CODE = [c for c in NOTEBOOK["cells"] if c["cell_type"] == "code"]


def paragraphs():
    markdown = ["".join(c["source"]) for c in NOTEBOOK["cells"] if c["cell_type"] == "markdown"]
    return [p.strip() for cell in markdown for p in cell.split("\n\n") if p.strip()]


@pytest.mark.parametrize("paragraph", paragraphs(), ids=lambda p: p[:30])
def test_notebook_text_follows_the_copy_standard(paragraph):
    check_copy_standard(paragraph)


def test_notebook_code_fits_the_width_github_shows():
    lines = [line for c in CODE for line in "".join(c["source"]).splitlines()]
    assert max(len(line) for line in lines) <= 100


def test_notebook_was_saved_run_from_the_top_without_errors():
    assert [c["execution_count"] for c in CODE] == list(range(1, len(CODE) + 1))
    outputs = [o for c in CODE for o in c["outputs"]]
    assert not [o for o in outputs if o["output_type"] == "error"]
    assert len([o for o in outputs if "image/png" in o.get("data", {})]) == 4


def test_notebook_runs_on_the_package_and_its_saved_output_is_current(monkeypatch, capsys):
    shown = []
    monkeypatch.setattr(go.Figure, "show", lambda fig, *args, **kwargs: shown.append(fig))
    namespace = {}
    for cell in CODE:
        exec(compile("".join(cell["source"]), "volve-walkthrough.ipynb", "exec"), namespace)
    assert len(shown) == 4
    saved = "".join("".join(o["text"]) for c in CODE for o in c["outputs"] if o["output_type"] == "stream")
    assert capsys.readouterr().out == saved
    assert "7 wells, on stream from 12 February 2008 to 17 September 2016" in saved
    assert "Failed on 12 October 2010" in saved
    assert "Rows from then to the end of the record: 2,095, of which failed readings: 2,095" in saved
