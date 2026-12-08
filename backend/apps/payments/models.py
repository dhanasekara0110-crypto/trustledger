from django.conf import settings
from django.db import models

from apps.core.immutability import AppendOnlyModel, FinancialQuerySet, ImmutableRecordError
from apps.core.utils import new_txn_id


class Payment(models.Model):
    """One independent financial record. Never deleted; money fields never change.
    Mistakes are fixed by a reversal (status -> reversed) or a correction (reverse + new row)."""

    class Method(models.TextChoices):
        CASH = 'cash', 'Cash'
        UPI = 'upi', 'UPI'

    class Status(models.TextChoices):
        CONFIRMED = 'confirmed', 'Confirmed'
        REVERSED = 'reversed', 'Reversed'

    txn_id = models.CharField(max_length=32, unique=True, editable=False)
    member = models.ForeignKey('members.Member', on_delete=models.PROTECT, related_name='payments')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=8, choices=Method.choices)
    reference = models.CharField(max_length=64, blank=True)
    paid_at = models.DateTimeField()
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    idempotency_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    corrects = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='corrections')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)  # true server time of recording

    objects = FinancialQuerySet.as_manager()

    class Meta:
        ordering = ['-paid_at', '-id']
        constraints = [
            models.CheckConstraint(check=models.Q(amount__gt=0), name='payment_amount_positive'),
            # the same UPI transaction reference can only back one live payment
            models.UniqueConstraint(fields=['reference'], name='payment_upi_ref_unique_when_confirmed',
                                    condition=models.Q(method='upi', status='confirmed') & ~models.Q(reference='')),
        ]
        indexes = [
            models.Index(fields=['member', '-paid_at']),
            models.Index(fields=['paid_at']),
            models.Index(fields=['status', 'paid_at']),
            models.Index(fields=['method', 'paid_at']),
            models.Index(fields=['recorded_by', 'paid_at']),
        ]

    def __str__(self):
        return f'{self.txn_id} {self.amount}'

    def save(self, *args, **kwargs):
        if self._state.adding:
            if not self.txn_id:
                self.txn_id = new_txn_id('PAY')
            if not self.idempotency_key:
                self.idempotency_key = None
        else:
            fields = kwargs.get('update_fields')
            if not fields or set(fields) - {'status'}:
                raise ImmutableRecordError('Payments are immutable; use a reversal or correction.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('Financial records can never be deleted.')


class PaymentReversal(AppendOnlyModel):
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name='reversal')
    reversed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    reason = models.CharField(max_length=500)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    reversed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-reversed_at']
