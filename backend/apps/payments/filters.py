from django.db.models import Q

from apps.core.utils import apply_range

from .models import Payment


def apply_payment_filters(qs, p):
    """Server-side filtering shared by the list endpoint and exports."""
    if p.get('member'):
        m = p['member'].strip()
        qs = qs.filter(member_id=m) if m.isdigit() else qs.filter(member__member_id__iexact=m)
    if p.get('method') in Payment.Method.values:
        qs = qs.filter(method=p['method'])
    if p.get('status') in Payment.Status.values:
        qs = qs.filter(status=p['status'])
    if p.get('recorded_by'):
        qs = qs.filter(recorded_by_id=p['recorded_by']) if p['recorded_by'].isdigit() \
            else qs.filter(recorded_by__username__iexact=p['recorded_by'])
    if p.get('search'):
        s = p['search'].strip()
        qs = qs.filter(Q(member__name__icontains=s) | Q(member__member_id__iexact=s) | Q(txn_id__iexact=s)
                       | Q(reference__icontains=s))
    return apply_range(qs, p, 'paid_at')
