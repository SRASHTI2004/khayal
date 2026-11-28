"""Plain-code inventory, stock days calculation, and refill helpers."""

from __future__ import annotations

import json
from typing import Iterable

from .models import Medicine

LOW_STOCK_DAYS_THRESHOLD = 5.0


def parse_times(times_raw: str | Iterable[str]) -> list[str]:
    """Parse stored JSON times string or list into normalized HH:MM list."""
    if isinstance(times_raw, str):
        try:
            loaded = json.loads(times_raw)
            if isinstance(loaded, list):
                return [str(t) for t in loaded if str(t).strip()]
        except json.JSONDecodeError:
            return [t.strip() for t in times_raw.split(",") if t.strip()]
    return [str(t) for t in times_raw if str(t).strip()]


def calculate_days_left(stock_count: int, dose: int, times: list[str]) -> float:
    """Compute remaining stock days using deterministic arithmetic."""
    daily_doses = max(1, dose) * max(1, len(times))
    return round(max(0, stock_count) / daily_doses, 1)


def is_low_stock(days_left: float, threshold: float = LOW_STOCK_DAYS_THRESHOLD) -> bool:
    """Return True when medicine stock falls strictly below 5 days."""
    return days_left < threshold


def medicine_stock_status(medicine: Medicine) -> tuple[float, bool]:
    """Return (days_left, low_stock) for a Medicine ORM instance."""
    times = parse_times(medicine.times_json)
    days_left = calculate_days_left(medicine.stock_count, medicine.dose, times)
    daily_tablets = max(1, medicine.dose) * max(1, len(times))
    return days_left, medicine.stock_count < LOW_STOCK_DAYS_THRESHOLD * daily_tablets


def decrement_stock_for_taken_dose(medicine: Medicine) -> tuple[float, bool]:
    """Decrement medicine stock by one dose when taken; returns (days_left, low_stock)."""
    medicine.stock_count = max(0, medicine.stock_count - max(1, medicine.dose))
    return medicine_stock_status(medicine)


def set_medicine_stock(medicine: Medicine, new_stock_count: int) -> tuple[float, bool]:
    """Set medicine stock explicitly (e.g. 'strip has 10 tablets left')."""
    medicine.stock_count = max(0, new_stock_count)
    return medicine_stock_status(medicine)
