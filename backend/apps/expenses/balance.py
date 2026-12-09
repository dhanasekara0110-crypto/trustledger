"""The one place that defines "available balance":

    available = confirmed member payments + confirmed donations - confirmed expenses

All amounts are Decimal and computed by the database. Reversed rows never count.
"""
from decimal import Decimal

from django.db.models import Sum

from apps.core.models import Sequence
from apps.core.utils import d0
from apps.donations.models import Donation
from apps.payments.models import Payment

from .models import Expense

LOCK_NAME = 'balance_lock'


def _sum(model, **extra):
    return d0(model.objects.filter(status='confirmed', **extra).aggregate(t=Sum('amount'))['t'])


def totals():
    """All-time totals, overall and per method."""
    out = {}
    for key, model in (('payments', Payment), ('donations', Donation), ('expenses', Expense)):
        out[key] = {'total': _sum(model), 'cash': _sum(model, method='cash'), 'upi': _sum(model, method='upi')}
    out['available'] = {k: out['payments'][k] + out['donations'][k] - out['expenses'][k]
                        for k in ('total', 'cash', 'upi')}
    return out


def available_balance():
    return _sum(Payment) + _sum(Donation) - _sum(Expense)


def lock_ledger():
    """Serialise every operation that could take the balance below zero (expenses, reversing income).
    Must be called inside transaction.atomic(). Row lock is a no-op on SQLite, which has no concurrency."""
    Sequence.objects.get_or_create(name=LOCK_NAME, defaults={'value': 0})
    Sequence.objects.select_for_update().get(name=LOCK_NAME)


def ensure_not_negative_after(delta):
    """delta is the change to the available balance (negative for an expense / income reversal)."""
    from django.conf import settings
    from rest_framework.exceptions import ValidationError
    if getattr(settings, 'ALLOW_NEGATIVE_BALANCE', False):
        return
    balance = available_balance()
    if balance + Decimal(delta) < 0:
        raise ValidationError({'amount': f'Not enough funds. Available balance is Rs {balance:,.2f}.'})
