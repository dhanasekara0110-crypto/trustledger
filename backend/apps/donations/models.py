from decimal import Decimal

from django.conf import settings
from django.db import models, transaction

from apps.core.immutability import FinancialQuerySet, ImmutableRecordError
from apps.core.models import Sequence
from apps.core.utils import new_txn_id


class Donor(models.Model):
    donor_id = models.CharField(max_length=20, unique=True, editable=False)  # DON-10001
    name = models.CharField(max_length=150)
    mobile = models.CharField(max_length=10, db_index=True)
    address = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    total_donated = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    donation_count = models.PositiveIntegerField(default=0)
    last_donation_at = models.DateTimeField(null=True, blank=True)
    is_deleted = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        constraints = [models.CheckConstraint(check=models.Q(total_donated__gte=0), name='donor_total_non_negative')]

    def save(self, *args, **kwargs):
        if self._state.adding and not self.donor_id:
            with transaction.atomic():
                self.donor_id = f'DON-{Sequence.reserve("donor", start=10000)}'
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.donor_id} {self.name}'


class DonationQuerySet(FinancialQuerySet):
    mutable = frozenset({'status', 'reversed_at', 'reversed_by', 'reversal_reason'})


class Donation(models.Model):
    """Separate table from member payments. Same immutability rules."""

    class Method(models.TextChoices):
        CASH = 'cash', 'Cash'
        UPI = 'upi', 'UPI'

    class Status(models.TextChoices):
        CONFIRMED = 'confirmed', 'Confirmed'
        REVERSED = 'reversed', 'Reversed'

    txn_id = models.CharField(max_length=32, unique=True, editable=False)
    donor = models.ForeignKey(Donor, on_delete=models.PROTECT, related_name='donations')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=8, choices=Method.choices)
    reference = models.CharField(max_length=64, blank=True)
    paid_at = models.DateTimeField()
    purpose = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    idempotency_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                    related_name='+')
    reversal_reason = models.CharField(max_length=500, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = DonationQuerySet.as_manager()
    MUTABLE = {'status', 'reversed_at', 'reversed_by', 'reversal_reason'}

    class Meta:
        ordering = ['-paid_at', '-id']
        constraints = [
            models.CheckConstraint(check=models.Q(amount__gt=0), name='donation_amount_positive'),
            models.UniqueConstraint(fields=['reference'], name='donation_upi_ref_unique_when_confirmed',
                                    condition=models.Q(method='upi', status='confirmed') & ~models.Q(reference='')),
        ]
        indexes = [
            models.Index(fields=['donor', '-paid_at']),
            models.Index(fields=['paid_at']),
            models.Index(fields=['status', 'paid_at']),
            models.Index(fields=['method', 'paid_at']),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding:
            if not self.txn_id:
                self.txn_id = new_txn_id('DNT')
            if not self.idempotency_key:
                self.idempotency_key = None
        else:
            fields = kwargs.get('update_fields')
            if not fields or set(fields) - self.MUTABLE:
                raise ImmutableRecordError('Donations are immutable; use a reversal.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('Financial records can never be deleted.')
