import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Notification
from .providers import sms_enabled

log = logging.getLogger(__name__)


def _money(v):
    return f'{v:,.2f}'.rstrip('0').rstrip('.') if v == int(v) else f'{v:,.2f}'


def dispatch(pk):
    """Hand the notification to Celery. Never raises: a broker outage leaves it 'pending' and the
    beat task `retry_pending_notifications` picks it up later."""
    from .tasks import send_sms_task
    try:
        send_sms_task.delay(pk)
    except Exception:
        log.exception('Could not enqueue SMS %s; it stays pending for the retry sweep', pk)


def queue_sms(*, kind, phone, message, variables, dedupe_key, member=None, donor=None, consent=True):
    """Create the notification row inside the caller's DB transaction and enqueue it only after that
    transaction COMMITS. A failure here or later can never undo the financial record."""
    if not phone:
        return None
    skip = ''
    if not consent:
        skip = 'Recipient has not consented to SMS.'
    elif not sms_enabled():
        skip = 'SMS provider is disabled.'
    n, created = Notification.objects.get_or_create(
        dedupe_key=dedupe_key,
        defaults=dict(kind=kind, recipient_phone=phone, message=message, template_vars=variables,
                      member=member, donor=donor,
                      status=Notification.Status.SKIPPED if skip else Notification.Status.PENDING,
                      last_error=skip))
    if created and not skip:
        transaction.on_commit(lambda: dispatch(n.pk))
    return n


def payment_message(kind, member, payment, total, old_amount=None):
    org = settings.ORG_NAME
    date = timezone.localtime(payment.paid_at).strftime('%d-%m-%Y')
    if kind == Notification.Kind.PAYMENT_RECORDED:
        text = (f'Hello {member.name}, your contribution of Rs {_money(payment.amount)} has been recorded on {date}. '
                f'Your total contribution is Rs {_money(total)}. Thank you. {org}')
    elif kind == Notification.Kind.PAYMENT_REVERSED:
        text = (f'Hello {member.name}, a payment of Rs {_money(payment.amount)} recorded on {date} has been reversed. '
                f'Your total contribution is Rs {_money(total)}. {org}')
    else:
        text = (f'Hello {member.name}, your payment of Rs {_money(old_amount)} on {date} was corrected to '
                f'Rs {_money(payment.amount)}. Your total contribution is Rs {_money(total)}. {org}')
    variables = {'name': member.name, 'amount': _money(payment.amount), 'date': date, 'total': _money(total), 'org': org}
    return text, variables


def notify_payment(kind, member, payment, old_amount=None):
    text, variables = payment_message(kind, member, payment, member.total_contribution, old_amount)
    return queue_sms(kind=kind, phone=member.mobile, message=text, variables=variables, member=member,
                     consent=member.sms_consent, dedupe_key=f'payment:{payment.pk}:{kind}')


def notify_donation_receipt(donor, donation):
    if not settings.SMS_DONATION_RECEIPTS:
        return None
    org = settings.ORG_NAME
    date = timezone.localtime(donation.paid_at).strftime('%d-%m-%Y')
    text = (f'Hello {donor.name}, we received your donation of Rs {_money(donation.amount)} on {date}. '
            f'Receipt {donation.txn_id}. Thank you. {org}')
    variables = {'name': donor.name, 'amount': _money(donation.amount), 'date': date, 'total': '', 'org': org}
    return queue_sms(kind=Notification.Kind.DONATION_RECEIPT, phone=donor.mobile, message=text, variables=variables,
                     donor=donor, dedupe_key=f'donation:{donation.pk}:receipt')
