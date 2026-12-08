import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Notification
from .providers import get_provider

log = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=settings.SMS_MAX_ATTEMPTS, acks_late=True)
def send_sms_task(self, notification_id):
    """Send one SMS. Idempotent: a notification already sent/skipped/sending is never sent twice.
    Failures only affect this notification - never the payment that triggered it."""
    with transaction.atomic():
        n = Notification.objects.select_for_update().filter(pk=notification_id).first()
        if n is None or n.status not in (Notification.Status.PENDING, Notification.Status.FAILED):
            return
        n.status = Notification.Status.SENDING
        n.attempts += 1
        n.save(update_fields=['status', 'attempts', 'updated_at'])
    provider = get_provider()
    try:
        if provider is None:
            raise RuntimeError('SMS provider is disabled.')
        ref = provider.send(n.recipient_phone, n.message, n.template_vars)
    except Exception as exc:
        final = n.attempts >= settings.SMS_MAX_ATTEMPTS
        Notification.objects.filter(pk=n.pk).update(
            status=Notification.Status.FAILED if final else Notification.Status.PENDING, last_error=str(exc)[:500])
        if final:
            log.error('SMS %s permanently failed: %s', n.pk, exc)
            return
        raise self.retry(exc=exc, countdown=min(60 * 2 ** (n.attempts - 1), 3600))
    Notification.objects.filter(pk=n.pk).update(
        status=Notification.Status.SENT, provider_ref=ref, sent_at=timezone.now(), last_error='')


@shared_task
def retry_pending_notifications():
    """Beat sweep: re-enqueue notifications stuck pending (broker outage) or 'sending' (worker died)."""
    now = timezone.now()
    stale_pending = Notification.objects.filter(status=Notification.Status.PENDING,
                                                updated_at__lt=now - timedelta(minutes=2))
    stuck = Notification.objects.filter(status=Notification.Status.SENDING, updated_at__lt=now - timedelta(minutes=15))
    stuck.update(status=Notification.Status.PENDING)
    count = 0
    for pk in list(stale_pending.values_list('pk', flat=True)[:500]):
        send_sms_task.delay(pk)
        count += 1
    return count
