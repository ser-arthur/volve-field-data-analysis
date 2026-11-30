"""Colours used across the dashboard.

Each well keeps one colour on every chart. The well colours start from the
palette the first version of the dashboard used, moved only as far as needed to
pass the checks: separation under protanopia, deuteranopia and tritanopia,
separation under normal vision, and contrast against the dark theme's
background. SHUT_IN (white) was checked against every well colour, since
shut-in readings sit on each well's flowing-pressure line.
"""

BACKGROUND = "#0E1117"
BODY_FONT = "Outfit, sans-serif"
NUMBER_FONT = "Martian Mono, monospace"

OIL = "#27AE60"
WATER = "#2980B9"
GAS = "#C0392B"
INJECTION = "#8E44AD"
WITHDRAWAL = "#E5E7EB"
VRR = "#E69F00"
CUM_VRR = "#88CCEE"
SURPLUS_FILL = "rgba(39, 174, 96, 0.25)"
DEFICIT_FILL = "rgba(231, 76, 60, 0.45)"
STOP_FILL = "rgba(148, 163, 184, 0.14)"
REGIME_FILL = "rgba(230, 159, 0, 0.10)"
REFERENCE = "#9CA3AF"
MARKER = "#F3F4F6"
EVENT = "#F87171"
FAILED_FILL = "rgba(248, 113, 113, 0.12)"
SHUT_IN = "#FFFFFF"

WELLS = {
    "F-12": "#ECA3A1",
    "F-14": "#E13A30",
    "F-11": "#3061BE",
    "F-15 D": "#88F0AE",
    "F-1 C": "#8BC1FA",
    "F-5": "#FDD065",
    "F-4": "#589B87",
}
PRODUCERS = ["F-12", "F-14", "F-11", "F-15 D", "F-1 C", "F-5"]
