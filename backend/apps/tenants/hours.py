from datetime import time
from zoneinfo import ZoneInfo

from django.utils import timezone


def _parse_time(value: str) -> time | None:
    try:
        hour, minute = str(value).split(":", 1)
        return time(int(hour), int(minute))
    except (TypeError, ValueError):
        return None


def is_open_now(business, now=None) -> bool:
    hours = getattr(business, "business_hours", None) or {}
    if not isinstance(hours, dict) or not hours:
        return True
    days = hours.get("days")
    open_time = _parse_time(hours.get("open"))
    close_time = _parse_time(hours.get("close"))
    if not isinstance(days, list) or not days or open_time is None or close_time is None:
        return True
    valid_days = {int(day) for day in days if isinstance(day, int) and 0 <= day <= 6}
    if not valid_days:
        return True
    tz = ZoneInfo(getattr(business, "timezone", None) or "Asia/Dhaka")
    current = now or timezone.now()
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    local = current.astimezone(tz)
    today = local.weekday()  # Monday=0 .. Sunday=6
    yesterday = (today - 1) % 7
    current_time = local.time().replace(tzinfo=None)
    if close_time <= open_time:
        if today in valid_days and current_time >= open_time:
            return True
        if yesterday in valid_days and current_time < close_time:
            return True
        return False
    return today in valid_days and open_time <= current_time < close_time
