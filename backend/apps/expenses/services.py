from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.audit import services as audit
from apps.core.cache_utils import bump_summary_version
from apps.core.exceptions import ConflictError, DuplicateSuspected

from . import balance
from .models import Expense

FIELDS = ['txn_id', 'category', 'amount', 'method', 'payee', 'reference', 'spent_at', 'status']


def _snap(e):
    return {f: getattr(e, f) for f in FIELDS}


@transaction.atomic
def record_expense(*, actor, category, amount, method, payee, reference, spent_at, description,
                   idempotency_key=None, confirm_duplicate=False, ip=None):
    """Returns (expense, created). Takes the ledger lock, so two parallel expenses can never overspend."""
    amount = Decimal(amount)
    balance.lock_ledger()
    if idempotency_key:
        prev = Expense.objects.filter(idempotency_key=idempotency_key).first()
        if prev:
            if prev.amount != amount or prev.payee != payee:
                raise ConflictError('This idempotency key was already used for a different expense.')
            return prev, False
    if not confirm_duplicate:
        since = timezone.now() - timedelta(seconds=settings.DUPLICATE_WINDOW_SECONDS)
        if Expense.objects.filter(payee=payee, amount=amount, method=method, category=category,
                                  status=Expense.Status.CONFIRMED, created_at__gte=since).exists():
            raise DuplicateSuspected('An identical expense was just recorded. Confirm to record it again.')
    balance.ensure_not_negative_after(-amount)
    try:
        with transaction.atomic():
            e = Expense.objects.create(category=category, amount=amount, method=method, payee=payee,
                                       reference=reference or '', description=description or '',
                                       spent_at=spent_at, recorded_by=actor,
                                       idempotency_key=idempotency_key or None, ip_address=ip)
    except IntegrityError:
        prev = Expense.objects.filter(idempotency_key=idempotency_key).first() if idempotency_key else None
        if prev:
            return prev, False
        raise ConflictError('This expense conflicts with an existing record.')
    audit.record(action='expense_create', entity_type='expense', entity_id=e.txn_id, actor=actor, ip=ip,
                 description=f'Recorded expense {e.amount} ({e.method}) to {e.payee} [{e.category}]', new=_snap(e))
    transaction.on_commit(bump_summary_version)
    return e, True


@transaction.atomic
def reverse_expense(*, expense_id, actor, reason, ip=None):
    balance.lock_ledger()
    try:
        e = Expense.objects.select_for_update().get(pk=expense_id)
    except Expense.DoesNotExist:
        raise NotFound('Expense not found.')
    if e.status == Expense.Status.REVERSED:
        raise ConflictError('This expense has already been reversed.')
    before = _snap(e)
    e.status = Expense.Status.REVERSED
    e.reversed_at = timezone.now()
    e.reversed_by = actor
    e.reversal_reason = reason
    e.save(update_fields=['status', 'reversed_at', 'reversed_by', 'reversal_reason'])
    audit.record(action='expense_reverse', entity_type='expense', entity_id=e.txn_id, actor=actor, ip=ip,
                 description=f'Reversed expense {e.amount} to {e.payee}', previous=before, new=_snap(e),
                 reason=reason)
    transaction.on_commit(bump_summary_version)
    return e
