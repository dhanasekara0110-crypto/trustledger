from datetime import datetime, time, timedelta

from django.core.cache import cache
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.cache_utils import summary_version
from apps.core.pagination import StandardPagination
from apps.core.utils import apply_range, d0, mask_phone, resolve_range
from apps.donations.models import Donation
from apps.expenses import balance as ledger
from apps.expenses.models import Expense
from apps.members.models import Member
from apps.payments.models import Payment

from .exports import KINDS, build_response

TRUNC = {'daily': TruncDay, 'weekly': TruncWeek, 'monthly': TruncMonth, 'yearly': TruncYear}


def _confirmed(model):
    return model.objects.filter(status='confirmed')


def _sum_block(qs):
    a = qs.aggregate(total=Sum('amount'), n=Count('id'), cash=Sum('amount', filter=Q(method='cash')),
                     upi=Sum('amount', filter=Q(method='upi')))
    return {'total': d0(a['total']), 'count': a['n'], 'cash': d0(a['cash']), 'upi': d0(a['upi'])}


def _month_key(dt):
    return timezone.localtime(dt).strftime('%Y-%m')


class SummaryView(APIView):
    """Dashboard numbers straight from confirmed transactions. Cached briefly and invalidated by every
    financial write (see cache_utils), so figures never lag a recorded payment."""
    required_cap = 'reports.view'

    def get(self, request):
        p = request.query_params
        key = f'tl:summary:{summary_version()}:{p.get("range", "")}:{p.get("date_from", "")}:{p.get("date_to", "")}'
        cached = cache.get(key)
        if cached is not None:
            return Response(cached)
        start, end = resolve_range(p)
        pay = apply_range(_confirmed(Payment), p, 'paid_at')
        don = apply_range(_confirmed(Donation), p, 'paid_at')
        exp = apply_range(_confirmed(Expense), p, 'spent_at')
        pay_block, don_block, exp_block = _sum_block(pay), _sum_block(don), _sum_block(exp)
        income = pay_block['total'] + don_block['total']

        now = timezone.localtime()
        today = now.date()
        mk = lambda d: timezone.make_aware(datetime.combine(d, time.min))  # noqa: E731
        monday = today - timedelta(days=today.weekday())
        periods = {
            'today': mk(today), 'week': mk(monday), 'month': mk(today.replace(day=1)),
            'year': mk(today.replace(month=1, day=1)),
        }
        collection = {}
        for name, since in periods.items():
            collection[name] = {
                'payments': d0(_confirmed(Payment).filter(paid_at__gte=since).aggregate(t=Sum('amount'))['t']),
                'donations': d0(_confirmed(Donation).filter(paid_at__gte=since).aggregate(t=Sum('amount'))['t']),
                'expenses': d0(_confirmed(Expense).filter(spent_at__gte=since).aggregate(t=Sum('amount'))['t']),
            }

        month_start = start or mk((today.replace(day=1) - timedelta(days=330)).replace(day=1))
        monthly = {}
        for field, model, col in (('payments', Payment, 'paid_at'), ('donations', Donation, 'paid_at'),
                                  ('expenses', Expense, 'spent_at')):
            qs = _confirmed(model).filter(**{f'{col}__gte': month_start})
            if end:
                qs = qs.filter(**{f'{col}__lt': end})
            for r in qs.annotate(m=TruncMonth(col)).values('m').annotate(t=Sum('amount')):
                monthly.setdefault(_month_key(r['m']), {'month': _month_key(r['m']), 'payments': d0(None),
                                                        'donations': d0(None), 'expenses': d0(None)})[field] = r['t']
        data = {
            'total_members': Member.objects.filter(is_deleted=False).count(),
            'active_members': Member.objects.filter(is_deleted=False, status='active').count(),
            'total_payments': pay_block['total'], 'total_donations': don_block['total'],
            'transaction_count': pay_block['count'], 'donation_count': don_block['count'],
            'payment_methods': {'cash': pay_block['cash'], 'upi': pay_block['upi']},
            'donation_methods': {'cash': don_block['cash'], 'upi': don_block['upi']},
            'total_expenses': exp_block['total'], 'expense_count': exp_block['count'],
            'expense_methods': {'cash': exp_block['cash'], 'upi': exp_block['upi']},
            # for the selected range: what came in minus what went out
            'net_balance': income - exp_block['total'],
            # all-time money on hand, ignoring the range filter
            'available_balance': ledger.totals()['available'],
            'collection': collection,
            'monthly': [monthly[k] for k in sorted(monthly)],
            'generated_at': now.isoformat(),
        }
        data = {k: _plain(v) for k, v in data.items()}
        cache.set(key, data, 30)
        return Response(data)


def _plain(v):
    from decimal import Decimal
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return v


class PeriodReportView(APIView):
    """GET /reports/{daily|weekly|monthly|yearly}/ - collection per period, cash/UPI split included."""
    required_cap = 'reports.view'
    DEFAULT_SPAN = {'daily': 30, 'weekly': 84, 'monthly': 365, 'yearly': 365 * 5}

    def get(self, request, period):
        if period not in TRUNC:
            raise NotFound()
        p = request.query_params
        start, end = resolve_range(p)
        if start is None:
            start = timezone.localtime() - timedelta(days=self.DEFAULT_SPAN[period])
        out = {}
        for field, model, col in (('payments', Payment, 'paid_at'), ('donations', Donation, 'paid_at'),
                                  ('expenses', Expense, 'spent_at')):
            qs = _confirmed(model).filter(**{f'{col}__gte': start})
            if end:
                qs = qs.filter(**{f'{col}__lt': end})
            rows = (qs.annotate(b=TRUNC[period](col)).values('b')
                    .annotate(total=Sum('amount'), n=Count('id'), cash=Sum('amount', filter=Q(method='cash')),
                              upi=Sum('amount', filter=Q(method='upi'))).order_by('b'))
            for r in rows:
                key = timezone.localtime(r['b']).date().isoformat()
                slot = out.setdefault(key, {'period': key})
                slot[field] = {'total': str(d0(r['total'])), 'count': r['n'], 'cash': str(d0(r['cash'])),
                               'upi': str(d0(r['upi']))}
        return Response({'period': period, 'results': [out[k] for k in sorted(out)]})


class MemberWiseView(APIView):
    required_cap = 'reports.view'

    def get(self, request):
        p = request.query_params
        qs = apply_range(_confirmed(Payment), p, 'paid_at')
        if p.get('search'):
            s = p['search'].strip()
            qs = qs.filter(Q(member__name__icontains=s) | Q(member__member_id__iexact=s))
        qs = (qs.values('member_id').annotate(member_code=F('member__member_id'), member_name=F('member__name'),
                                              phone=F('member__mobile'), payment_count=Count('id'),
                                              total_paid=Sum('amount')).order_by('-total_paid', 'member_id'))
        pager = StandardPagination()
        page = pager.paginate_queryset(qs, request, view=self)
        sensitive = request.user.has_cap('members.sensitive')
        rows = [{'member_id': r['member_id'], 'member_code': r['member_code'], 'member_name': r['member_name'],
                 'phone': r['phone'] if sensitive else mask_phone(r['phone']),
                 'payment_count': r['payment_count'], 'total_paid': str(r['total_paid'])} for r in page]
        return pager.get_paginated_response(rows)


class ExportView(APIView):
    """GET /reports/export/{payments|donations|expenses|member-wise|members}/?file=xlsx|csv|pdf plus the same
    filters as the list endpoints. Permission-checked and written to the audit log."""
    required_cap = 'reports.export'

    def get(self, request, kind):
        if kind not in KINDS:
            raise NotFound()
        if kind == 'members' and not request.user.has_cap('members.sensitive'):
            raise PermissionDenied('You are not allowed to export member personal data.')
        if kind == 'expenses' and not request.user.has_cap('expenses.view'):
            raise PermissionDenied('You are not allowed to export expenses.')
        fmt = request.query_params.get('file', 'xlsx')
        if fmt not in ('xlsx', 'csv', 'pdf'):
            raise ValidationError({'file': 'Use xlsx, csv or pdf.'})
        return build_response(request, kind, fmt)