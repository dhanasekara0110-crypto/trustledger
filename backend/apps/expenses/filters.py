from django.db.models import Q

from apps.core.utils import apply_range

from .models import Expense


def apply_expense_filters(qs, p):
    if p.get('category') in Expense.Category.values:
        qs = qs.filter(category=p['category'])
    if p.get('method') in Expense.Method.values:
        qs = qs.filter(method=p['method'])
    if p.get('status') in Expense.Status.values:
        qs = qs.filter(status=p['status'])
    if p.get('search'):
        s = p['search'].strip()
        qs = qs.filter(Q(payee__icontains=s) | Q(txn_id__iexact=s) | Q(reference__icontains=s)
                       | Q(description__icontains=s))
    return apply_range(qs, p, 'spent_at')
