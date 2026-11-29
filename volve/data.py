"""Read the Volve production workbook and give its columns short, consistent names.

The daily sheet has one row per well per day. Every row is kept, including rows
with zero or blank hours on stream; deciding what those rows mean is the job of
`volve.states`.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[1] / "oilwell_production_data.xlsx"
DAILY_SHEET = "Daily Production Data"
MONTHLY_SHEET = "Monthly Production Data"

COLUMNS = {
    "DATEPRD": "date",
    "NPD_WELL_BORE_NAME": "well",
    "ON_STREAM_HRS": "hours",
    "AVG_DOWNHOLE_PRESSURE": "dhp",
    "AVG_DOWNHOLE_TEMPERATURE": "dht",
    "AVG_DP_TUBING": "dp_tubing",
    "AVG_ANNULUS_PRESS": "annulus",
    "AVG_CHOKE_SIZE_P": "choke",
    "AVG_WHP_P": "whp",
    "AVG_WHT_P": "wht",
    "DP_CHOKE_SIZE": "dp_choke",
    "BORE_OIL_VOL": "oil",
    "BORE_GAS_VOL": "gas",
    "BORE_WAT_VOL": "water",
    "BORE_WI_VOL": "wi",
    "FLOW_KIND": "flow_kind",
    "WELL_TYPE": "well_type",
}

MONTHLY_COLUMNS = {
    "Wellbore name": "well",
    "Year": "year",
    "Month": "month",
    "On Stream": "hours",
    "Oil": "oil",
    "Gas": "gas",
    "Water": "water",
    "GI": "gi",
    "WI": "wi",
}

VOLUMES = ["oil", "gas", "water", "wi"]
PRODUCED = ["oil", "gas", "water"]


def short_name(npd_name: str) -> str:
    """Drop the licence prefix: '15/9-F-1 C' becomes 'F-1 C'."""
    return npd_name.removeprefix("15/9-").strip()


def load_daily(path: Path | str = DATA_PATH) -> pd.DataFrame:
    sheet = pd.read_excel(path, sheet_name=DAILY_SHEET)
    df = sheet[list(COLUMNS)].rename(columns=COLUMNS)
    df["date"] = pd.to_datetime(df["date"])
    df["well"] = df["well"].map(short_name)
    return df.sort_values(["well", "date"]).reset_index(drop=True)


def load_monthly(path: Path | str = DATA_PATH) -> pd.DataFrame:
    """The monthly sheet's first row holds units, and rows without a well name are subtotals."""
    sheet = pd.read_excel(path, sheet_name=MONTHLY_SHEET)
    df = sheet.iloc[1:][list(MONTHLY_COLUMNS)].rename(columns=MONTHLY_COLUMNS)
    df = df[df["well"].notna() & df["year"].notna()].copy()
    df["well"] = df["well"].map(short_name)
    df[["year", "month"]] = df[["year", "month"]].astype(int)
    for column in ["hours", "oil", "gas", "water", "gi", "wi"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    return df.reset_index(drop=True)
