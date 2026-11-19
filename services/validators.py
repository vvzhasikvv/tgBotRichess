"""Input validation helpers for client supplied order details."""

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo


PHONE_RE = re.compile(r"^\+?[0-9][0-9 ()-]{7,18}[0-9]$")


def normalize_phone(value: str) -> str | None:
    candidate = value.strip()
    digits = re.sub(r"\D", "", candidate)
    if not PHONE_RE.fullmatch(candidate) or not 10 <= len(digits) <= 15:
        return None
    return "+" + digits


def parse_area(value: str) -> int | None:
    cleaned = value.strip().lower().replace("м²", "").replace("м2", "").replace("м", "").replace(",", ".").strip()
    try:
        amount = float(cleaned)
    except ValueError:
        return None
    if not amount.is_integer() or not 1 <= amount <= 10000:
        return None
    return int(amount)


def parse_date(value: str, timezone: str) -> date | None:
    candidate = value.strip()
    parsed = None
    for pattern in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            parsed = datetime.strptime(candidate, pattern).date()
            break
        except ValueError:
            continue
    if parsed is None or parsed < datetime.now(ZoneInfo(timezone)).date():
        return None
    return parsed


def parse_time(value: str) -> str | None:
    try:
        return datetime.strptime(value.strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        return None
