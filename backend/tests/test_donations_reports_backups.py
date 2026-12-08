from datetime import timedelta

from django.utils import timezone

from apps.audit.models import AuditLog
from apps.backups.models import BackupRecord
from apps.backups.services import status_payload
from apps.donations.models import Donation, Donor
from apps.members.models import Member
from apps.notifications.models import Notification
from apps.notifications.services import queue_sms

from .helpers import Base


class DonationTests(Base):
    def setUp(self):
        self.c = self.client_for('payment_manager')

    def donate(self, **kw):
        body = {'donor_name': 'Kamala Devi', 'donor_phone': '9988776655', 'amount': '1000', 'method': 'cash',
                'purpose': 'Temple repairs', **kw}
        return self.c.post('/api/donations/', body, format='json')

    def test_creates_donor_and_reuses_for_repeat_gifts(self):
        a, b = self.donate(), self.donate(amount='250.50')
        self.assertEqual((a.status_code, b.status_code), (201, 201), a.data)
        self.assertEqual(a.data['donor_code'], 'DON-10001')
        self.assertEqual(Donor.objects.count(), 1)
        d = Donor.objects.get()
        self.assertEqual(str(d.total_donated), '1250.50')
        self.assertEqual(d.donation_count, 2)
        self.assertEqual(a.data['donor_name'], 'Kamala Devi')
        self.assertEqual(a.data['purpose'], 'Temple repairs')

    def test_donations_never_touch_member_totals(self):
        m = self.member(creator=self.c.user)
        self.pay(self.c, m, '100')
        self.donate()
        m.refresh_from_db()
        self.assertEqual(str(m.total_contribution), '100.00')
        s = self.c.get('/api/reports/summary/').data
        self.assertEqual(s['total_payments'], '100.00')
        self.assertEqual(s['total_donations'], '1000.00')

    def test_validation_and_immutability(self):
        self.assertEqual(self.donate(amount='0').status_code, 400)
        self.assertEqual(self.donate(donor_phone='1').status_code, 400)
        d = Donation.objects.get(pk=self.donate().data['id'])
        self.assertEqual(self.c.delete(f'/api/donations/{d.pk}/').status_code, 405)
        self.assertEqual(self.c.patch(f'/api/donations/{d.pk}/', {}, format='json').status_code, 405)

    def test_reverse_requires_permission_and_reason(self):
        d = self.donate().data
        rm = self.client_for('records_manager')
        self.assertEqual(rm.get('/api/donations/').status_code, 403)
        admin = self.client_for('administrator')
        self.assertEqual(admin.post(f'/api/donations/{d["id"]}/reverse/', {'reason': 'x'}, format='json').status_code, 400)
        r = admin.post(f'/api/donations/{d["id"]}/reverse/', {'reason': 'Cheque bounced'}, format='json')
        self.assertEqual(r.data['status'], 'reversed')
        self.assertEqual(str(Donor.objects.get().total_donated), '0.00')
        self.assertTrue(AuditLog.objects.filter(action='donation_reverse', reason='Cheque bounced').exists())

    def test_receipt_pdf(self):
        d = self.donate().data
        r = self.c.get(f'/api/donations/{d["id"]}/receipt/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/pdf')
        self.assertTrue(r.content.startswith(b'%PDF'))

    def test_donor_masked_for_viewer(self):
        self.donate()
        v = self.client_for('viewer')
        self.assertEqual(v.get('/api/donations/').data['results'][0]['donor_phone'], 'XXXXXX6655')


class ReportTests(Base):
    def setUp(self):
        self.c = self.client_for('administrator')
        self.m = self.member(creator=self.c.user)

    def test_summary_totals_methods_and_buckets(self):
        self.pay(self.c, self.m, '500', 'cash')
        self.pay(self.c, self.m, '2000', 'upi')
        s = self.c.get('/api/reports/summary/').data
        self.assertEqual(s['total_payments'], '2500.00')
        self.assertEqual(s['payment_methods'], {'cash': '500.00', 'upi': '2000.00'})
        self.assertEqual(s['transaction_count'], 2)
        self.assertEqual(s['collection']['today']['payments'], '2500.00')
        self.assertEqual(s['total_members'], 1)
        self.assertEqual(len(s['monthly']), 1)

    def test_summary_cache_is_invalidated_by_new_payment(self):
        self.pay(self.c, self.m, '100')
        self.assertEqual(self.c.get('/api/reports/summary/').data['total_payments'], '100.00')
        with self.captureOnCommitCallbacks(execute=True):
            self.pay(self.c, self.m, '50')
        self.assertEqual(self.c.get('/api/reports/summary/').data['total_payments'], '150.00')

    def test_reversed_payments_are_excluded(self):
        p = self.pay(self.c, self.m, '100').data
        self.c.post(f'/api/payments/{p["id"]}/reverse/', {'reason': 'mistake'}, format='json')
        self.assertEqual(self.c.get('/api/reports/summary/').data['total_payments'], '0.00')

    def test_date_filters_and_presets(self):
        self.pay(self.c, self.m, '100')
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.pay(self.c, self.m, '30', date=yesterday)
        today = timezone.localdate().isoformat()
        self.assertEqual(self.c.get('/api/payments/', {'date_from': today, 'date_to': today}).data['count'], 1)
        self.assertEqual(self.c.get('/api/payments/', {'range': 'yesterday'}).data['count'], 1)
        self.assertEqual(self.c.get('/api/payments/', {'date_from': 'garbage'}).status_code, 400)

    def test_period_report_and_member_wise_pagination(self):
        self.pay(self.c, self.m, '100')
        r = self.c.get('/api/reports/daily/').data
        self.assertEqual(r['results'][0]['payments']['total'], '100.00')
        self.assertEqual(self.c.get('/api/reports/bogus/').status_code, 404)
        mw = self.c.get('/api/reports/member-wise/').data
        self.assertEqual((mw['count'], mw['results'][0]['total_paid']), (1, '100.00'))

    def test_exports_xlsx_csv_pdf_are_audited_and_permissioned(self):
        self.pay(self.c, self.m, '100')
        for fmt, magic in (('xlsx', b'PK'), ('pdf', b'%PDF')):
            r = self.c.get('/api/reports/export/payments/', {'file': fmt})
            self.assertEqual(r.status_code, 200, fmt)
            self.assertTrue(r.content.startswith(magic))
        csv = b''.join(self.c.get('/api/reports/export/payments/', {'file': 'csv'}).streaming_content).decode('utf-8-sig')
        self.assertIn('Transaction ID', csv)
        self.assertEqual(AuditLog.objects.filter(action='export').count(), 3)
        self.assertEqual(self.client_for('viewer').get('/api/reports/export/payments/').status_code, 403)

    def test_csv_export_neutralises_formula_injection(self):
        evil = self.member(creator=self.c.user, name='=HYPERLINK("http://evil")', mobile='9123456780')
        self.pay(self.c, evil, '5')
        body = b''.join(self.c.get('/api/reports/export/payments/', {'file': 'csv'}).streaming_content).decode('utf-8-sig')
        self.assertIn("'=HYPERLINK", body)
        self.assertNotIn(',=HYPERLINK', body)


class BackupStatusTests(Base):
    def test_never_claims_success_without_verified_backup(self):
        self.assertFalse(status_payload()['healthy'])
        BackupRecord.objects.create(status='failed', error='boom')
        BackupRecord.objects.create(status='completed', verified=False, finished_at=timezone.now())  # unverified
        s = status_payload()
        self.assertFalse(s['healthy'])
        self.assertIsNone(s['last_successful_backup'])
        self.assertEqual(len(s['recent_failures']), 1)

    def test_healthy_only_when_recent_verified(self):
        rec = BackupRecord.objects.create(status='completed', verified=True, size_bytes=10, finished_at=timezone.now())
        self.assertTrue(status_payload()['healthy'])
        BackupRecord.objects.filter(pk=rec.pk).update(finished_at=timezone.now() - timedelta(hours=48))
        self.assertFalse(status_payload()['healthy'])

    def test_endpoint_permission(self):
        self.assertEqual(self.client_for('viewer').get('/api/backups/status/').status_code, 403)
        self.assertEqual(self.client_for('administrator').get('/api/backups/status/').status_code, 200)


class NotificationDedupeTests(Base):
    def test_same_event_never_creates_two_messages(self):
        c = self.client_for('administrator')
        m = self.member(creator=c.user)
        kw = dict(kind='payment_recorded', phone=m.mobile, message='hi', variables={}, member=m, dedupe_key='k1')
        a, b = queue_sms(**kw), queue_sms(**kw)
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(Notification.objects.count(), 1)

    def test_list_and_retry_permissions(self):
        c = self.client_for('administrator')
        m = self.member(creator=c.user)
        n = Notification.objects.create(kind='payment_recorded', recipient_phone=m.mobile, message='x',
                                        dedupe_key='z', status='failed', member=m)
        self.assertEqual(c.get('/api/notifications/').data['count'], 1)
        self.assertEqual(self.client_for('payment_manager').post(f'/api/notifications/{n.pk}/retry/').status_code, 403)
        self.assertEqual(c.post(f'/api/notifications/{n.pk}/retry/').status_code, 200)

    def test_member_model_used(self):
        self.assertTrue(Member)  # keeps import used
