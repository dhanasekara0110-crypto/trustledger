from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.core.utils import normalize_phone

from .models import User
from .roles import Role


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=256, trim_whitespace=False)


class MeSerializer(serializers.ModelSerializer):
    role_code = serializers.CharField(source='role', read_only=True)
    role = serializers.CharField(source='get_role_display', read_only=True)
    permissions = serializers.ListField(source='caps', child=serializers.CharField(), read_only=True)
    groups = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'is_staff', 'is_superuser',
                  'role', 'role_code', 'permissions', 'groups', 'last_login', 'mfa_enabled']

    def get_groups(self, obj):
        return []


class AdminSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)
    role_label = serializers.CharField(source='get_role_display', read_only=True)
    locked = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'role', 'role_label', 'phone',
                  'is_active', 'mfa_enabled', 'locked', 'last_login', 'date_joined', 'password']
        read_only_fields = ['mfa_enabled', 'last_login', 'date_joined']

    def get_locked(self, obj):
        return obj.is_locked()

    def validate_phone(self, value):
        return normalize_phone(value) if value else ''

    def validate_role(self, value):
        if value not in Role.values:
            raise serializers.ValidationError('Unknown role.')
        return value

    def validate(self, attrs):
        if self.instance is None:
            pw = attrs.get('password')
            if not pw:
                raise serializers.ValidationError({'password': 'A password is required.'})
            temp = User(username=attrs.get('username', ''), email=attrs.get('email', ''))
            validate_password(pw, temp)
        else:
            attrs.pop('password', None)
        return attrs

    def create(self, validated):
        return User.objects.create_user(**validated)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(trim_whitespace=False)
    new_password = serializers.CharField(trim_whitespace=False)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(trim_whitespace=False)
