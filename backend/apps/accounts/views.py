import hmac
import logging
import time

import pyotp
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit import services as audit
from apps.core.crypto import decrypt, encrypt
from apps.core.exceptions import AccountLocked, Unauthorized
from apps.core.utils import client_ip

from .models import LoginLog, User
from .roles import Role
from .serializers import (AdminSerializer, ChangePasswordSerializer, LoginSerializer, MeSerializer,
                          PasswordResetConfirmSerializer, PasswordResetRequestSerializer)

log = logging.getLogger(__name__)
GENERIC_FAIL = 'Invalid username or password.'
MFA_SALT = 'tl-mfa-login'
MFA_TOKEN_MAX_AGE = 300


def _is_web(request):
    return request.headers.get('X-TL-Client') == 'web'


def _log_login(request, user, username, success, reason=''):
    LoginLog.objects.create(
        user=user, username_attempted=username[:150], ip_address=client_ip(request),
        user_agent=request.META.get('HTTP_USER_AGENT', '')[:300], success=success, reason=reason)


def revoke_all_sessions(user):
    for tok in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=tok)


def _set_refresh_cookie(response, refresh):
    response.set_cookie(
        settings.REFRESH_COOKIE_NAME, refresh,
        max_age=int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()),
        httponly=True, secure=settings.REFRESH_COOKIE_SECURE, samesite=settings.REFRESH_COOKIE_SAMESITE,
        path=settings.REFRESH_COOKIE_PATH)


def _clear_refresh_cookie(response):
    response.delete_cookie(settings.REFRESH_COOKIE_NAME, path=settings.REFRESH_COOKIE_PATH,
                           samesite=settings.REFRESH_COOKIE_SAMESITE)


def _token_response(request, user, with_user=True):
    refresh = RefreshToken.for_user(user)
    data = {'access': str(refresh.access_token)}
    if with_user:
        data['user'] = MeSerializer(user).data
    web = _is_web(request)
    if not web:  # native/mobile clients receive the refresh token in the body
        data['refresh'] = str(refresh)
    response = Response(data)
    if web:
        _set_refresh_cookie(response, str(refresh))
    return response


def _complete_login(request, user):
    user.reset_failures()
    user.last_login = timezone.now()
    user.save(update_fields=['last_login'])
    _log_login(request, user, user.username, True)
    audit.record(action='login', entity_type='user', entity_id=user.pk, actor=user, request=request,
                 description=f'{user.username} signed in')
    return _token_response(request, user)


def _fail(request, user, username, reason):
    _log_login(request, user, username, False, reason)
    audit.record(action='login_failed', entity_type='user', entity_id=user.pk if user else '', actor=user,
                 request=request, status='failure', description=f'Failed sign-in for {username[:60]} ({reason})')


def verify_totp(user, code):
    """Verify a 6-digit TOTP with +-1 step tolerance, rejecting replays."""
    try:
        secret = decrypt(user.mfa_secret)
    except Exception:
        return False
    code = (code or '').strip()
    totp = pyotp.TOTP(secret)
    current = int(time.time() // 30)
    for offset in (-1, 0, 1):
        step = current + offset
        if hmac.compare_digest(totp.at(step * 30), code) and step > user.mfa_last_step:
            user.mfa_last_step = step
            user.save(update_fields=['mfa_last_step'])
            return True
    return False


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'login'

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        username = s.validated_data['username'].strip()
        password = s.validated_data['password']
        user = User.objects.filter(username__iexact=username).first()
        if user is None:
            User().check_password(password)  # keep timing similar for unknown usernames
            _fail(request, None, username, 'unknown_user')
            raise Unauthorized(GENERIC_FAIL)
        if user.is_locked():
            _fail(request, user, username, 'locked')
            raise AccountLocked()
        authed = authenticate(request=request, username=user.username, password=password)
        if authed is None:
            user.register_failure()
            _fail(request, user, username, 'bad_password_or_inactive')
            if user.is_locked():
                raise AccountLocked()
            raise Unauthorized(GENERIC_FAIL)
        if authed.mfa_enabled:
            _log_login(request, authed, username, False, 'mfa_required')
            token = signing.dumps({'uid': authed.pk}, salt=MFA_SALT)
            return Response({'mfa_required': True, 'mfa_token': token})
        return _complete_login(request, authed)


class MFAVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'mfa'

    def post(self, request):
        try:
            payload = signing.loads(str(request.data.get('mfa_token', '')), salt=MFA_SALT, max_age=MFA_TOKEN_MAX_AGE)
        except signing.BadSignature:
            raise Unauthorized('MFA session expired. Sign in again.')
        user = User.objects.filter(pk=payload.get('uid'), is_active=True, mfa_enabled=True).first()
        if user is None:
            raise Unauthorized('MFA session expired. Sign in again.')
        if user.is_locked():
            raise AccountLocked()
        if not verify_totp(user, str(request.data.get('code', ''))):
            user.register_failure()
            _fail(request, user, user.username, 'bad_mfa_code')
            raise Unauthorized('Invalid verification code.')
        return _complete_login(request, user)


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'login'

    def post(self, request):
        web = _is_web(request)
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME) if web else request.data.get('refresh')
        if not raw:
            raise Unauthorized('Session expired. Please sign in again.')
        try:
            old = RefreshToken(raw)  # verifies signature, expiry and blacklist
        except TokenError:
            raise Unauthorized('Session expired. Please sign in again.')
        user = User.objects.filter(pk=old['user_id'], is_active=True).first()
        if user is None:
            raise Unauthorized('Session expired. Please sign in again.')
        try:
            old.blacklist()  # rotation: each refresh token works once
        except TokenError:
            raise Unauthorized('Session expired. Please sign in again.')
        return _token_response(request, user)


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw = request.COOKIES.get(settings.REFRESH_COOKIE_NAME) if _is_web(request) else request.data.get('refresh')
        if raw:
            try:
                tok = RefreshToken(raw)
                user = User.objects.filter(pk=tok['user_id']).first()
                tok.blacklist()
                if user:
                    audit.record(action='logout', entity_type='user', entity_id=user.pk, actor=user,
                                 request=request, description=f'{user.username} signed out')
            except TokenError:
                pass
        response = Response(status=204)
        _clear_refresh_cookie(response)
        return response


class MeView(APIView):
    required_cap = 'authenticated'

    def get(self, request):
        return Response(MeSerializer(request.user).data)


class MFASetupView(APIView):
    required_cap = 'authenticated'

    def post(self, request):
        user = request.user
        if user.mfa_enabled:
            raise ValidationError({'detail': 'MFA is already enabled.'})
        secret = pyotp.random_base32()
        user.mfa_pending_secret = encrypt(secret)
        user.save(update_fields=['mfa_pending_secret'])
        uri = pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name=settings.ORG_NAME)
        return Response({'secret': secret, 'otpauth_uri': uri})


class MFAEnableView(APIView):
    required_cap = 'authenticated'
    throttle_scope = 'mfa'

    def post(self, request):
        user = request.user
        if not user.mfa_pending_secret:
            raise ValidationError({'detail': 'Start MFA setup first.'})
        secret = decrypt(user.mfa_pending_secret)
        code = str(request.data.get('code', '')).strip()
        if not pyotp.TOTP(secret).verify(code, valid_window=1):
            raise ValidationError({'code': 'Invalid verification code.'})
        user.mfa_secret = user.mfa_pending_secret
        user.mfa_pending_secret = ''
        user.mfa_enabled = True
        user.mfa_last_step = int(time.time() // 30)
        user.save(update_fields=['mfa_secret', 'mfa_pending_secret', 'mfa_enabled', 'mfa_last_step'])
        audit.record(action='mfa_enabled', entity_type='user', entity_id=user.pk, request=request,
                     description='Multi-factor authentication enabled')
        return Response({'mfa_enabled': True})


class MFADisableView(APIView):
    required_cap = 'authenticated'
    throttle_scope = 'mfa'

    def post(self, request):
        user = request.user
        if not user.mfa_enabled:
            raise ValidationError({'detail': 'MFA is not enabled.'})
        if not user.check_password(str(request.data.get('password', ''))):
            raise ValidationError({'password': 'Incorrect password.'})
        if not verify_totp(user, str(request.data.get('code', ''))):
            raise ValidationError({'code': 'Invalid verification code.'})
        user.mfa_enabled = False
        user.mfa_secret = ''
        user.save(update_fields=['mfa_enabled', 'mfa_secret'])
        audit.record(action='mfa_disabled', entity_type='user', entity_id=user.pk, request=request,
                     description='Multi-factor authentication disabled')
        return Response({'mfa_enabled': False})


def _validate_new_password(user, password):
    try:
        validate_password(password, user)
    except DjangoValidationError as e:
        raise ValidationError({'new_password': list(e.messages)})


class ChangePasswordView(APIView):
    required_cap = 'authenticated'

    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(s.validated_data['old_password']):
            raise ValidationError({'old_password': 'Current password is incorrect.'})
        _validate_new_password(user, s.validated_data['new_password'])
        user.set_password(s.validated_data['new_password'])
        user.save(update_fields=['password'])
        revoke_all_sessions(user)
        audit.record(action='password_change', entity_type='user', entity_id=user.pk, request=request,
                     description='Password changed; all sessions revoked')
        return Response({'detail': 'Password changed. Please sign in again.'})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'password_reset'

    def post(self, request):
        s = PasswordResetRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=s.validated_data['email'], is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f'{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}'
            try:
                send_mail(f'{settings.ORG_NAME} password reset',
                          f'Use this link to reset your password (valid for 1 hour):\n\n{link}\n\n'
                          'If you did not request this, ignore this email.',
                          settings.DEFAULT_FROM_EMAIL, [user.email])
            except Exception:
                log.exception('Could not send password reset email')
            audit.record(action='password_reset_requested', entity_type='user', entity_id=user.pk, actor=user,
                         request=request, description='Password reset requested')
        # identical response whether or not the account exists (no enumeration)
        return Response({'detail': 'If that email belongs to an account, a reset link has been sent.'})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'password_reset'

    def post(self, request):
        s = PasswordResetConfirmSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(s.validated_data['uid'])))
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            raise ValidationError({'detail': 'This reset link is invalid or has expired.'})
        if not user.is_active or not default_token_generator.check_token(user, s.validated_data['token']):
            raise ValidationError({'detail': 'This reset link is invalid or has expired.'})
        _validate_new_password(user, s.validated_data['new_password'])
        user.set_password(s.validated_data['new_password'])
        user.save(update_fields=['password'])
        user.reset_failures()
        revoke_all_sessions(user)
        audit.record(action='password_reset', entity_type='user', entity_id=user.pk, actor=user, request=request,
                     description='Password reset completed')
        return Response({'detail': 'Password updated. You can now sign in.'})


class AdminViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                   mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Super Admin only. Accounts are deactivated, never deleted."""
    queryset = User.objects.all().order_by('username')
    serializer_class = AdminSerializer
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    required_cap = 'admins.manage'
    TRACKED = ('role', 'is_active', 'email', 'first_name', 'last_name', 'phone')

    def _snap(self, u):
        return {k: getattr(u, k) for k in self.TRACKED}

    @transaction.atomic
    def perform_create(self, serializer):
        user = serializer.save(created_by=self.request.user)
        audit.record(action='admin_create', entity_type='user', entity_id=user.pk, request=self.request,
                     description=f'Created administrator {user.username} ({user.get_role_display()})',
                     new=self._snap(user))

    @transaction.atomic
    def perform_update(self, serializer):
        inst = serializer.instance
        before = self._snap(inst)
        new_role = serializer.validated_data.get('role', inst.role)
        new_active = serializer.validated_data.get('is_active', inst.is_active)
        if inst.pk == self.request.user.pk and (new_role != inst.role or new_active != inst.is_active):
            raise ValidationError({'detail': 'You cannot change your own role or active status.'})
        if inst.role == Role.SUPER_ADMIN and (new_role != Role.SUPER_ADMIN or not new_active):
            others = User.objects.filter(role=Role.SUPER_ADMIN, is_active=True).exclude(pk=inst.pk)
            if not others.exists():
                raise ValidationError({'detail': 'At least one active Super Admin must remain.'})
        user = serializer.save()
        after = self._snap(user)
        changed_prev = {k: v for k, v in before.items() if after[k] != v}
        changed_new = {k: after[k] for k in changed_prev}
        if not user.is_active and before['is_active']:
            revoke_all_sessions(user)
        sensitive = {'role', 'is_active'} & set(changed_prev)
        audit.record(action='admin_permission_change' if sensitive else 'admin_update', entity_type='user',
                     entity_id=user.pk, request=self.request, description=f'Updated administrator {user.username}',
                     previous=changed_prev, new=changed_new, reason=str(self.request.data.get('reason', '')))

    @action(detail=True, methods=['post'], url_path='reset-mfa')
    @transaction.atomic
    def reset_mfa(self, request, pk=None):
        user = self.get_object()
        user.mfa_enabled = False
        user.mfa_secret = ''
        user.mfa_pending_secret = ''
        user.save(update_fields=['mfa_enabled', 'mfa_secret', 'mfa_pending_secret'])
        revoke_all_sessions(user)
        audit.record(action='admin_mfa_reset', entity_type='user', entity_id=user.pk, request=request,
                     description=f'MFA reset for {user.username}', reason=str(request.data.get('reason', '')))
        return Response(AdminSerializer(user).data)

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def unlock(self, request, pk=None):
        user = self.get_object()
        user.failed_login_count = 0
        user.locked_until = None
        user.save(update_fields=['failed_login_count', 'locked_until'])
        audit.record(action='admin_unlock', entity_type='user', entity_id=user.pk, request=request,
                     description=f'Unlocked {user.username}')
        return Response(AdminSerializer(user).data)
