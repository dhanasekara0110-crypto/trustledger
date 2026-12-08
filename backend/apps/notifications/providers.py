import logging
import uuid

import requests
from django.conf import settings

log = logging.getLogger(__name__)


class SmsProvider:
    def send(self, phone, message, variables):  # returns provider reference
        raise NotImplementedError


class ConsoleProvider(SmsProvider):
    """Development only: logs the message; nothing leaves the server."""

    def send(self, phone, message, variables):
        log.info('SMS (console) to %s: %s', phone[-4:].rjust(10, 'X'), message)
        return f'console-{uuid.uuid4().hex[:12]}'


class Msg91Provider(SmsProvider):
    """MSG91 Flow API (DLT template). NOTE: not exercised against the live API in this repo's tests.
    Delivery receipts need MSG91's webhook, which is not implemented, so status stops at 'sent'."""
    URL = 'https://control.msg91.com/api/v5/flow/'

    def send(self, phone, message, variables):
        if not (settings.MSG91_AUTH_KEY and settings.MSG91_TEMPLATE_ID):
            raise RuntimeError('MSG91_AUTH_KEY / MSG91_TEMPLATE_ID are not configured.')
        body = {'template_id': settings.MSG91_TEMPLATE_ID, 'short_url': '0',
                'recipients': [{'mobiles': f'91{phone}', **{k: str(v) for k, v in variables.items()}}]}
        r = requests.post(self.URL, json=body, timeout=15,
                          headers={'authkey': settings.MSG91_AUTH_KEY, 'accept': 'application/json'})
        r.raise_for_status()
        data = r.json()
        if data.get('type') != 'success':
            raise RuntimeError(f'MSG91 rejected the request: {str(data)[:200]}')
        return str(data.get('message', ''))[:120]


def get_provider():
    return {'console': ConsoleProvider, 'msg91': Msg91Provider}.get(settings.SMS_PROVIDER, lambda: None)()


def sms_enabled():
    return settings.SMS_PROVIDER in ('console', 'msg91')
