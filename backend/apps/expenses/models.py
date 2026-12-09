from django.conf import settings
from django.db import models

from apps.core.immutability import FinancialQuerySet, ImmutableRecordError
from apps.core.utils import new_txn_id


class ExpenseQuerySet(FinancialQuerySet):
    mutable = frozenset({'status', 'reversed_at', 'reversed_by', 'reversal_reason'})


class Expense(models.Model):
    """Money paid out. Same rules as payments and donations: never deleted, money fields never change,
    a mistake is fixed by a reversal (which adds the amount back to the available balance)."""

    class Category(models.TextChoices):
        SALARY = 'salary', 'Salaries and wages'
        RENT = 'rent', 'Rent'
        UTILITIES = 'utilities', 'Utilities'
        EVENTS = 'events', 'Events and programmes'
        MAINTENANCE = 'maintenance', 'Repairs and maintenance'
        SUPPLIES = 'supplies', 'Supplies'
        TRAVEL = 'travel', 'Travel'
        AID = 'aid', 'Aid and charity'
        PROFESSIONAL = 'professional', 'Professional fees'
        OTHER = 'other', 'Other'

    class Method(models.TextChoices):
        CASH = 'cash', 'Cash'
        UPI = 'upi', 'UPI'

    class Status(models.TextChoices):
        CONFIRMED = 'confirmed', 'Confirmed'
        REVERSED = 'reversed', 'Reversed'

    txn_id = models.CharField(max_length=32, unique=True, editable=False)
    category = models.CharField(max_length=20, choices=Category.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=8, choices=Method.choices)
    payee = models.CharField(max_length=150)
    reference = models.CharField(max_length=64, blank=True)  # bill / voucher / UPI reference
    description = models.TextField(blank=True)
    spent_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    idempotency_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
                                    related_name='+')
    reversal_reason = models.CharField(max_length=500, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ExpenseQuerySet.as_manager()

    class Meta:
        ordering = ['-spent_at', '-id']
        constraints = [models.CheckConstraint(check=models.Q(amount__gt=0), name='expense_amount_positive')]
        indexes = [
            models.Index(fields=['spent_at']),
            models.Index(fields=['status', 'spent_at']),
            models.Index(fields=['category', 'spent_at']),
        ]

    def __str__(self):
        return f'{self.txn_id} {self.amount}'

    def save(self, *args, **kwargs):
        if self._state.adding:
            if not self.txn_id:
                self.txn_id = new_txn_id('EXP')
            if not self.idempotency_key:
                self.idempotency_key = None
        else:
            fields = kwargs.get('update_fields')
            if not fields or set(fields) - ExpenseQuerySet.mutable:
                raise ImmutableRecordError('Expenses are immutable; use a reversal.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError('Financial records can never be deleted.')
