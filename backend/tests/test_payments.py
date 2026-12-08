import threading
from datetime import timedelta
from unittest import mock, skipUnless

from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.core.immutability import ImmutableRecordError
from apps.members.models import Member
from apps.notifications.models import Notification
from apps.payments.models import Payment, PaymentReversal

from .helpers import Base


class FlexiblePaymentTests(Base):
    def setUp(self):
        self.c = self.client_for('payment_manager')
        self.m = self.member(creator=self.c.user)

    def test_spec_example_total_is_4300(self):
        for amt, method in [('500', 'cash'), ('2000', 'upi'), ('300', 'cash'), ('1500', 'upi')]:
            r = self.pay(self.c, self.m, amt, method)
            self.assertEqual(r.status_code, 201, r.data)
        self.m.refresh_from_db()
        self.assertEqual(self.m.total_contribution, self.D('4300.00'))
        self.assertEqual(self.m.txn_count, 4)
        self.assertEqual(Payment.objects.filter(member=self.m).count(), 4)  # four independent records

    def test_response_carries_txn_id_day_month_year_and_recorder(self):
        r = self.pay(self.c, self.m, '250.50', reference='')
        self.assertTrue(r.data['txn_id'].startswith('PAY-'))
        for k in ('date', 'time', 'day', 'month', 'year', 'recorded_by', 'member_code'):
            self.assertIn(k, r.data)
        self.assertEqual(r.data['amount'], '250.50')

    def test_rejects_zero_negative_and_excess_decimals(self):
        for bad in ('0', '-5', '10.999', 'abc'):
            self.assertEqual(self.pay(self.c, self.m, bad).status_code, 400, bad)

    def test_rejects_future_date_and_inactive_member(self):
        tomorrow = (timezone.localdate() + timedelta(days=2)).isoformat()
        self.assertEqual(self.pay(self.c, self.m, '10', date=tomorrow).status_code, 400)
        Member.objects.filter(pk=self.m.pk).update(status='inactive')
        self.assertEqual(self.pay(self.c, self.m, '10').status_code, 400)

    def test_same_day_multiple_payments_with_duplicate_guard(self):
        self.assertEqual(self.pay(self.c, self.m, '100').status_code, 201)
        dup = self.pay(self.c, self.m, '100')
        self.assertEqual(dup.status_code, 409)
        self.assertEqual(dup.data['code'], 'duplicate_suspected')
        ok = self.pay(self.c, self.m, '100', confirm_duplicate=True)
        self.assertEqual(ok.status_code, 201)
        self.m.refresh_from_db()
        self.assertEqual(self.m.total_contribution, self.D('200.00'))

    def test_idempotency_key_prevents_double_posting(self):
        key = 'abcdef123456'
        a = self.c.post('/api/payments/', {'member': self.m.pk, 'amount': '75', 'method': 'cash'}, format='json',
                        HTTP_IDEMPOTENCY_KEY=key)
        b = self.c.post('/api/payments/', {'member': self.m.pk, 'amount': '75', 'method': 'cash'}, format='json',
                        HTTP_IDEMPOTENCY_KEY=key)
        self.assertEqual((a.status_code, b.status_code), (201, 200))
        self.assertEqual(a.data['id'], b.data['id'])
        self.m.refresh_from_db()
        self.assertEqual(self.m.total_contribution, self.D('75.00'))
        c = self.c.post('/api/payments/', {'member': self.m.pk, 'amount': '76', 'method': 'cash'}, format='json',
                        HTTP_IDEMPOTENCY_KEY=key)
        self.assertEqual(c.status_code, 409)

    def test_upi_reference_cannot_back_two_payments(self):
        self.assertEqual(self.pay(self.c, self.m, '10', 'upi', reference='UTR123').status_code, 201)
        self.assertEqual(self.pay(self.c, self.m, '20', 'upi', reference='utr123').status_code, 409)

    def test_member_lookup_by_member_id_code(self):
        r = self.c.post('/api/payments/', {'member_id': self.m.member_id, 'amount': '5', 'method': 'cash'},
                        format='json')
        self.assertEqual(r.status_code, 201)


class TargetBalanceTests(Base):
    def setUp(self):
        self.c = self.client_for('administrator')

    def balance(self, m):
        return self.c.get(f'/api/members/{m.pk}/').data

    def test_no_target_means_no_pending_balance(self):
        m = self.member(creator=self.c.user)
        self.pay(self.c, m, '300')
        d = self.balance(m)
        self.assertIsNone(d['remaining_balance'])
        self.assertIsNone(d['overpaid_amount'])
        self.assertEqual(d['total_paid'], '300.00')

    def test_target_remaining_and_overpayment(self):
        m = self.member(creator=self.c.user, target_amount=self.D('5000'))
        self.pay(self.c, m, '4300')
        self.assertEqual(self.balance(m)['remaining_balance'], '700.00')
        self.pay(self.c, m, '1000')
        d = self.balance(m)
        self.assertEqual(d['remaining_balance'], '0.00')  # never negative
        self.assertEqual(d['overpaid_amount'], '300.00')  # reported separately


class ReversalAndCorrectionTests(Base):
    def setUp(self):
        self.c = self.client_for('payment_manager')
        self.m = self.member(creator=self.c.user)

    def test_reverse_requires_reason_and_updates_total(self):
        p = self.pay(self.c, self.m, '1000').data
        self.assertEqual(self.c.post(f'/api/payments/{p["id"]}/reverse/', {}, format='json').status_code, 400)
        r = self.c.post(f'/api/payments/{p["id"]}/reverse/', {'reason': 'Entered in error'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['status'], 'reversed')
        self.m.refresh_from_db()
        self.assertEqual(self.m.total_contribution, self.D('0.00'))
        self.assertEqual(self.m.txn_count, 0)
        self.assertTrue(Payment.objects.filter(pk=p['id']).exists())  # never deleted
        self.assertEqual(PaymentReversal.objects.get(payment_id=p['id']).reason, 'Entered in error')

    def test_cannot_reverse_twice(self):
        p = self.pay(self.c, self.m, '1000').data
        self.c.post(f'/api/payments/{p["id"]}/reverse/', {'reason': 'first reversal'}, format='json')
        again = self.c.post(f'/api/payments/{p["id"]}/reverse/', {'reason': 'second reversal'}, format='json')
        self.assertEqual(again.status_code, 409)
        self.m.refresh_from_db()
        self.assertEqual(self.m.total_contribution, self.D('0.00'))

    def test_correction_replaces_amount_atomically(self):
        p = self.pay(self.c, self.m, '1000', 'upi', reference='UTR-ONE').data
        r = self.c.post(f'/api/payments/{p["id"]}/correct/',
                        {'amount': '1200', 'method': 'upi', 'reference': 'UTR-ONE', 'reason': 'Typo in amount'},
                        format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['corrects'], p['id'])
        self.m.refresh_from_db()
        self.assertEqual(self.m.total_contribution, self.D('1200.00'))
        self.assertEqual(self.m.txn_count, 1)
        self.assertEqual(Payment.objects.get(pk=p['id']).status, 'reversed')

    def test_reversal_and_correction_are_audited_with_reason(self):
        p = self.pay(self.c, self.m, '50').data
        self.c.post(f'/api/payments/{p["id"]}/reverse/', {'reason': 'Duplicate entry'}, format='json')
        log = AuditLog.objects.filter(action='payment_reverse').first()
        self.assertEqual(log.reason, 'Duplicate entry')
        self.assertEqual(log.previous_values['status'], 'confirmed')
        self.assertEqual(log.new_values['status'], 'reversed')
        self.assertTrue(AuditLog.objects.filter(action='payment_create').exists())


class ImmutabilityTests(Base):
    def setUp(self):
        self.c = self.client_for('super_admin')
        self.m = self.member(creator=self.c.user)
        self.p = Payment.objects.get(pk=self.pay(self.c, self.m, '100').data['id'])

    def test_no_edit_or_delete_routes(self):
        self.assertEqual(self.c.patch(f'/api/payments/{self.p.pk}/', {'amount': '1'}, format='json').status_code, 405)
        self.assertEqual(self.c.put(f'/api/payments/{self.p.pk}/', {'amount': '1'}, format='json').status_code, 405)
        self.assertEqual(self.c.delete(f'/api/payments/{self.p.pk}/').status_code, 405)

    def test_orm_blocks_edit_and_delete(self):
        self.p.amount = self.D('999')
        with self.assertRaises(ImmutableRecordError):
            self.p.save()
        with self.assertRaises(ImmutableRecordError):
            self.p.save(update_fields=['amount'])
        with self.assertRaises(ImmutableRecordError):
            self.p.delete()
        with self.assertRaises(ImmutableRecordError):
            Payment.objects.all().delete()
        with self.assertRaises(ImmutableRecordError):
            Payment.objects.update(amount=1)

    def test_member_id_is_protected(self):
        m = Member.objects.get(pk=self.m.pk)
        m.member_id = 'MEM-99999'
        with self.assertRaises(ImmutableRecordError):
            m.save()


class SmsAfterCommitTests(Base):
    def setUp(self):
        self.c = self.client_for('payment_manager')
        self.m = self.member(creator=self.c.user)

    def test_sms_is_sent_only_after_commit_with_expected_text(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.pay(self.c, self.m, '1000')
        n = Notification.objects.get()
        self.assertEqual(n.status, 'sent')
        self.assertIn('Rs 1,000', n.message)
        self.assertIn('total contribution is Rs 1,000', n.message)
        self.assertEqual(n.recipient_phone, '9876543210')

    def test_not_enqueued_before_commit(self):
        with self.captureOnCommitCallbacks(execute=False):
            self.pay(self.c, self.m, '10')
        self.assertEqual(Notification.objects.get().status, 'pending')

    def test_sms_failure_never_cancels_payment(self):
        with mock.patch('apps.notifications.providers.ConsoleProvider.send', side_effect=RuntimeError('gateway down')):
            with self.captureOnCommitCallbacks(execute=True):
                r = self.pay(self.c, self.m, '500')
        self.assertEqual(r.status_code, 201)
        self.m.refresh_from_db()
        self.assertEqual(self.m.total_contribution, self.D('500.00'))
        n = Notification.objects.get()
        self.assertIn(n.status, ('failed', 'pending'))
        self.assertIn('gateway down', n.last_error)

    def test_no_consent_means_skipped(self):
        Member.objects.filter(pk=self.m.pk).update(sms_consent=False)
        with self.captureOnCommitCallbacks(execute=True):
            self.pay(self.c, self.m, '10')
        self.assertEqual(Notification.objects.get().status, 'skipped')


@skipUnless(connection.vendor == 'postgresql', 'row-lock concurrency needs PostgreSQL')
class ConcurrentPaymentTests(TransactionTestCase):
    def test_parallel_payments_all_counted_exactly_once(self):
        from apps.accounts.models import User
        u = User.objects.create_user('pm', 'pm@x.in', 'Str0ng-Pass-9917', role='payment_manager')
        m = Member.objects.create(name='Race Member', mobile='9876543210', created_by=u)
        errors = []

        def worker(i):
            try:
                c = APIClient()
                c.force_authenticate(u)
                r = c.post('/api/payments/', {'member': m.pk, 'amount': str(10 + i), 'method': 'cash'}, format='json')
                assert r.status_code == 201, r.data
            except Exception as e:  # pragma: no cover
                errors.append(e)
            finally:
                connection.close()

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])
        m.refresh_from_db()
        self.assertEqual(m.txn_count, 20)
        self.assertEqual(m.total_contribution, sum(10 + i for i in range(20)))
