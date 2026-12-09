from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.audit import services as audit
from apps.core.cache_utils import bump_summary_version
from apps.core.exceptions import ConflictError
from apps.expenses import balance as ledger
from apps.notifications import services as sms

from .models import Donation, Donor

FIELDS = ['txn_id', 'amount', 'method', 'reference', 'paid_at', 'status', 'purpose']


def _snap(d):
    return {f: getattr(d, f) for f in FIELDS} | {'donor': d.donor.donor_id}


def _refresh(donor, delta):
    donor.total_donated += delta
    donor.donation_count += 1 if delta > 0 else -1
    donor.last_donation_at = (Donation.objects.filter(donor=donor, status=Donation.Status.CONFIRMED)
                              .aggregate(m=Max('paid_at'))['m'])
    donor.save(update_fields=['total_donated', 'donation_count', 'last_donation_at', 'updated_at'])


def _donor(ref, name, phone, actor):
    """Resolve an existing donor (pk / DON-code) or create one from name + mobile."""
    if ref:
        qs = Donor.objects.select_for_update().filter(is_deleted=False)
        try:
            return qs.get(pk=ref) if isinstance(ref, int) else qs.get(donor_id__iexact=str(ref).strip())
        except Donor.DoesNotExist:
            raise ValidationError({'donor': 'Donor not found.'})
    existing = Donor.objects.select_for_update().filter(is_deleted=False, name__iexact=name, mobile=phone).first()
    if existing:
        return existing
    return Donor.objects.create(name=name, mobile=phone, created_by=actor)


@transaction.atomic
def record_donation(*, actor, donor_ref, donor_name, donor_phone, address, amount, method, reference, paid_at,
                    purpose, notes, idempotency_key=None, ip=None):
    amount = Decimal(amount)
    if idempotency_key:
        prev = Donation.objects.select_related('donor').filter(idempotency_key=idempotency_key).first()
        if prev:
            if prev.amount != amount:
                raise ConflictError('This idempotency key was already used for a different donation.')
            return prev, False
    donor = _donor(donor_ref, donor_name, donor_phone, actor)
    if address and not donor.address:
        donor.address = address
        donor.save(update_fields=['address', 'updated_at'])
    if method == Donation.Method.UPI and reference and Donation.objects.filter(
            method='upi', status='confirmed', reference__iexact=reference).exists():
        raise ConflictError('This UPI reference is already recorded on another confirmed donation.')
    try:
        with transaction.atomic():
            d = Donation.objects.create(donor=donor, amount=amount, method=method, reference=reference or '',
                                        paid_at=paid_at, purpose=purpose or '', notes=notes or '',
                                        recorded_by=actor, idempotency_key=idempotency_key or None, ip_address=ip)
            _refresh(donor, amount)
    except IntegrityError:
        prev = Donation.objects.filter(idempotency_key=idempotency_key).first() if idempotency_key else None
        if prev:
            return prev, False
        raise ConflictError('This donation conflicts with an existing record.')
    d.donor = donor
    audit.record(action='donation_create', entity_type='donation', entity_id=d.txn_id, actor=actor, ip=ip,
                 description=f'Recorded donation {d.amount} ({d.method}) from {donor.donor_id}', new=_snap(d))
    sms.notify_donation_receipt(donor, d)
    transaction.on_commit(bump_summary_version)
    return d, True


@transaction.atomic
def reverse_donation(*, donation_id, actor, reason, ip=None):
    try:
        donor_id = Donation.objects.values_list('donor_id', flat=True).get(pk=donation_id)
    except Donation.DoesNotExist:
        raise NotFound('Donation not found.')
    donor = Donor.objects.select_for_update().get(pk=donor_id)
    d = Donation.objects.select_for_update().get(pk=donation_id)
    d.donor = donor
    if d.status == Donation.Status.REVERSED:
        raise ConflictError('This donation has already been reversed.')
    ledger.lock_ledger()
    ledger.ensure_not_negative_after(-d.amount)  # reversing income must not leave expenses unfunded
    before = _snap(d)
    d.status = Donation.Status.REVERSED
    d.reversed_at = timezone.now()
    d.reversed_by = actor
    d.reversal_reason = reason
    d.save(update_fields=['status', 'reversed_at', 'reversed_by', 'reversal_reason'])
    _refresh(donor, -d.amount)
    audit.record(action='donation_reverse', entity_type='donation', entity_id=d.txn_id, actor=actor, ip=ip,
                 description=f'Reversed donation {d.amount} from {donor.donor_id}', previous=before,
                 new=_snap(d), reason=reason)
    transaction.on_commit(bump_summary_version)
    return d