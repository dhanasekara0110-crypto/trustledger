import csv
import io

from django.db.models import Count, F, Sum
from django.http import HttpResponse, StreamingHttpResponse
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit import services as audit
from apps.core.utils import apply_range, safe_cell
from apps.donations.filters import apply_donation_filters
from apps.donations.models import Donation
from apps.expenses.filters import apply_expense_filters
from apps.expenses.models import Expense
from apps.members.models import Member
from apps.members.views import apply_member_search
from apps.payments.filters import apply_payment_filters
from apps.payments.models import Payment

KINDS = {'payments', 'donations', 'expenses', 'member-wise', 'members'}
MAX_ROWS = 100_000
MAX_PDF_ROWS = 3_000


def _dt(v):
    return timezone.localtime(v)


def _payments(p):
    qs = apply_payment_filters(Payment.objects.select_related('member', 'recorded_by'), p).order_by('-paid_at', '-id')
    head = ['Transaction ID', 'Date', 'Time', 'Day', 'Month', 'Year', 'Member ID', 'Member', 'Amount', 'Method',
            'Reference', 'Status', 'Recorded by', 'Notes']

    def rows():
        for x in qs.iterator(chunk_size=2000):
            t = _dt(x.paid_at)
            yield [x.txn_id, t.date().isoformat(), t.strftime('%H:%M'), t.strftime('%A'), t.strftime('%B'), t.year,
                   x.member.member_id, x.member.name, x.amount, x.get_method_display(), x.reference,
                   x.get_status_display(), x.recorded_by.username, x.notes]
    return head, rows()


def _donations(p):
    qs = apply_donation_filters(Donation.objects.select_related('donor', 'recorded_by'), p).order_by('-paid_at', '-id')
    head = ['Transaction ID', 'Date', 'Time', 'Donor ID', 'Donor', 'Amount', 'Method', 'Reference', 'Purpose',
            'Status', 'Recorded by']

    def rows():
        for x in qs.iterator(chunk_size=2000):
            t = _dt(x.paid_at)
            yield [x.txn_id, t.date().isoformat(), t.strftime('%H:%M'), x.donor.donor_id, x.donor.name, x.amount,
                   x.get_method_display(), x.reference, x.purpose, x.get_status_display(), x.recorded_by.username]
    return head, rows()


def _expenses(p):
    qs = apply_expense_filters(Expense.objects.select_related('recorded_by'), p).order_by('-spent_at', '-id')
    head = ['Transaction ID', 'Date', 'Time', 'Category', 'Paid to', 'Amount', 'Method', 'Reference', 'Description',
            'Status', 'Recorded by']

    def rows():
        for x in qs.iterator(chunk_size=2000):
            t = _dt(x.spent_at)
            yield [x.txn_id, t.date().isoformat(), t.strftime('%H:%M'), x.get_category_display(), x.payee, x.amount,
                   x.get_method_display(), x.reference, x.description, x.get_status_display(), x.recorded_by.username]
    return head, rows()


def _member_wise(p):
    qs = apply_range(Payment.objects.filter(status='confirmed'), p, 'paid_at')
    qs = (qs.values('member_id').annotate(code=F('member__member_id'), name=F('member__name'), n=Count('id'),
                                          total=Sum('amount')).order_by('-total', 'member_id'))
    head = ['Member ID', 'Member', 'Payments', 'Total paid']

    def rows():
        for r in qs.iterator(chunk_size=2000):
            yield [r['code'], r['name'], r['n'], r['total']]
    return head, rows()


def _members(p):
    qs = Member.objects.filter(is_deleted=False)
    if p.get('status') in Member.Status.values:
        qs = qs.filter(status=p['status'])
    qs = apply_member_search(qs, p.get('search')).order_by('member_id')
    head = ['Member ID', 'Name', 'Mobile', 'Address', 'Registered on', 'Status', 'Target', 'Total contribution',
            'Transactions']

    def rows():
        for m in qs.iterator(chunk_size=2000):
            yield [m.member_id, m.name, m.mobile, m.address, m.registered_on.isoformat(), m.status, m.target_amount,
                   m.total_contribution, m.txn_count]
    return head, rows()


BUILDERS = {'payments': _payments, 'donations': _donations, 'expenses': _expenses, 'member-wise': _member_wise, 'members': _members}


def _limited(rows, limit):
    for i, r in enumerate(rows):
        if i >= limit:
            raise ValidationError({'detail': f'Export is limited to {limit:,} rows. Narrow the date range.'})
        yield r


def _clean(row):
    return [safe_cell(c) for c in row]


def build_response(request, kind, fmt):
    head, rows = BUILDERS[kind](request.query_params)
    stamp = timezone.localtime().strftime('%Y%m%d-%H%M')
    name = f'trustledger-{kind}-{stamp}.{fmt}'
    audit.record(action='export', entity_type=kind, request=request, description=f'Exported {kind} as {fmt}',
                 new={'filters': dict(request.query_params.items()), 'format': fmt})
    if fmt == 'csv':
        def gen():
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(head)
            yield '﻿' + buf.getvalue()
            for r in _limited(rows, MAX_ROWS):
                buf.seek(0)
                buf.truncate()
                w.writerow(_clean(r))
                yield buf.getvalue()
        resp = StreamingHttpResponse(gen(), content_type='text/csv; charset=utf-8')
    elif fmt == 'xlsx':
        from openpyxl import Workbook
        wb = Workbook(write_only=True)
        ws = wb.create_sheet(kind[:30])
        ws.append(head)
        for r in _limited(rows, MAX_ROWS):
            ws.append([float(c) if hasattr(c, 'quantize') else c for c in _clean(r)])
        out = io.BytesIO()
        wb.save(out)
        resp = HttpResponse(out.getvalue(),
                            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    else:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
        data = [head] + [[str(c) if c is not None else '' for c in _clean(r)] for r in _limited(rows, MAX_PDF_ROWS)]
        out = io.BytesIO()
        doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24,
                                bottomMargin=24)
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#142B45')),
                                   ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('FONTSIZE', (0, 0), (-1, -1), 7),
                                   ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
                                   ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F8F7')])]))
        doc.build([table])
        resp = HttpResponse(out.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'attachment; filename="{name}"'
    return resp