from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.core.utils import mask_phone, normalize_phone
from apps.payments.serializers import MAX_AMOUNT, combine_paid_at

from .models import Donation, Donor


class DonorSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(source='mobile', max_length=20)
    total = serializers.DecimalField(source='total_donated', max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Donor
        fields = ['id', 'donor_id', 'name', 'phone', 'address', 'notes', 'total', 'donation_count',
                  'last_donation_at', 'created_at']
        read_only_fields = ['donor_id', 'donation_count', 'last_donation_at', 'created_at']

    def validate_name(self, v):
        v = ' '.join(v.split())
        if len(v) < 2:
            raise serializers.ValidationError('Enter the donor name.')
        return v

    def validate_phone(self, v):
        try:
            return normalize_phone(v)
        except ValueError as e:
            raise serializers.ValidationError(str(e))

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context['request'].user.has_cap('members.sensitive'):
            data['phone'] = mask_phone(data['phone'])
            data['address'] = ''
            data['notes'] = ''
        return data

    def update(self, instance, validated_data):
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save(update_fields=[*validated_data.keys(), 'updated_at'])
        return instance


class DonationSerializer(serializers.ModelSerializer):
    donor = serializers.IntegerField(source='donor_id', read_only=True)
    donor_code = serializers.CharField(source='donor.donor_id', read_only=True)
    donor_name = serializers.CharField(source='donor.name', read_only=True)
    donor_phone = serializers.SerializerMethodField()
    recorded_by = serializers.SerializerMethodField()
    date = serializers.SerializerMethodField()
    time = serializers.SerializerMethodField()
    day = serializers.SerializerMethodField()
    month = serializers.SerializerMethodField()
    year = serializers.SerializerMethodField()

    class Meta:
        model = Donation
        fields = ['id', 'txn_id', 'donor', 'donor_code', 'donor_name', 'donor_phone', 'amount', 'method',
                  'reference', 'purpose', 'notes', 'status', 'paid_at', 'date', 'time', 'day', 'month', 'year',
                  'recorded_by', 'reversal_reason', 'created_at']

    def _l(self, o):
        return timezone.localtime(o.paid_at)

    def get_donor_phone(self, o):
        ok = self.context['request'].user.has_cap('members.sensitive')
        return o.donor.mobile if ok else mask_phone(o.donor.mobile)

    def get_recorded_by(self, o):
        return o.recorded_by.get_full_name().strip() or o.recorded_by.username

    def get_date(self, o):
        return self._l(o).date().isoformat()

    def get_time(self, o):
        return self._l(o).strftime('%H:%M:%S')

    def get_day(self, o):
        return self._l(o).strftime('%A')

    def get_month(self, o):
        return self._l(o).strftime('%B')

    def get_year(self, o):
        return self._l(o).year


class DonationCreateSerializer(serializers.Serializer):
    donor = serializers.IntegerField(required=False)
    donor_id = serializers.CharField(required=False, max_length=20)
    donor_name = serializers.CharField(required=False, max_length=150)
    donor_phone = serializers.CharField(required=False, allow_blank=True, max_length=20)
    address = serializers.CharField(required=False, allow_blank=True, max_length=500)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'), max_value=MAX_AMOUNT)
    method = serializers.ChoiceField(choices=Donation.Method.choices, default=Donation.Method.CASH)
    reference = serializers.CharField(required=False, allow_blank=True, max_length=64)
    date = serializers.DateField(required=False)
    time = serializers.TimeField(required=False)
    purpose = serializers.CharField(required=False, allow_blank=True, max_length=150)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=1000)

    def validate(self, a):
        ref = a.pop('donor', None) or a.pop('donor_id', None)
        a.pop('donor_id', None)
        phone = a.get('donor_phone', '')
        if ref is None:
            if not a.get('donor_name'):
                raise serializers.ValidationError({'donor_name': 'Enter the donor name (or select a donor).'})
            try:
                phone = normalize_phone(phone)
            except ValueError as e:
                raise serializers.ValidationError({'donor_phone': str(e)})
        a['donor_ref'] = ref
        a['donor_phone'] = phone
        a['donor_name'] = ' '.join(a.get('donor_name', '').split())
        a['paid_at'] = combine_paid_at(a.pop('date', None), a.pop('time', None))
        a.setdefault('reference', '')
        a['reference'] = a['reference'].strip()
        a['address'] = a.get('address', '').strip()
        return a
