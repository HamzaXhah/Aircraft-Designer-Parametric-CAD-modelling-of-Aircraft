"""Airfoil family lists shown in the Geometry card (kept for compatibility).

The authoritative definitions live in airfoil_generator.py. The NACA 6-series,
the "07-series" and the TsAGI "B" series are not offered: they have no closed-form
definition that could be reproduced and verified here (JavaFoil builds the 6-series
from Ladson's stream-function tables).
"""
from .generator import FAMILY_LABELS, FAMILY_ORDER, FAMILY_EXAMPLES

ALL_FAMILIES = [FAMILY_LABELS[f] for f in FAMILY_ORDER]
EXAMPLE_CODES = [FAMILY_EXAMPLES[f] for f in FAMILY_ORDER]

COMMON_NACA_4DIGIT = [
    "0012", "0015", "0018", "0021", "0024",
    "2412", "2415", "2418", "2421", "2424",
    "4412", "4415", "4418", "4421", "4424",
    "6412", "6415", "6418", "6421", "6424",
]

COMMON_NACA_5DIGIT = [
    "23012", "23015", "23018", "23021", "23024",
    "23112", "23115", "23118", "23121", "23124",
    "24012", "24015", "24018", "24021", "24024",
]
