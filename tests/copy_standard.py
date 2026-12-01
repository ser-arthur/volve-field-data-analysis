"""The copy standard as a check, shared by the tests for the page, the README and the notebook."""

import re

EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\ufe0f]")
US_SPELLINGS = re.compile(r"\b(colou?r|center|analyz\w*|behavior\w*|stabiliz\w*|meters?|liters?)\b", re.IGNORECASE)


def check(sentence: str) -> None:
    """No em dash, no emoji, no contrastive framing, British spelling."""
    assert "\u2014" not in sentence
    assert not EMOJI.search(sentence)
    assert "rather than" not in sentence.lower()
    assert not re.search(r"\bnot\b[^.;:]*\bbut\b", sentence)
    spelled = US_SPELLINGS.findall(sentence)
    assert all(word.lower() == "colour" for word in spelled), spelled
