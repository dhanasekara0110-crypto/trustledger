from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from apps.core.immutability import ImmutableRecordError
from apps.core.models import Sequence
from apps.core.utils import local_today


class Member(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        INACTIVE = 'inactive', 'Inactive'

    member_id = models.CharField(max_length=20, unique=True, editable=False)  # MEM-10001, never changes
    name = models.CharField(max_length=150)
    mobile = models.CharField(max_length=10, db_index=True)
    address = models.TextField(blank=True)
    registered_on = models.DateField(default=local_today)
    target_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    sms_consent = models.BooleanField(default=True)

    # Denormalised from confirmed payments, maintained only inside the payment services
    # (row-locked, same DB transaction). `manage.py verify_totals` re-derives and compares.
    total_contribution = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal('0.00'))
    txn_count = models.PositiveIntegerField(default=0)
    last_payment_at = models.DateTimeField(null=True, blank=True)

    is_deleted = models.BooleanField(default=False)  # soft delete (non-financial record)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    _orig_member_id = None

    class Meta:
        ordering = ['name']
        constraints = [
            models.CheckConstraint(check=models.Q(total_contribution__gte=0), name='member_total_non_negative'),
            models.CheckConstraint(check=models.Q(target_amount__isnull=True) | models.Q(target_amount__gte=0),
                                   name='member_target_non_negative'),
        ]
        indexes = [
            models.Index(fields=['status', 'name']),
            models.Index(fields=['-total_contribution']),
            models.Index(fields=['registered_on']),
        ]

    @classmethod
    def from_db(cls, db, field_names, values):
        inst = super().from_db(db, field_names, values)
        if 'member_id' in field_names:
            inst._orig_member_id = inst.member_id
        return inst

    def __str__(self):
        return f'{self.member_id} {self.name}'

    def save(self, *args, **kwargs):
        if self._state.adding:
            if not self.member_id:
                with transaction.atomic():
                    self.member_id = f'MEM-{Sequence.reserve("member", start=10000)}'
                    return super().save(*args, **kwargs)
        elif self._orig_member_id and self._orig_member_id != self.member_id:
            raise ImmutableRecordError('Member ID cannot be changed.')
        return super().save(*args, **kwargs)

    # ---- derived, never stored ---------------------------------------
    @property
    def remaining_balance(self):
        """Only when a target exists. Never negative: overpayment is reported separately."""
        if self.target_amount is None:
            return None
        return max(self.target_amount - self.total_contribution, Decimal('0.00'))

    @property
    def overpaid_amount(self):
        if self.target_amount is None:
            return None
        return max(self.total_contribution - self.target_amount, Decimal('0.00'))

    def soft_delete(self):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save(update_fields=['is_deleted', 'deleted_at'])
