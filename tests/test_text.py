import re
from pathlib import Path

from dashboard import export, text

SITE = Path(__file__).resolve().parents[1] / "site" / "src"


def test_the_site_uses_every_piece_of_text_and_no_other(days):
    source = "".join((SITE / name).read_text(encoding="utf-8") for name in ("main.ts", "pages.ts"))
    used = set(re.findall(r"\btext\.(\w+)", source)) | set(re.findall(r'\bintro: "(\w+)"', source))
    assert used - {"monthly", "daily"} == set(export.page_text(days))


def test_daily_view_notes_appear_only_in_the_daily_view():
    assert "stops at 4" in text.voidage_plotted(monthly=False)
    assert "stops at 4" not in text.voidage_plotted(monthly=True)
    assert "blank on days" in text.phase_plotted(monthly=False)
    assert "blank on days" not in text.phase_plotted(monthly=True)
