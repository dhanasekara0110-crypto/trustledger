"""Bulk member import from CSV / XLSX with row-level validation (all-or-nothing)."""
import csv
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.audit import services as audit
from apps.core.models import Sequence
from apps.core.utils import normalize_phone

from .models import Member

MAX_ROWS = 20000
MAX_BYTES = 5 * 1024 * 1024
COLUMNS = {'name', 'mobile', 'address', 'registered_on', 'target', 'notes', 'status'}


def _rows(upload):
    if upload.size > MAX_BYTES:
        raise ValidationError({'file': 'File is larger than 5 MB.'})
    raw = upload.read()
    name = (upload.name or '').lower()
    if name.endswith('.xlsx'):
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        header = [str(c or '').strip().lower() for c in next(it, [])]
        return header, [list(r) for r in it]
    if name.endswith('.csv'):
        reader = csv.reader(io.StringIO(raw.decode('utf-8-sig')))
        header = [c.strip().lower() for c in next(reader, [])]
        return header, list(reader)
    raise ValidationError({'file': 'Upload a .csv or .xlsx file.'})


def _date(v):
    if v in (None, ''):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v).strip())


def import_members(upload, request, allow_duplicates=False):
    header, rows = _rows(upload)
    if not {'name', 'mobile'} <= set(header):
        raise ValidationError({'file': 'Header row must include at least: name, mobile.'})
    unknown = set(header) - COLUMNS
    if unknown:
        raise ValidationError({'file': f'Unknown columns: {", ".join(sorted(unknown))}'})
    if len(rows) > MAX_ROWS:
        raise ValidationError({'file': f'Too many rows (max {MAX_ROWS}).'})

    parsed, errors, seen = [], [], set()
    for i, row in enumerate(rows, start=2):  # row 1 is the header
        rec = {h: (row[j] if j < len(row) else None) for j, h in enumerate(header)}
        if not any(v not in (None, '') for v in rec.values()):
            continue
        try:
            name = ' '.join(str(rec.get('name') or '').split())
            if len(name) < 2:
                raise ValueError('name: required')
            try:
                mobile = normalize_phone(str(rec.get('mobile') or ''))
            except ValueError as e:
                raise ValueError(f'mobile: {e}')
            status = str(rec.get('status') or 'active').strip().lower()
            if status not in ('active', 'inactive'):
                raise ValueError('status: must be active or inactive')
            target = None
            if rec.get('target') not in (None, ''):
                try:
                    target = Decimal(str(rec['target']).strip())
                except InvalidOperation:
                    raise ValueError('target: not a number')
                if target < 0:
                    raise ValueError('target: must not be negative')
            try:
                registered = _date(rec.get('registered_on'))
            except ValueError:
                raise ValueError('registered_on: use YYYY-MM-DD')
            key = (name.lower(), mobile)
            if key in seen and not allow_duplicates:
                raise ValueError('duplicate of an earlier row in this file')
            seen.add(key)
            parsed.append(dict(name=name, mobile=mobile, address=str(rec.get('address') or '').strip(),
                               notes=str(rec.get('notes') or '').strip(), status=status,
                               target_amount=target, registered_on=registered))
        except ValueError as e:
            errors.append({'row': i, 'message': str(e)})
        if len(errors) >= 100:
            break

    if not errors and not allow_duplicates and parsed:
        existing = set(Member.objects.filter(mobile__in={p['mobile'] for p in parsed}, is_deleted=False)
                       .values_list('name', 'mobile'))
        existing = {(n.lower(), m) for n, m in existing}
        for idx, p in enumerate(parsed):
            if (p['name'].lower(), p['mobile']) in existing:
                errors.append({'row': idx + 2, 'message': 'a member with this name and mobile already exists'})
    if errors:
        raise ValidationError({'detail': 'Import rejected. Nothing was saved.', 'errors': errors[:100]})
    if not parsed:
        raise ValidationError({'file': 'The file contains no data rows.'})

    with transaction.atomic():
        first = Sequence.reserve('member', count=len(parsed), start=10000)
        objs = []
        for n, p in enumerate(parsed):
            if p['registered_on'] is None:
                p.pop('registered_on')
            objs.append(Member(member_id=f'MEM-{first + n}', created_by=request.user, **p))
        Member.objects.bulk_create(objs, batch_size=1000)
        audit.record(action='import', entity_type='member', request=request,
                     description=f'Imported {len(objs)} members from {upload.name}',
                     new={'count': len(objs), 'first_id': objs[0].member_id, 'last_id': objs[-1].member_id})
    return len(objs)
