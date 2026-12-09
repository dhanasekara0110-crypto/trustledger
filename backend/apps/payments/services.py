"""All money-moving logic lives here, server-side. The frontend never computes totals.

Concurrency model: every operation first row-locks the MEMBER (SELECT ... FOR UPDATE), so all
writes touching one member are serialised and lock order is always member -> payment (no deadlocks).
Audit rows and SMS notification rows are written inside the same transaction; the SMS is enqueued
only on commit.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.audit import services as audit
from apps.core.cache_utils import bump_summary_version
from apps.core.exceptions import ConflictError, DuplicateSuspected
from apps.expenses import balance as ledger
from apps.members.models import Member
from apps.notifications import services as sms
from apps.notifications.models import Notification

from .models import Payment, PaymentReversal

PAY_FIELDS = ['txn_id', 'amount', 'method', 'reference', 'paid_at', 'status']


def _snap(p):
    return {f: getattr(p, f) for f in PAY_FIELDS} | {'member': p.member.member_id}


def _lock_member(ref):
    qs = Member.objects.select_for_update().filter(is_deleted=False)
    try:
        return qs.get(pk=ref) if isinstance(ref, int) else qs.get(member_id__iexact=str(ref).strip())
    except Member.DoesNotExist:
        raise ValidationError({'member': 'Member not found.'})


def _refresh_member_aggregates(member, delta):
    member.total_contribution += delta
    member.txn_count += 1 if delta > 0 else -1
    member.last_payment_at = (Payment.objects.filter(member=member, status=Payment.Status.CONFIRMED)
                              .aggregate(m=Max('paid_at'))['m'])
    member.save(update_fields=['total_contribution', 'txn_count', 'last_payment_at', 'updated_at'])


def _check_duplicate_reference(method, reference):
    if method == Payment.Method.UPI and reference:
        if Payment.objects.filter(method='upi', status=Payment.Status.CONFIRMED, reference__iexact=reference).exists():
            raise ConflictError('This UPI reference is already recorded on another confirmed payment.')


def _insert(member, *, amount, method, reference, paid_at, notes, actor, key, ip, corrects=None):
    p = Payment.objects.create(member=member, amount=amount, method=method, reference=reference or '',
                               paid_at=paid_at, notes=notes or '', recorded_by=actor, idempotency_key=key or None,
                               ip_address=ip, corrects=corrects)
    _refresh_member_aggregates(member, amount)
    return p


def _after_commit():
    transaction.on_commit(bump_summary_version)


@transaction.atomic
def record_payment(*, actor, member_ref, amount, method, reference, paid_at, notes, idempotency_key=None,
                   confirm_duplicate=False, ip=None):
    """Returns (payment, created). A repeated idempotency key returns the original payment."""
    amount = Decimal(amount)
    member = _lock_member(member_ref)
    if idempotency_key:
        prev = Payment.objects.select_related('member').filter(idempotency_key=idempotency_key).first()
        if prev:
            if prev.member_id != member.pk or prev.amount != amount:
                raise ConflictError('This idempotency key was already used for a different payment.')
            return prev, False
    if member.status != Member.Status.ACTIVE:
        raise ValidationError({'member': 'This member is inactive. Reactivate the member before recording a payment.'})
    _check_duplicate_reference(method, reference)
    if not confirm_duplicate:
        since = timezone.now() - timedelta(seconds=settings.DUPLICATE_WINDOW_SECONDS)
        if Payment.objects.filter(member=member, amount=amount, method=method, status=Payment.Status.CONFIRMED,
                                  created_at__gte=since).exists():
            raise DuplicateSuspected('An identical payment was just recorded for this member. '
                                     'Confirm to record it again.')
    try:
        with transaction.atomic():
            p = _insert(member, amount=amount, method=method, reference=reference, paid_at=paid_at, notes=notes,
                        actor=actor, key=idempotency_key, ip=ip)
    except IntegrityError:
        prev = Payment.objects.filter(idempotency_key=idempotency_key).first() if idempotency_key else None
        if prev:
            return prev, False
        raise ConflictError('This payment could not be saved because it conflicts with an existing record.')
    p.member = member
    audit.record(action='payment_create', entity_type='payment', entity_id=p.txn_id, actor=actor, ip=ip,
                 description=f'Recorded {p.amount} ({p.method}) for {member.member_id}', new=_snap(p))
    sms.notify_payment(Notification.Kind.PAYMENT_RECORDED, member, p)
    _after_commit()
    return p, True


def _locked_payment(payment_id):
    """Lock member first, then the payment (global lock order)."""
    try:
        member_id = Payment.objects.values_list('member_id', flat=True).get(pk=payment_id)
    except Payment.DoesNotExist:
        raise NotFound('Payment not found.')
    member = Member.objects.select_for_update().get(pk=member_id)
    payment = Payment.objects.select_for_update().select_related('member', 'recorded_by').get(pk=payment_id)
    payment.member = member
    return member, payment


def _reverse_locked(member, payment, actor, reason, ip):
    if payment.status == Payment.Status.REVERSED:
        raise ConflictError('This payment has already been reversed.')
    PaymentReversal.objects.create(payment=payment, reversed_by=actor, reason=reason, ip_address=ip)
    payment.status = Payment.Status.REVERSED
    payment.save(update_fields=['status'])
    _refresh_member_aggregates(member, -payment.amount)


@transaction.atomic
def reverse_payment(*, payment_id, actor, reason, ip=None):
    member, payment = _locked_payment(payment_id)
    if payment.status == Payment.Status.CONFIRMED:
        ledger.lock_ledger()
        ledger.ensure_not_negative_after(-payment.amount)  # reversing income must not leave expenses unfunded
    before = _snap(payment)
    _reverse_locked(member, payment, actor, reason, ip)
    audit.record(action='payment_reverse', entity_type='payment', entity_id=payment.txn_id, actor=actor, ip=ip,
                 description=f'Reversed {payment.amount} for {member.member_id}', previous=before,
                 new=_snap(payment), reason=reason)
    sms.notify_payment(Notification.Kind.PAYMENT_REVERSED, member, payment)
    _after_commit()
    return payment


@transaction.atomic
def correct_payment(*, payment_id, actor, reason, amount, method, reference, paid_at, notes, idempotency_key=None,
                    ip=None):
    """Atomically reverse the original and record the replacement, linked via `corrects`."""
    member, old = _locked_payment(payment_id)
    amount = Decimal(amount)
    if idempotency_key:
        prev = Payment.objects.filter(idempotency_key=idempotency_key).first()
        if prev:
            return prev
    if old.status == Payment.Status.CONFIRMED and amount < old.amount:
        ledger.lock_ledger()
        ledger.ensure_not_negative_after(amount - old.amount)
    before = _snap(old)
    old_amount = old.amount
    _reverse_locked(member, old, actor, f'Corrected: {reason}', ip)  # frees the UPI ref for the replacement
    _check_duplicate_reference(method, reference)
    new = _insert(member, amount=amount, method=method, reference=reference, paid_at=paid_at, notes=notes,
                  actor=actor, key=idempotency_key, ip=ip, corrects=old)
    new.member = member
    audit.record(action='payment_correct', entity_type='payment', entity_id=old.txn_id, actor=actor, ip=ip,
                 description=f'Corrected {old.txn_id} -> {new.txn_id} for {member.member_id}', previous=before,
                 new=_snap(new), reason=reason)
    sms.notify_payment(Notification.Kind.PAYMENT_CORRECTED, member, new, old_amount=old_amount)
    _after_commit()
    return new