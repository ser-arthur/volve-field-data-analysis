"""Every piece of text the dashboard shows.

The copy follows the standard in docs/copy-register.md: say what is plotted before
what it means, give the numbers, mark interpretation as interpretation, and keep
fixed text true whatever the selection. Fixed text that quotes a number names the
period it describes; each number is checked by a test listed in the register.
Sentences that depend on the selection are built by the functions below.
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

SHOWS = "**What it shows.**"


def _day(date: pd.Timestamp) -> str:
    return f"{date.day} {date:%B %Y}"


# ---------------------------------------------------------------- page 1

FIELD_TITLE = "Field Overview"
FIELD_INTRO = (
    "Daily production and injection for the Volve oil field in the Norwegian North Sea, as reported by the "
    "operator from February 2008 to September 2016. Five wells produced, one injected water, and F-5 did both: "
    "it injected until April 2016 and then produced. Rates are in standard cubic metres per day (Sm³/d)."
)
SUMMARY_HEADING = "### Field Summary"
FIELD_CARD_HELP = {
    "oil_rate": "Oil produced in the month, divided by its days.",
    "water_cut": "Water as a share of the oil and water produced in the month.",
    "vrr": (
        "Voidage replacement ratio. Water injected divided by oil and water produced in the month, "
        "all measured at the surface."
    ),
    "cum_vrr": "The same ratio from the start of the record to the end of the month.",
    "cum_oil": "Oil produced from the start of the record to the end of the month.",
}


def summary_caption(period: str, whole_month: bool, producers: str, injectors: str, end: pd.Timestamp) -> str:
    which = "the last complete month in the selected range" if whole_month else "the selected range"
    return (
        f"{period}, {which}. Producers: {producers}. Injectors: {injectors}. "
        f"Cumulative figures run from the start of the record to {_day(end)}."
    )


def _rate_basis(monthly: bool) -> str:
    return "monthly average: each month's volume divided by its days" if monthly else "one value per day"


def field_production_plotted(monthly: bool) -> str:
    return (
        f"Oil, water and gas produced by the field, Sm³/d, {_rate_basis(monthly)}. White triangles mark the month "
        "each producer's water cut reached 5% and stayed there for three months. Grey bands mark field stops of "
        "five days or more."
    )


FIELD_PRODUCTION_SHOWS = (
    "Oil peaked at 8,924 Sm³/d in December 2008, from F-12 and F-14 alone. Water cut reached 5% on F-14 in "
    "June 2009 and on F-12 in October 2009, and the field's water cut passed 50% in June 2010 and stayed above it. "
    "Field oil rose again in 2014 and 2015, to 743 and 862 thousand Sm³ a year from 558 thousand in 2013. F-11, "
    "F-15 D and F-1 C came on, and F-12 recovered after its December 2014 shut-in, while F-14 declined."
)


def voidage_plotted(monthly: bool) -> str:
    basis = "monthly average" if monthly else "one value per day"
    text = (
        f"Water injected against oil and water withdrawn, Sm³/d, {basis}, "
        "both at surface conditions. Green: more injected than withdrawn. Red hatching: more withdrawn than injected. "
        "Lower panel: the voidage replacement ratio (VRR), injected divided by withdrawn, for each "
        f"{'month' if monthly else 'day'} and cumulative from the start of the record."
    )
    if not monthly:
        text += " The VRR axis stops at 4. Days above it are marked at the top, with their value in the hover."
    return text


VOIDAGE_SHOWS = (
    "Over the field's life, 30.3 million Sm³ of water was injected against 25.4 million Sm³ of oil and water "
    "produced: a cumulative VRR of 1.20. More was withdrawn than injected in eight months: February to April 2008, "
    "before and as injection started on 23 April 2008, then September 2008, March and April 2009, October 2012 and "
    "January 2015. F-14's shut-in pressure rose from 256–271 bar in 2008 and 2009 to 291–303 bar from August 2010 "
    "onwards (Well Diagnostics, Reservoir Pressure), consistent with injection holding the pressure up around F-14."
)
VOIDAGE_LIMIT = (
    "The ratio uses surface volumes. Underground, each cubic metre of oil took up more space, by its formation "
    "volume factor (Bo). With Bo above 1.496, the life-of-field VRR in reservoir volumes falls below 1. The file "
    "doesn't give Bo; Volve's PVT data would settle it."
)


def phase_plotted(monthly: bool) -> str:
    text = (
        "Field water cut (water as a share of oil plus water, %) and gas-oil ratio (GOR, Sm³ of gas per Sm³ of oil), "
        f"{'monthly' if monthly else 'daily'}. Orange shading: months when every producer reported the same GOR, "
        "to within 0.01%, on most days."
    )
    if not monthly:
        text += " Daily values are blank on days with under 100 Sm³ of liquid or with a negative booked volume."
    return text


PHASE_SHOWS = (
    "Water cut passed 50% in June 2010 and was 80.2% in August 2016, the last full month. Field GOR stayed between "
    "137 and 169 Sm³/Sm³ throughout. That is consistent with the reservoir producing above its bubble point, the "
    "pressure below which gas comes out of the oil. The file doesn't give the bubble point, so it can't confirm it."
)
PHASE_ALLOCATION = (
    "In the orange periods the producers report the same GOR on the same day. On 15 June 2015, five wells with "
    "water cuts from 7% to 94% reported GORs within 0.01% of each other. That points to each well's gas being "
    "booked as its oil times one field-wide ratio, so a single well's GOR in those periods says nothing about "
    "that well."
)
PHASE_MAY_2008 = (
    "The water cut of 11.5% in May 2008 comes from two days on F-12, 24 and 25 May, with 8,020 Sm³ of water each, "
    "at a choke and wellhead pressure that didn't change. The well's instruments rule this volume out. The chart "
    "shows the file as reported."
)

EFFICIENCY_PLOTTED = (
    "Left: the field's cumulative oil against cumulative water injected, million Sm³. Right: oil produced per Sm³ "
    "of water injected, by calendar year."
)
EFFICIENCY_SHOWS = (
    "Each Sm³ of water injected came with 0.73 Sm³ of oil in 2008, 0.37 in 2010, and between 0.15 and 0.27 from "
    "2012 to 2016. The fall tracks the rise in water cut (section 3). The 2008 figure includes 0.19 million Sm³ of "
    "oil produced before injection started; without it, the ratio is 0.65."
)

RATE_CUMULATIVE_PLOTTED = (
    "Each producer's oil rate while flowing (the month's oil divided by its hours on stream, per 24 hours) against "
    "the well's own cumulative oil, on a log scale. Months with under 120 hours on stream are left out."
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
    "One well at a time, the producers side by side, and the shut-in pressure record. Each well is shown over its "
    "life in the chosen role inside the selected range. F-5 injected until April 2016 and then produced, so it "
    "appears in both lists."
)
WELL_CARD_HELP = {
    "Oil produced": "Oil produced in the well's life inside the range.",
    "Water injected": "Water injected in the well's life inside the range.",
    "Uptime": "Hours on stream as a share of all the hours in the well's life inside the range.",
    "Oil rate while flowing": "Oil divided by hours on stream, per 24 hours, from days with hours on stream.",
    "Injection rate while injecting": (
        "Water injected divided by hours on stream, per 24 hours, from days with hours on stream."
    ),
}


def _as_role(role: str) -> str:
    return "a producer" if role == "producer" else "an injector"


def well_caption(well: str, role: str, start: pd.Timestamp, end: pd.Timestamp) -> str:
    return (
        f"{start:%d %b %Y} to {end:%d %b %Y}: the part of {well}'s life as {_as_role(role)} inside the selected range."
    )


def well_outside_range(well: str, role: str, start: pd.Timestamp, end: pd.Timestamp) -> str:
    return (
        f"{well} has no days as {_as_role(role)} in the selected range. Its life in that role runs from "
        f"{start:%d %b %Y} to {end:%d %b %Y}."
    )


def _well_rate_basis(monthly: bool) -> str:
    if monthly:
        return "monthly average: the month's volume divided by the days of the month in the well's life"
    return "one value per day"


def well_production_plotted(well: str, monthly: bool, has_arrival: bool, has_events: bool) -> str:
    text = (
        f"{well}'s oil, water and gas, Sm³/d, {_well_rate_basis(monthly)}. "
        "Grey bands: the well shut in for five days or more."
    )
    if has_arrival:
        text += " The white triangle marks the month its water cut reached 5% and stayed there for three months."
    if has_events:
        text += " Red diamonds: events on this well; hover for detail."
    return text


def well_phase_plotted(well: str) -> str:
    return (
        f"{well}'s water cut (%) and gas-oil ratio (Sm³/Sm³). Orange shading: months when every producer reported "
        "the same GOR to within 0.01% on most days; a well's GOR in those months says nothing about the well."
    )


def well_cut_cumulative_plotted(has_events: bool) -> str:
    text = (
        "Water cut against the well's own cumulative oil. Time and shut-ins drop out, so the curve shows how much "
        "oil the well gave up as its water cut rose."
    )
    if has_events:
        text += " Events are marked where they fall on the curve."
    return text


WELL_PRESSURE_PLOTTED = (
    "Daily downhole gauge pressure, bar. The line: days the well flowed all day. White markers: days it was shut in "
    "all day, filled once the pressure moved less than 1 bar from the day before. Readings from a failed, frozen or "
    "partly working gauge are left out. Lower panel: hours on stream each day."
)
WELL_PRESSURE_GENERAL = (
    "A flowing well's gauge reads below reservoir pressure by the drawdown that drives the flow. Shut in, the "
    "pressure builds back towards the reservoir's."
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
    return f"{well} has no downhole gauge readings in this range."


def comparison_rate_plotted(monthly: bool) -> str:
    basis = "monthly averages over the days of each well's life" if monthly else "one value per day"
    return f"Each producer's oil rate, Sm³/d, {basis}."


def comparison_cut_plotted(monthly: bool) -> str:
    basis = "monthly" if monthly else "one value per day"
    return f"Each producer's water cut, %, {basis}. The field's water cut is dashed."


COMPARISON_SHOWS = (
    "Until July 2013 only F-12 and F-14 produced. F-11 started in July 2013, F-15 D in January 2014, F-1 C in "
    "April 2014 and F-5 in April 2016."
)
RANKINGS_PLOTTED = (
    "Left: oil produced inside the range, million Sm³. Right: hours on stream as a share of all the hours in each "
    "well's life inside the range."
)
RATE_BY_YEAR_PLOTTED = "Each producer's oil per 24 hours on stream, by calendar year, on a log scale."
RATE_BY_YEAR_SHOWS = (
    "Comparing wells within the same year avoids ranking them by age. F-12 flowed at 4,582 Sm³/d in 2009 and 202 "
    "in 2014, then 568 in 2015 after its December 2014 shut-in."
)
ACTIVITY_PLOTTED = (
    "What each well was doing each day: bright for on stream all day, faded for part of the day, dark for shut in. "
    "Producers first, then injectors, each in the order they started."
)

RESERVOIR_INTRO = (
    "A well shut in for a whole day lets its downhole gauge build back towards the pressure in the reservoir around "
    "it, so these shut-in readings are the file's only measure of reservoir pressure. Readings more than 5 °C colder "
    "than the well's usual shut-in temperature are left out. The clearest cases are F-15 D and F-14 in July 2016, "
    "when cold fluid was pumped in to kill the wells before plugging."
)
SHUT_IN_PLOTTED = (
    "Every usable shut-in reading, bar. Filled: stabilised, the pressure moved less than 1 bar from the day before. "
    "Open: still changing."
)
SHUT_IN_SHOWS = (
    "F-14 read 256–271 bar in 2008 and 2009, and 291–303 bar from August 2010 to 2016: consistent with water "
    "injection holding the pressure up around it. F-11 read 316 and 318 bar on 1 and 2 August 2013, a week after "
    "it first produced."
)
NO_SHUT_IN = "No shut-in readings in the selected range."
BUILD_UP_PLOTTED = (
    "Pressure by day after shutting in, for the periods chosen below. Day 0 is the last day flowing. The table gives "
    "each producer's median rise from day 1 to day 2 and from day 2 to day 3, over shut-in periods inside the range "
    "with three or more readings."
)
BUILD_UP_CHOICE = "Shut-in periods with five or more readings:"
BUILD_UP_SHOWS = (
    "Over the whole record, F-12 and F-14 level off within a day, with a median rise of 0.34 and 0.37 bar on the "
    "second day. F-11 rises 6.3 bar on the second day and 2.3 on the third. F-1 C and F-15 D keep rising for weeks: "
    "F-15 D went from 243 to 306 bar over 36 days from November 2014. Fast build-up usually means fluid reaches the "
    "well easily through the rock around it."
)
SAME_DAY_PLOTTED = (
    "Days when two or more producers were shut in with usable readings, joined by a line for each day. The table "
    "compares each pair."
)
SAME_DAY_SHOWS = (
    "F-11 read 17.8 and 19.4 bar above F-14 on 1 and 2 August 2013, a week after F-11 first produced, and within 7 "
    "bar of it on the four shared days in 2014 and 2015. Comparisons with F-1 C or F-15 D mostly reflect how far "
    "their slow build-ups had got."
)
NO_SAME_DAY = "No two producers were shut in on the same day in the selected range."


def injection_plotted(monthly: bool) -> str:
    basis = "monthly average over the days of the well's life" if monthly else "one value per day"
    lower = "the share of each month's hours on stream" if monthly else "hours on stream each day"
    return f"Water injected, Sm³/d, {basis}. Lower panel: {lower}. Grey bands: the well shut in for five days or more."


def all_fixed_text() -> list[str]:
    """Every fixed string, for the copy-standard test."""
    return [value for name, value in globals().items() if name.isupper() and isinstance(value, str)] + [
        *FIELD_CARD_HELP.values(),
        *WELL_CARD_HELP.values(),
    ]
