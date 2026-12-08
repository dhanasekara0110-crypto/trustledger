import ipaddress
import re
import uuid
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

PHONE_RE = re.compile(r'^[6-9]\d{9}$')
ZERO = Decimal('0.00')


def d0(value):
    return value if value is not None else ZERO


def local_today():
    return timezone.localdate()


def new_txn_id(prefix):
    return f'{prefix}-{timezone.localdate():%Y%m%d}-{uuid.uuid4().hex[:10].upper()}'


def normalize_phone(raw):
    digits = re.sub(r'\D', '', raw or '')
    if len(digits) == 12 and digits.startswith('91'):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith('0'):
        digits = digits[1:]
    if not PHONE_RE.match(digits):
        raise ValueError('Enter a valid 10-digit Indian mobile number.')
    return digits


def mask_phone(phone):
    if not phone or len(phone) <= 4:
        return phone
    return 'X' * (len(phone) - 4) + phone[-4:]


def client_ip(request):
    n = settings.NUM_PROXIES
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if n and xff:
        parts = [p.strip() for p in xff.split(',') if p.strip()]
        if len(parts) >= n:
            try:
                return str(ipaddress.ip_address(parts[-n]))
            except ValueError:
                pass
    return request.META.get('REMOTE_ADDR') or None


def jsonable(value):
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [jsonable(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    return value


def safe_cell(value):
    """Neutralise spreadsheet formula injection in exported text."""
    if isinstance(value, str) and value[:1] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + value
    return value


def _day_start(d):
    return timezone.make_aware(datetime.combine(d, time.min))


def _parse_date(value, field):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError({field: 'Use the format YYYY-MM-DD.'})


def resolve_range(params):
    """Return (start, end_exclusive) aware datetimes (Asia/Kolkata) or (None, None).

    Supports ?range=today|yesterday|this_week|last_week|this_month|last_month|this_year
    or ?date_from= / ?date_to= (inclusive dates).
    """
    today = timezone.localdate()
    preset = params.get('range')
    if preset:
        monday = today - timedelta(days=today.weekday())
        first = today.replace(day=1)
        last_month_end = first - timedelta(days=1)
        table = {
            'today': (today, today + timedelta(days=1)),
            'yesterday': (today - timedelta(days=1), today),
            'this_week': (monday, monday + timedelta(days=7)),
            'last_week': (monday - timedelta(days=7), monday),
            'this_month': (first, (first + timedelta(days=32)).replace(day=1)),
            'last_month': (last_month_end.replace(day=1), first),
            'this_year': (today.replace(month=1, day=1), today.replace(year=today.year + 1, month=1, day=1)),
        }
        if preset not in table:
            raise ValidationError({'range': 'Unknown range preset.'})
        s, e = table[preset]
        return _day_start(s), _day_start(e)
    start = end = None
    if params.get('date_from'):
        start = _day_start(_parse_date(params['date_from'], 'date_from'))
    if params.get('date_to'):
        end = _day_start(_parse_date(params['date_to'], 'date_to') + timedelta(days=1))
    if start and end and start >= end:
        raise ValidationError({'date_to': 'End date must not be before the start date.'})
    return start, end


def apply_range(qs, params, field):
    start, end = resolve_range(params)
    if start:
        qs = qs.filter(**{f'{field}__gte': start})
    if end:
        qs = qs.filter(**{f'{field}__lt': end})
    return qs
