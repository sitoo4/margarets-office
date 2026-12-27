from __future__ import annotations

from datetime import date

from datetime import datetime

from typing import Any

import pandas as pd


def is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    if pd.isna(value):
        return True
    return str(value).strip() in {"", "nan", "NaN", "None", "null", "-"}


def clean_text(value: Any, default: str = "") -> str:
    if is_blank(value):
        return default
    return str(value).strip()


def parse_date(value: Any) -> date | None:
    if is_blank(value):
        return None
    if isinstance(value, date) and (not isinstance(value, datetime)):
        return value
    if isinstance(value, datetime):
        return value.date()
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def is_recent(target: date | None, report_date: date, future_days: int = 1) -> bool:
    if target is None:
        return False
    return 0 <= (target - report_date).days <= future_days
