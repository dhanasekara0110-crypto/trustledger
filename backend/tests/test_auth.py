import re

import pyotp
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts.models import LoginLog, User
from apps.audit.models import AuditLog

from .helpers import PASSWORD, Base


class LoginTests(Base):
    def setUp(self):
        self.u = self.user('administrator', username='ravi')
        self.c = APIClient()

    def login(self, password=PASSWORD, web=False):
        extra = {'HTTP_X_TL_CLIENT': 'web'} if web else {}
        return self.c.post('/api/auth/token/', {'username': 'ravi', 'password': password}, format='json', **extra)

    def test_native_client_gets_refresh_in_body(self):
        r = self.login()
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.data)
        self.assertIn('refresh', r.data)
        self.assertEqual(r.data['user']['role_code'], 'administrator')
        self.assertIn('payments.record', r.data['user']['permissions'])

    def test_web_client_gets_httponly_cookie_and_no_refresh_in_body(self):
        r = self.login(web=True)
        self.assertNotIn('refresh', r.data)
        cookie = r.cookies['tl_refresh']
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['path'], '/api/auth/')

    def test_wrong_password_is_generic_401_and_logged(self):
        r = self.login('nope')
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.data['detail'], 'Invalid username or password.')
        self.assertTrue(LoginLog.objects.filter(success=False).exists())
        self.assertTrue(AuditLog.objects.filter(action='login_failed').exists())

    def test_unknown_user_same_message(self):
        r = self.c.post('/api/auth/token/', {'username': 'ghost', 'password': 'x'}, format='json')
        self.assertEqual((r.status_code, r.data['detail']), (401, 'Invalid username or password.'))

    def test_lockout_after_repeated_failures_even_with_right_password(self):
        for _ in range(5):
            self.login('bad')
        r = self.login()
        self.assertEqual(r.status_code, 423)

    def test_deactivated_admin_cannot_sign_in_or_use_token(self):
        access = self.login().data['access']
        User.objects.filter(pk=self.u.pk).update(is_active=False)
        self.assertEqual(self.login().status_code, 401)
        c = APIClient()
        c.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        self.assertEqual(c.get('/api/auth/me/').status_code, 401)

    def test_protected_endpoints_require_token(self):
        for url in ('/api/members/', '/api/payments/', '/api/reports/summary/', '/api/audit-logs/'):
            self.assertEqual(APIClient().get(url).status_code, 401, url)

    def test_refresh_rotates_and_old_token_is_dead(self):
        refresh = self.login().data['refresh']
        r1 = self.c.post('/api/auth/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(r1.status_code, 200)
        self.assertNotEqual(r1.data['refresh'], refresh)
        r2 = self.c.post('/api/auth/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(r2.status_code, 401)

    def test_web_refresh_reads_cookie_and_requires_web_header(self):
        self.login(web=True)  # cookie stored on the test client
        self.assertEqual(self.c.post('/api/auth/refresh/', {}, format='json').status_code, 401)
        ok = self.c.post('/api/auth/refresh/', {}, format='json', HTTP_X_TL_CLIENT='web')
        self.assertEqual(ok.status_code, 200)
        self.assertIn('access', ok.data)

    def test_logout_blacklists_refresh(self):
        refresh = self.login().data['refresh']
        self.assertEqual(self.c.post('/api/auth/logout/', {'refresh': refresh}, format='json').status_code, 204)
        self.assertEqual(self.c.post('/api/auth/refresh/', {'refresh': refresh}, format='json').status_code, 401)
        self.assertTrue(AuditLog.objects.filter(action='logout').exists())


class MfaTests(Base):
    def test_enable_then_login_requires_second_step(self):
        u = self.user('administrator', username='mira')
        c = APIClient()
        c.force_authenticate(u)
        secret = c.post('/api/auth/mfa/setup/').data['secret']
        self.assertEqual(c.post('/api/auth/mfa/enable/', {'code': '000000'}, format='json').status_code, 400)
        self.assertEqual(c.post('/api/auth/mfa/enable/', {'code': pyotp.TOTP(secret).now()}, format='json').status_code, 200)
        u.refresh_from_db()
        self.assertTrue(u.mfa_enabled)
        self.assertNotIn(secret, u.mfa_secret)  # stored encrypted

        anon = APIClient()
        r = anon.post('/api/auth/token/', {'username': 'mira', 'password': PASSWORD}, format='json')
        self.assertTrue(r.data['mfa_required'])
        self.assertNotIn('access', r.data)
        bad = anon.post('/api/auth/mfa/verify/', {'mfa_token': r.data['mfa_token'], 'code': '123456'}, format='json')
        self.assertEqual(bad.status_code, 401)
        # a code already consumed during enrolment cannot be replayed; use the next step's code
        import time
        code = pyotp.TOTP(secret).at(int(time.time()) + 30)
        ok = anon.post('/api/auth/mfa/verify/', {'mfa_token': r.data['mfa_token'], 'code': code}, format='json')
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertIn('access', ok.data)


class PasswordFlowTests(Base):
    def test_reset_flow_and_no_user_enumeration(self):
        u = self.user('viewer', username='sita')
        c = APIClient()
        a = c.post('/api/auth/password-reset/', {'email': u.email}, format='json')
        b = c.post('/api/auth/password-reset/', {'email': 'nobody@example.in'}, format='json')
        self.assertEqual(a.data, b.data)
        self.assertEqual(len(mail.outbox), 1)
        m = re.search(r'uid=([^&\s]+)&token=([^\s]+)', mail.outbox[0].body)
        r = c.post('/api/auth/password-reset/confirm/',
                   {'uid': m.group(1), 'token': m.group(2), 'new_password': 'Another-Str0ng-Pass-42'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        u.refresh_from_db()
        self.assertTrue(u.check_password('Another-Str0ng-Pass-42'))
        again = c.post('/api/auth/password-reset/confirm/',
                       {'uid': m.group(1), 'token': m.group(2), 'new_password': 'Yet-Another-Pass-77'}, format='json')
        self.assertEqual(again.status_code, 400)  # token is single-use

    def test_change_password_revokes_sessions(self):
        u = self.user('viewer', username='gita')
        c = APIClient()
        refresh = c.post('/api/auth/token/', {'username': 'gita', 'password': PASSWORD}, format='json').data['refresh']
        c.force_authenticate(u)
        r = c.post('/api/auth/change-password/', {'old_password': PASSWORD, 'new_password': 'Fresh-Str0ng-Pass-5'},
                   format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(APIClient().post('/api/auth/refresh/', {'refresh': refresh}, format='json').status_code, 401)
