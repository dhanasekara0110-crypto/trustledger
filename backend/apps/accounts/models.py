from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import F
from django.utils import timezone

from apps.core.immutability import AppendOnlyModel

from .roles import Role, caps_for


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create(self, username, email, password, **extra):
        if not username:
            raise ValueError('Username is required')
        user = self.model(username=username, email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, username, email=None, password=None, **extra):
        extra.setdefault('role', Role.VIEWER)
        return self._create(username, email, password, **extra)

    def create_superuser(self, username, email=None, password=None, **extra):
        extra.setdefault('role', Role.SUPER_ADMIN)
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        return self._create(username, email, password, **extra)


class User(AbstractUser):
    """Individual administrator account. Accounts are deactivated, never deleted."""
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VIEWER)
    phone = models.CharField(max_length=15, blank=True)
    mfa_enabled = models.BooleanField(default=False)
    mfa_secret = models.CharField(max_length=255, blank=True)  # Fernet-encrypted
    mfa_pending_secret = models.CharField(max_length=255, blank=True)
    mfa_last_step = models.BigIntegerField(default=0)  # TOTP replay protection
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey('self', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')

    objects = UserManager()

    def has_cap(self, cap):
        return cap == 'authenticated' or cap in caps_for(self.role)

    def caps(self):
        return sorted(caps_for(self.role))

    def is_locked(self):
        return bool(self.locked_until and self.locked_until > timezone.now())

    def register_failure(self):
        type(self).objects.filter(pk=self.pk).update(failed_login_count=F('failed_login_count') + 1)
        self.refresh_from_db(fields=['failed_login_count'])
        if self.failed_login_count >= settings.LOGIN_MAX_FAILURES:
            self.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            self.save(update_fields=['locked_until'])

    def reset_failures(self):
        if self.failed_login_count or self.locked_until:
            self.failed_login_count = 0
            self.locked_until = None
            self.save(update_fields=['failed_login_count', 'locked_until'])


class LoginLog(AppendOnlyModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    username_attempted = models.CharField(max_length=150)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=300, blank=True)
    success = models.BooleanField()
    reason = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at', '-id']
