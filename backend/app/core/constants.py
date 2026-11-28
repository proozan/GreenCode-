from datetime import datetime
from typing import Literal

StatusLabel = Literal["empty", "low", "medium", "risky", "critical"]

FILL_LEVEL_TO_LABEL: dict[int, StatusLabel] = {
    1: "empty",
    2: "low",
    3: "medium",
    4: "risky",
    5: "critical",
}

LABEL_TO_FILL_LEVEL: dict[str, int] = {v: k for k, v in FILL_LEVEL_TO_LABEL.items()}

# plan.md Bölüm 5: 0=Pazar, 1=Pazartesi ... 6=Cumartesi
DAY_NAMES_TR: dict[int, str] = {
    0: "Pazar",
    1: "Pazartesi",
    2: "Salı",
    3: "Çarşamba",
    4: "Perşembe",
    5: "Cuma",
    6: "Cumartesi",
}


def compute_day_of_week(dt: datetime) -> int:
    """Convert Python datetime (Mon=0..Sun=6) to locked contract (0=Pazar..6=Cumartesi)."""
    return (dt.weekday() + 1) % 7


def validate_level_and_label(fill_level: int, status_label: str) -> bool:
    """Verify fill_level (1..5) matches locked status_label."""
    return FILL_LEVEL_TO_LABEL.get(fill_level) == status_label
