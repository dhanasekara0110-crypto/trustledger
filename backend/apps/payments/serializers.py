import re
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from .models import Payment

MAX_AMOUNT = Decimal('10000000.00')
KEY_RE = re.compile(r'^[A-Za-z0-9_\-]{8,64}$')


def parse_idempotency_key(request):
    key = request.headers.get('Idempotency-Key') or request.data.get('idempotency_key') or ''
    key = str(key).strip()
    if key and not KEY_RE.match(key):
        raise serializers.ValidationError({'idempotency_key': 'Use 8-64 letters, digits, - or _.'})
    return key or None


def combine_paid_at(d, t):
    """Combine optional date/time (Asia/Kolkata). Future timestamps are rejected."""
    now = timezone.localtime()
    day = d or now.date()
    if t is not None:
        moment = datetime.combine(day, t)
    elif day == now.date():
        return now
    else:
        moment = datetime.combine(day, time(0, 0))
    paid_at = timezone.make_aware(moment)
    if paid_at > now + timedelta(minutes=5):
        raise serializers.ValidationError({'date': 'Payment date/time cannot be in the future.'})
    return paid_at


class PaymentSerializer(serializers.ModelSerializer):
    member = serializers.IntegerField(source='member_id', read_only=True)
    member_code = serializers.CharField(source='member.member_id', read_only=True)
    member_name = serializers.CharField(source='member.name', read_only=True)
    description = serializers.CharField(source='notes', read_only=True)
    receipt_no = serializers.CharField(source='txn_id', read_only=True)
    recorded_by = serializers.SerializerMethodField()
    date = serializers.SerializerMethodField()
    time = serializers.SerializerMethodField()
    day = serializers.SerializerMethodField()
    month = serializers.SerializerMethodField()
    year = serializers.SerializerMethodField()
    reversal_reason = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = ['id', 'txn_id', 'receipt_no', 'member', 'member_code', 'member_name', 'amount', 'method',
                  'reference', 'description', 'status', 'paid_at', 'date', 'time', 'day', 'month', 'year',
                  'recorded_by', 'created_at', 'corrects', 'reversal_reason']

    def _local(self, obj):
        return timezone.localtime(obj.paid_at)

    def get_recorded_by(self, obj):
        return obj.recorded_by.get_full_name().strip() or obj.recorded_by.username

    def get_date(self, obj):
        return self._local(obj).date().isoformat()

    def get_time(self, obj):
        return self._local(obj).strftime('%H:%M:%S')

    def get_day(self, obj):
        return self._local(obj).strftime('%A')

    def get_month(self, obj):
        return self._local(obj).strftime('%B')

    def get_year(self, obj):
        return self._local(obj).year

    def get_reversal_reason(self, obj):
        rev = getattr(obj, 'reversal', None) if obj.status == Payment.Status.REVERSED else None
        return rev.reason if rev else None


class PaymentInputSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'), max_value=MAX_AMOUNT)
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    reference = serializers.CharField(required=False, allow_blank=True, max_length=64)
    date = serializers.DateField(required=False)
    time = serializers.TimeField(required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=1000)

    def validate_reference(self, value):
        return value.strip()

    def validate(self, attrs):
        attrs['paid_at'] = combine_paid_at(attrs.pop('date', None), attrs.pop('time', None))
        attrs['notes'] = attrs.pop('description', '').strip()
        attrs.setdefault('reference', '')
        return attrs


class PaymentCreateSerializer(PaymentInputSerializer):
    member = serializers.IntegerField(required=False)
    member_id = serializers.CharField(required=False, max_length=20)
    confirm_duplicate = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs.get('member') is None and not attrs.get('member_id'):
            raise serializers.ValidationError({'member': 'Select a member (member or member_id).'})
        attrs['member_ref'] = attrs.pop('member', None) or attrs.pop('member_id')
        attrs.pop('member_id', None)
        return attrs


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=500)


class CorrectionSerializer(PaymentInputSerializer, ReasonSerializer):
    pass
