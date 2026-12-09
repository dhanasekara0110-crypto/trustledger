from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.payments.serializers import MAX_AMOUNT, combine_paid_at

from .models import Expense


class ExpenseSerializer(serializers.ModelSerializer):
    receipt_no = serializers.CharField(source='txn_id', read_only=True)
    category_label = serializers.CharField(source='get_category_display', read_only=True)
    recorded_by = serializers.SerializerMethodField()
    date = serializers.SerializerMethodField()
    time = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = ['id', 'txn_id', 'receipt_no', 'category', 'category_label', 'amount', 'method', 'payee',
                  'reference', 'description', 'status', 'spent_at', 'date', 'time', 'recorded_by',
                  'reversal_reason', 'created_at']

    def _l(self, o):
        return timezone.localtime(o.spent_at)

    def get_recorded_by(self, o):
        return o.recorded_by.get_full_name().strip() or o.recorded_by.username

    def get_date(self, o):
        return self._l(o).date().isoformat()

    def get_time(self, o):
        return self._l(o).strftime('%H:%M:%S')


class ExpenseCreateSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=Expense.Category.choices)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'), max_value=MAX_AMOUNT)
    method = serializers.ChoiceField(choices=Expense.Method.choices)
    payee = serializers.CharField(max_length=150)
    reference = serializers.CharField(required=False, allow_blank=True, max_length=64)
    description = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    date = serializers.DateField(required=False)
    time = serializers.TimeField(required=False)
    confirm_duplicate = serializers.BooleanField(required=False, default=False)

    def validate_payee(self, v):
        v = ' '.join(v.split())
        if len(v) < 2:
            raise serializers.ValidationError('Enter who was paid.')
        return v

    def validate(self, a):
        a['spent_at'] = combine_paid_at(a.pop('date', None), a.pop('time', None))
        a['reference'] = a.get('reference', '').strip()
        a['description'] = a.get('description', '').strip()
        return a
