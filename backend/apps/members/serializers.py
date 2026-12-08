from decimal import Decimal

from rest_framework import serializers

from apps.core.utils import mask_phone, normalize_phone

from .models import Member

AUDIT_FIELDS = ['name', 'mobile', 'address', 'registered_on', 'target_amount', 'notes', 'status', 'sms_consent']


class MemberSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(read_only=True)
    phone = serializers.CharField(source='mobile', max_length=20)
    joined_on = serializers.DateField(source='registered_on', required=False)
    total_paid = serializers.DecimalField(source='total_contribution', max_digits=14, decimal_places=2, read_only=True)
    remaining_balance = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, allow_null=True)
    overpaid_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True, allow_null=True)
    target_amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True,
                                             min_value=Decimal('0'))

    class Meta:
        model = Member
        fields = ['id', 'member_id', 'name', 'phone', 'address', 'joined_on', 'target_amount', 'notes', 'status',
                  'sms_consent', 'total_paid', 'remaining_balance', 'overpaid_amount', 'txn_count',
                  'last_payment_at', 'created_at']
        read_only_fields = ['member_id', 'txn_count', 'last_payment_at', 'created_at']

    def validate_name(self, value):
        value = ' '.join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError('Enter the full name.')
        return value

    def validate_phone(self, value):
        try:
            return normalize_phone(value)
        except ValueError as e:
            raise serializers.ValidationError(str(e))

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        if request is not None and not request.user.has_cap('members.sensitive'):
            data['phone'] = mask_phone(data['phone'])
            data['address'] = ''
            data['notes'] = ''
        return data

    def update(self, instance, validated_data):
        # Write only the changed columns so a concurrent payment's totals are never overwritten.
        for k, v in validated_data.items():
            setattr(instance, k, v)
        instance.save(update_fields=[*validated_data.keys(), 'updated_at'])
        return instance
