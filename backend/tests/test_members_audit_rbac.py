import io

from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit.models import AuditLog
from apps.core.immutability import ImmutableRecordError
from apps.members.models import Member

from .helpers import Base


class MemberTests(Base):
    def setUp(self):
        self.c = self.client_for('records_manager')

    def create(self, **kw):
        body = {'name': 'Ravi Kumar', 'phone': '98765 43210', **kw}
        return self.c.post('/api/members/', body, format='json')

    def test_ids_are_generated_unique_and_sequential(self):
        a, b = self.create(), self.create(name='Second Person')
        self.assertEqual((a.status_code, b.status_code), (201, 201))
        self.assertEqual(a.data['member_id'], 'MEM-10001')
        self.assertEqual(b.data['member_id'], 'MEM-10002')
        self.assertEqual(a.data['phone'], '9876543210')  # normalised

    def test_client_cannot_choose_or_change_member_id(self):
        a = self.create(member_id='MEM-55555')
        self.assertEqual(a.data['member_id'], 'MEM-10001')
        r = self.c.patch(f'/api/members/{a.data["id"]}/', {'member_id': 'MEM-77777', 'name': 'Renamed Person'},
                         format='json')
        self.assertEqual(r.data['member_id'], 'MEM-10001')
        self.assertEqual(self.c.delete(f'/api/members/{a.data["id"]}/').status_code, 405)

    def test_validation(self):
        self.assertEqual(self.create(phone='12345').status_code, 400)
        self.assertEqual(self.create(name='A').status_code, 400)
        self.assertEqual(self.create(target_amount='-5').status_code, 400)

    def test_search_by_id_name_and_mobile_and_filters(self):
        self.create()
        self.create(name='Lakshmi Bai', phone='9123456780')
        s = lambda q: self.c.get('/api/members/', {'search': q}).data['count']  # noqa: E731
        self.assertEqual(s('MEM-10002'), 1)
        self.assertEqual(s('10002'), 1)
        self.assertEqual(s('laksh'), 1)
        self.assertEqual(s('91234'), 1)
        self.assertEqual(s('nobody'), 0)
        Member.objects.filter(member_id='MEM-10001').update(status='inactive')
        self.assertEqual(self.c.get('/api/members/', {'status': 'inactive'}).data['count'], 1)
        self.assertEqual(self.c.get('/api/members/', {'activity': 'none'}).data['count'], 2)

    def test_update_is_audited_with_previous_and_new_values(self):
        a = self.create().data
        self.c.patch(f'/api/members/{a["id"]}/', {'name': 'Ravi K Sharma', 'reason': 'Spelling fix'}, format='json')
        log = AuditLog.objects.filter(action='member_update').get()
        self.assertEqual(log.previous_values, {'name': 'Ravi Kumar'})
        self.assertEqual(log.new_values, {'name': 'Ravi K Sharma'})
        self.assertEqual(log.reason, 'Spelling fix')
        self.assertTrue(AuditLog.objects.filter(action='member_create').exists())

    def test_member_update_does_not_clobber_totals(self):
        pm = self.client_for('payment_manager')
        a = self.create().data
        m = Member.objects.get(pk=a['id'])
        self.pay(pm, m, '400')
        self.c.patch(f'/api/members/{a["id"]}/', {'address': 'New street'}, format='json')
        m.refresh_from_db()
        self.assertEqual(str(m.total_contribution), '400.00')

    def test_summary_is_computed_server_side(self):
        pm = self.client_for('payment_manager')
        m = Member.objects.get(pk=self.create().data['id'])
        self.pay(pm, m, '500', 'cash')
        self.pay(pm, m, '2000', 'upi')
        s = self.c.get(f'/api/members/{m.pk}/summary/').data
        self.assertEqual(s['all_time']['total_contribution'], '2500.00')
        self.assertEqual(s['range']['cash_total'], '500.00')
        self.assertEqual(s['range']['upi_total'], '2000.00')
        self.assertEqual(s['latest_payment']['amount'], '2000.00')


class ImportTests(Base):
    def setUp(self):
        self.c = self.client_for('records_manager')

    def upload(self, text, name='m.csv'):
        return self.c.post('/api/members/import/', {'file': SimpleUploadedFile(name, text.encode())}, format='multipart')

    def test_valid_csv_imports_with_sequential_ids(self):
        r = self.upload('name,mobile,target\nAsha Rao,9876543210,1000\nBala Shah,9123456780,\n')
        self.assertEqual((r.status_code, r.data['imported']), (201, 2))
        self.assertEqual(list(Member.objects.order_by('id').values_list('member_id', flat=True)),
                         ['MEM-10001', 'MEM-10002'])

    def test_any_bad_row_rejects_whole_file(self):
        r = self.upload('name,mobile\nGood Person,9876543210\nBad Person,123\n')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data['errors'][0]['row'], 3)
        self.assertEqual(Member.objects.count(), 0)


class RbacTests(Base):
    def test_viewer_is_read_only_and_sees_masked_phone(self):
        admin = self.client_for('administrator')
        m = self.member(creator=admin.user)
        v = self.client_for('viewer')
        self.assertEqual(v.get('/api/members/').status_code, 200)
        self.assertEqual(v.get(f'/api/members/{m.pk}/').data['phone'], 'XXXXXX3210')
        self.assertEqual(v.post('/api/members/', {'name': 'X Y', 'phone': '9876543210'}, format='json').status_code, 403)
        self.assertEqual(self.pay(v, m, '10').status_code, 403)
        self.assertEqual(v.get('/api/audit-logs/').status_code, 403)
        self.assertEqual(v.get('/api/reports/export/payments/').status_code, 403)

    def test_records_manager_cannot_record_payments_payment_manager_cannot_edit_members(self):
        rm, pm = self.client_for('records_manager'), self.client_for('payment_manager')
        m = self.member(creator=rm.user)
        self.assertEqual(self.pay(rm, m, '10').status_code, 403)
        self.assertEqual(self.pay(pm, m, '10').status_code, 201)
        self.assertEqual(pm.patch(f'/api/members/{m.pk}/', {'name': 'Hacked Name'}, format='json').status_code, 403)

    def test_only_super_admin_manages_admins_and_cannot_demote_last_one(self):
        sa = self.client_for('super_admin')
        self.assertEqual(self.client_for('administrator').get('/api/admins/').status_code, 403)
        r = sa.post('/api/admins/', {'username': 'newpm', 'email': 'n@x.in', 'role': 'payment_manager',
                                     'password': 'Str0ng-Pass-9917'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertNotIn('password', r.data)
        self.assertTrue(AuditLog.objects.filter(action='admin_create').exists())
        me = sa.patch(f'/api/admins/{sa.user.pk}/', {'role': 'viewer'}, format='json')
        self.assertEqual(me.status_code, 400)
        r2 = sa.patch(f'/api/admins/{r.data["id"]}/', {'role': 'viewer', 'reason': 'Reduced duties'}, format='json')
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(AuditLog.objects.filter(action='admin_permission_change').exists())


class AuditTrailTests(Base):
    def test_audit_api_is_read_only(self):
        sa = self.client_for('super_admin')
        AuditLog.objects.create(action='x')
        self.assertEqual(sa.get('/api/audit-logs/').status_code, 200)
        log_id = AuditLog.objects.first().pk
        for method in ('post', 'put', 'patch', 'delete'):
            self.assertEqual(getattr(sa, method)(f'/api/audit-logs/{log_id}/').status_code, 405, method)
        self.assertEqual(sa.post('/api/audit-logs/', {}, format='json').status_code, 405)

    def test_orm_cannot_alter_or_delete_audit_rows(self):
        a = AuditLog.objects.create(action='x', description='original')
        a.description = 'tampered'
        with self.assertRaises(ImmutableRecordError):
            a.save()
        with self.assertRaises(ImmutableRecordError):
            a.delete()
        with self.assertRaises(ImmutableRecordError):
            AuditLog.objects.all().delete()
        with self.assertRaises(ImmutableRecordError):
            AuditLog.objects.update(description='x')

    def test_filtering(self):
        sa = self.client_for('super_admin')
        AuditLog.objects.create(action='login', actor_name='A', description='signed in')
        AuditLog.objects.create(action='member_create', actor_name='B', description='made member')
        self.assertEqual(sa.get('/api/audit-logs/', {'action': 'login'}).data['count'], 1)
        self.assertEqual(sa.get('/api/audit-logs/', {'search': 'made'}).data['count'], 1)


class TotalsInvariantTests(Base):
    def test_verify_totals_passes_after_mixed_operations_and_detects_corruption(self):
        c = self.client_for('payment_manager')
        ms = [self.member(creator=c.user, name=f'Person {i}', mobile='9876543210') for i in range(3)]
        ids = []
        for i, m in enumerate(ms):
            for amt in (10 + i, 20 + i, 35 + i):
                ids.append(self.pay(c, m, amt).data['id'])
        c.post(f'/api/payments/{ids[1]}/reverse/', {'reason': 'wrong member'}, format='json')
        c.post(f'/api/payments/{ids[4]}/correct/', {'amount': '99', 'method': 'cash', 'reason': 'fix amount'},
               format='json')
        call_command('verify_totals', stdout=io.StringIO())
        Member.objects.filter(pk=ms[0].pk).update(total_contribution=1)  # simulate corruption
        with self.assertRaises(CommandError):
            call_command('verify_totals', stdout=io.StringIO())
