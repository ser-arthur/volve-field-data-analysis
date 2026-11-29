"""Events on single wells that a chart of that well should show.

Each event was found in the audit and checked against the days around it and the
other channels on the same days. The tests in tests/test_events.py check the
evidence for each one against the data, so an event can't drift from what the
file says. The insight number points to the full account in the write-up notes.

This is a short, hand-checked list. Finding such events from the data is the
work of the trust layer in the surveillance project.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

SUSPECT_VOLUME = "suspect volume"
CHANGE = "change in the well"


@dataclass(frozen=True)
class Event:
    well: str
    start: pd.Timestamp
    end: pd.Timestamp
    kind: str
    tag: str
    label: str
    insight: int


EVENTS = (
    Event(
        well="F-12",
        start=pd.Timestamp("2008-05-24"),
        end=pd.Timestamp("2008-05-25"),
        kind=SUSPECT_VOLUME,
        tag="Water ruled out",
        label="8,020 Sm³/d of water at an unchanged choke and wellhead pressure",
        insight=8,
    ),
    Event(
        well="F-12",
        start=pd.Timestamp("2014-11-30"),
        end=pd.Timestamp("2014-12-31"),
        kind=CHANGE,
        tag="Shut in, water cut falls",
        label="Shut in from 30 November to 31 December 2014; water cut 96% before, 31% after",
        insight=13,
    ),
)


def for_well(well: str, start: pd.Timestamp, end: pd.Timestamp) -> list[Event]:
    """Events on the well that overlap the range."""
    return [e for e in EVENTS if e.well == well and e.end >= start and e.start <= end]
