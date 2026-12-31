import re
from datetime import datetime, timedelta

from django.utils import timezone

DATE_PATTERN = re.compile(
    r'(?P<day>\d{1,2})\s+(?P<month>[A-Za-ząćęłńóśźż]+)\s+'
    r'(?P<year>\d{4}).*?(?P<time>\d{1,2}:\d{2})',
    re.IGNORECASE | re.DOTALL,
)
RELATIVE_OFFSETS = {
    'today': 0,
    'dzisiaj': 0,
    'dziś': 0,
    'tomorrow': 1,
    'jutro': 1,
    'yesterday': -1,
    'wczoraj': -1,
}
RELATIVE_PATTERN = re.compile(
    r'\b(?P<label>today|tomorrow|yesterday|dzisiaj|dziś|jutro|wczoraj)\b.*?(?P<time>\d{1,2}:\d{2})',
    re.IGNORECASE | re.DOTALL,
)
MONTHS = {
    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
    'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
    'sty': 1, 'lut': 2, 'kwi': 4, 'maj': 5, 'cze': 6, 'lip': 7,
    'sie': 8, 'wrz': 9, 'paź': 10, 'lis': 11, 'gru': 12,
}


def parse_iso_datetime(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    if timezone.is_naive(parsed):
        return timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def parse_match_date(value: str, reference_now: datetime | None = None) -> datetime | None:
    if not value:
        return None
    tz = timezone.get_current_timezone()
    now = reference_now or timezone.now()

    rel = RELATIVE_PATTERN.search(value)
    if rel:
        hour, minute = map(int, rel.group('time').split(':'))
        offset = RELATIVE_OFFSETS[rel.group('label').lower()]
        base = timezone.localtime(now, tz).date() + timedelta(days=offset)
        return timezone.make_aware(datetime(base.year, base.month, base.day, hour, minute), tz)

    match = DATE_PATTERN.search(value)
    if not match:
        return None
    month = MONTHS.get(match.group('month').lower()[:3])
    if month is None:
        return None
    try:
        hour, minute = map(int, match.group('time').split(':'))
        parsed = datetime(
            int(match.group('year')),
            month,
            int(match.group('day')),
            hour,
            minute,
        )
    except ValueError:
        return None
    return timezone.make_aware(parsed, tz)


def is_within_week(
    match_dt: datetime,
    now: datetime | None = None,
    days: int = 7,
    mode: str = 'rolling',
) -> bool:
    ref = now or timezone.now()
    if mode == 'calendar_week':
        local_ref = timezone.localtime(ref)
        start = local_ref.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
            days=local_ref.weekday()
        )
        end = start + timedelta(days=7)
        return start <= match_dt < end
    return ref <= match_dt <= ref + timedelta(days=days)
