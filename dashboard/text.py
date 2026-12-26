"""Every piece of text the dashboard shows.

Fixed text that quotes a number names the period it describes. Sentences that
depend on the selection are built by the functions below. docs/evidence-register.md
lists each figure the text quotes with the test that checks it.
"""

from __future__ import annotations

import math

import pandas as pd

# ---------------------------------------------------------------- sidebar

APP_TITLE = "Volve Field Analytics"
PAGE_ICON = ":material/oil_barrel:"
PAGE_LABEL = "Page"
FIELD_PAGE = "1. Field Overview"
WELL_PAGE = "2. Well Diagnostics"
RANGE_LABEL = "Date range"
RESOLUTION_LABEL = "Resolution"
MONTHLY = "Monthly averages"
DAILY = "Daily values"
CREDIT = (
    "Data: Volve production data, Equinor and the Volve licence partners, used under the "
    "[Equinor Open Data Licence](https://www.equinor.com/content/dam/statoil/documents/what-we-do/"
    "Equinor-HRS-Terms-and-conditions-for-licence-to-data-Volve.pdf).  \n"
    "Code: [github.com/ser-arthur/volve-field-data-analysis](https://github.com/ser-arthur/volve-field-data-analysis)"
)

CHOSEN_DATES = "Chosen dates"
WHOLE_RECORD = "The text below covers the whole record, February 2008 to September 2016."


def _day(date: pd.Timestamp) -> str:
    return f"{date.day} {date:%B %Y}"


# ---------------------------------------------------------------- page 1

FIELD_TITLE = "Field Overview"
FIELD_INTRO = (
    "Volve is an oil field in the Norwegian North Sea. This is its daily record of production and water injection "
    "from February 2008 to September 2016, as reported by its operator, Equinor. Five wells produced oil, one "
    "injected water to help hold the reservoir's pressure up, and F-5 did both: it injected until April 2016 and "
    "then produced. "
    "Volumes are in standard cubic metres (Sm³), measured at surface conditions."
)
SUMMARY_HEADING = "### Field Summary"
FIELD_LIFE = "Field life"
LAST_FULL_MONTH = "Last full month"
PRODUCTION_ENDED = "Production ended on 17 September 2016, so August is the last full month."
FIELD_CARD_HELP = {
    "oil": "All the oil produced over the period.",
    "injected": "All the water injected over the period.",
    "vrr": (
        "Water injected divided by oil and water produced over the period, all measured at the surface. At 1, the "
        "volume put in equals the volume taken out."
    ),
    "oil_rate": "Oil produced over the period, divided by its days.",
    "water_cut": "Water as a share of the oil and water produced over the period.",
}


def summary_caption(producers: str, injectors: str, to_the_end: bool) -> str:
    why = f"{PRODUCTION_ENDED} " if to_the_end else ""
    return f"{why}Wells producing: {producers}. Wells injecting: {injectors}."


def _basis(monthly: bool) -> str:
    return "averaged over each month" if monthly else "one value for each day"


def field_production_plotted(monthly: bool) -> str:
    return (
        f"Oil, water and gas produced by the field, {_basis(monthly)}. Triangles mark the month when each well's "
        "water cut (water as a share of its oil and water) reached 5% and stayed there for three months."
    )


FIELD_PRODUCTION_SHOWS = (
    "Oil peaked at 8,924 Sm³/d in December 2008, from F-12 and F-14 alone. Water cut reached 5% on F-14 in "
    "June 2009 and on F-12 in October 2009, and the field's water cut passed 50% in June 2010 and stayed above it. "
    "Field oil rose again in 2014 and 2015, to 743 and 862 thousand Sm³ a year from 558 thousand in 2013. F-11, "
    "F-15 D and F-1 C started producing, and F-12 recovered after it was shut in (closed) for December 2014, while "
    "F-14 declined."
)


def voidage_plotted(monthly: bool) -> str:
    text = (
        "Injected water replaces the oil and water taken out of the reservoir and helps hold its pressure up. The "
        "voidage replacement ratio (VRR) is the volume injected divided by the volume withdrawn, both at surface "
        f"conditions: above 1, more goes in than comes out. Rates are {_basis(monthly)}."
    )
    if not monthly:
        text += " The VRR axis stops at 4, and days above it are marked at the top."
    return text


VOIDAGE_SHOWS = (
    "Over the field's life, 30.3 million Sm³ of water was injected against 25.4 million Sm³ of oil and water "
    "produced: a cumulative VRR of 1.20. More was withdrawn than injected in eight months: February to April 2008, "
    "before and as injection started on 23 April 2008, then September 2008, March and April 2009, October 2012 and "
    "January 2015. F-14's shut-in pressure rose from 256–271 bar in 2008 and 2009 to 291–303 bar from August 2010 "
    "onwards (Reservoir Pressure, section 1), consistent with injection holding the pressure up around F-14."
)
VOIDAGE_LIMIT = (
    "The ratio uses surface volumes. Underground, each cubic metre of oil took up more space, by its formation "
    "volume factor (Bo). With Bo above 1.496, the life-of-field VRR in reservoir volumes falls below 1. The file "
    "doesn't give Bo. Volve's fluid property (PVT) data would settle it."
)


def phase_plotted(monthly: bool) -> str:
    text = (
        "Water cut is water as a share of the oil and water produced. The gas-oil ratio (GOR) is the Sm³ of gas "
        "produced with each Sm³ of oil. Orange shading marks months when every producer reported the same GOR, to "
        "within 0.01%, on most days."
    )
    if not monthly:
        text += (
            " Daily values are blank on days with under 100 Sm³ of oil and water or with a negative reported volume."
        )
    return text


PHASE_SHOWS = (
    "Water cut had reached 80.2% by August 2016, the last full month. Field GOR stayed between 137 and 169 Sm³/Sm³ "
    "throughout. That is consistent with the reservoir producing above its bubble point, the pressure below which "
    "gas comes out of the oil. The file doesn't give the bubble point, so it can't confirm it."
)
PHASE_ALLOCATION = (
    "On 15 June 2015, inside an orange period, five wells with water cuts from 7% to 94% reported GORs within 0.01% "
    "of each other. That points to each well's gas being calculated as its oil times one field-wide ratio, so a "
    "single well's GOR in those periods says nothing about that well."
)
PHASE_MAY_2008 = (
    "The water cut of 11.5% in May 2008 comes from two days on F-12, 24 and 25 May, with 8,020 Sm³ of water each. "
    "The well's choke (the valve that sets its flow) and its wellhead pressure didn't change, which rules this "
    "volume out. The chart shows the file as reported."
)

EFFICIENCY_PLOTTED = (
    "Oil produced compared with water injected: first as running totals over the field's life, then as a ratio for "
    "each calendar year."
)
EFFICIENCY_SHOWS = (
    "Each Sm³ of water injected came with 0.73 Sm³ of oil in 2008, 0.37 in 2010, and between 0.15 and 0.27 from "
    "2012 to 2016. The fall tracks the rise in water cut (section 3). The 2008 figure includes 0.19 million Sm³ of "
    "oil produced before injection started; without it, the ratio is 0.65."
)

RATE_CUMULATIVE_PLOTTED = (
    "Each producer's oil rate while flowing against the oil it has produced so far, on a log scale. The rate is the "
    "month's oil divided by the hours the well was on stream (open and flowing), per 24 hours. This shows how each "
    "well declined, leaving out the time it was shut in. Months with under 120 hours on stream are left out."
)
RATE_CUMULATIVE_SHOWS = (
    "The main producers' rates fell as their water cut rose. Over F-12's decline from January 2009 to November "
    "2014, its monthly rate follows its oil fraction (one minus the water cut) with a correlation of 0.99; over "
    "F-14's life, 0.95. With pressure held up by injection (section 2), this points to water cut setting the oil "
    "rate, so a forecast of oil has to start from a forecast of water cut."
)

# ---------------------------------------------------------------- page 2

WELL_TITLE = "Well Diagnostics"
WELL_INTRO = (
    "One well at a time, the producers side by side, and the shut-in pressure record. Each well is shown over the "
    "part of its life inside the chosen dates. F-5 injected water until April 2016 and then produced oil, so it "
    "appears in both lists."
)
SINGLE_WELL_INTRO = (
    "Production, water cut and downhole pressure, one well at a time. F-5 injected water until April 2016 and then "
    "produced oil, so it appears in both lists."
)
WELL_CARD_HELP = {
    "Oil produced": "Oil the well produced in the chosen dates.",
    "Water injected": "Water the well injected in the chosen dates.",
    "Uptime": "Hours on stream (open and flowing) as a share of all the hours in the well's life in the chosen dates.",
    "Oil rate while flowing": "Oil divided by hours on stream, per 24 hours, from days with hours on stream.",
    "Injection rate while injecting": (
        "Water injected divided by hours on stream, per 24 hours, from days with hours on stream."
    ),
}


def _as_role(role: str) -> str:
    return "a producer" if role == "producer" else "an injector"


def well_caption(well: str, role: str, start: pd.Timestamp, end: pd.Timestamp) -> str:
    return f"{start:%d %b %Y} to {end:%d %b %Y}: the part of {well}'s life as {_as_role(role)} inside the chosen dates."


def well_outside_range(well: str, role: str, start: pd.Timestamp, end: pd.Timestamp) -> str:
    return (
        f"{well} has no days as {_as_role(role)} in the chosen dates. Its life in that role runs from "
        f"{start:%d %b %Y} to {end:%d %b %Y}."
    )


def well_production_plotted(well: str, monthly: bool, has_arrival: bool, has_events: bool) -> str:
    basis = "averaged over the days of each month in the well's life" if monthly else "one value for each day"
    text = f"{well}'s oil, water and gas, {basis}."
    if has_arrival:
        text += " The white triangle marks the month its water cut reached 5% and stayed there for three months."
    if has_events:
        text += " Red diamonds mark events on this well, described under the chart."
    return text


def well_phase_plotted(well: str) -> str:
    return (
        f"{well}'s water cut (water as a share of its oil and water) and gas-oil ratio (GOR, the Sm³ of gas produced "
        "with each Sm³ of oil). Orange shading marks months when every producer reported the same GOR, to within "
        "0.01%, on most days. A well's GOR in those months says nothing about the well."
    )


def well_cut_cumulative_plotted(has_events: bool) -> str:
    text = (
        "Water cut against the oil the well has produced so far. This leaves out the time it was shut in and shows how "
        "much oil it produced as its water cut rose."
    )
    if has_events:
        text += " Events are marked where they fall on the curve."
    return text


WELL_PRESSURE_PLOTTED = (
    "Pressure at the gauge near the bottom of the well, by day. While the well flows (the line), it is lower than in "
    "the reservoir around it, and that difference drives the flow. Once the well is shut in, or closed (the white "
    "markers), it builds back towards the reservoir's. A marker is filled once the pressure has moved less than 1 bar "
    "from the day before. Only whole days flowing or shut in are drawn, and readings from a failed, frozen or partly "
    "working gauge are left out."
)
LEVELS_OFF_BELOW = 1.0


def build_up_sentence(well: str, periods: int, day_2: float, day_3: float) -> str | None:
    """How fast the well's pressure builds back, from its median day-to-day rise over its shut-in periods."""
    if periods == 0 or math.isnan(day_2):
        return None
    counted = f"{periods} shut-in period{'s' if periods != 1 else ''}"
    if day_2 < LEVELS_OFF_BELOW:
        return (
            f"From the first to the second full day shut in, {well}'s pressure rose by a median of {day_2:.2f} bar "
            f"over {counted}: it levels off within a day."
        )
    third = "" if math.isnan(day_3) else f", and by {day_3:.1f} bar on the third"
    return (
        f"{well}'s pressure was still rising on the second day shut in, by a median of {day_2:.1f} bar{third}, "
        f"over {counted}."
    )


def gauge_failed(date: pd.Timestamp) -> str:
    return f"The gauge failed on {_day(date)} and gave no reading after that."


def no_gauge(well: str) -> str:
    return f"{well} has no downhole gauge readings in the chosen dates."


def comparison_rate_plotted(monthly: bool) -> str:
    basis = "averaged over the days of each month in the well's life" if monthly else "one value for each day"
    return f"Each producer's oil rate, {basis}."


def comparison_cut_plotted(monthly: bool) -> str:
    basis = "for each month" if monthly else "for each day"
    return f"Water as a share of each producer's oil and water, {basis}. The dashed line is the whole field."


COMPARISON_INTRO = "The six wells that produced oil, side by side over the chosen dates."
COMPARISON_SHOWS = (
    "Until July 2013 only F-12 and F-14 produced. F-11 started in July 2013, F-15 D in January 2014, F-1 C in "
    "April 2014 and F-5 in April 2016."
)
RANKINGS_PLOTTED = (
    "Oil produced in the chosen dates, and uptime: hours on stream (open and flowing) as a share of all the hours in "
    "each well's life in those dates."
)
RATE_BY_YEAR_PLOTTED = (
    "Each producer's oil per 24 hours on stream, by calendar year, on a log scale. Setting the wells side by side "
    "within the same year avoids ranking them by age."
)
NO_FLOW = "No producer flowed in the chosen dates."
RATE_BY_YEAR_SHOWS = (
    "F-12 flowed at 4,582 Sm³/d in 2009 and 202 in 2014, then at 568 in 2015 after its December 2014 shut-in."
)
ACTIVITY_PLOTTED = (
    "The days each well was on stream or shut in. Producers come first, then injectors, each in the order they started."
)

RESERVOIR_INTRO = (
    "When a well is shut in (closed), the pressure at the bottom of it builds back towards the pressure in the "
    "reservoir around it. Readings from whole days shut in are this record's only measure of reservoir pressure."
)
SHUT_IN_PLOTTED = (
    "Each point is one day a well was shut in all day. It counts as stabilised when the pressure moved less than 1 "
    "bar from the day before. Readings more than 5 °C colder than the well's usual shut-in temperature are left out: "
    "the clearest are from F-15 D and F-14 in July 2016, when cold fluid was pumped in to stop the wells before they "
    "were plugged for good."
)
SHUT_IN_SHOWS = (
    "F-14 read 256–271 bar in 2008 and 2009, and 291–303 bar from August 2010 to 2016: consistent with water "
    "injection holding the pressure up around it. F-11 read 316 and 318 bar on 1 and 2 August 2013, a week after "
    "it first produced."
)
NO_SHUT_IN = "There are no shut-in readings in the chosen dates."
BUILD_UP_PLOTTED = (
    "How the pressure rose day by day after a well was shut in. The chart opens with the two longest shut-ins in the "
    "chosen dates, and others can be added from the list. The table gives each producer's median rise from day 1 to "
    "day 2 and from day 2 to day 3, over its shut-in periods in those dates with three or more readings."
)
BUILD_UP_CHOICE = "Shut-in periods with five or more readings:"
BUILD_UP_SHOWS = (
    "F-12 and F-14 level off within a day: over all their shut-in periods, the median rise on the second day is 0.34 "
    "and 0.37 bar. F-11 rises 6.3 bar on the second day and 2.3 on the third. F-1 C and F-15 D keep rising for "
    "weeks: F-15 D went from 243 to 306 bar over 36 days from November 2014. Fast build-up usually means fluid "
    "reaches the well easily through the rock around it."
)
NO_BUILD_UP = "No producer was shut in for long enough in the chosen dates to show a build-up."
SAME_DAY_PLOTTED = (
    "When two or more producers were shut in on the same day, their readings compare the pressure at different places "
    "in the reservoir at one time. A line joins each day's readings, and the table takes the wells in pairs."
)
SAME_DAY_SHOWS = (
    "F-11 read 17.8 and 19.4 bar above F-14 on 1 and 2 August 2013, and within 7 bar of it on the four shared days in "
    "2014 and 2015. Comparisons with F-1 C or F-15 D mostly reflect how far their slow build-ups had got."
)
NO_SAME_DAY = "No two producers were shut in on the same day in the chosen dates."


def injection_plotted(monthly: bool) -> str:
    basis = "averaged over the days of each month in the well's life" if monthly else "one value for each day"
    return f"Water injected, {basis}, with the time the well was on stream."


def all_fixed_text() -> list[str]:
    """Every fixed string, for the tests."""
    return [value for name, value in globals().items() if name.isupper() and isinstance(value, str)] + [
        *FIELD_CARD_HELP.values(),
        *WELL_CARD_HELP.values(),
    ]
