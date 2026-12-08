"""Generate a realistic large dataset to measure list/search/report performance before go-live.

    DJANGO_DEBUG=true python manage.py seed_load_test --members 500000 --payments 2000000 --i-know

Refuses to run unless DEBUG is on and --i-know is passed. Bulk-inserts directly (bypassing the service
layer for speed) and keeps denormalised totals consistent, so `verify_totals` should still pass.
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.models import Count, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.core.models import Sequence
from apps.members.models import Member
from apps.payments.models import Payment

FIRST = ['Asha', 'Ravi', 'Lakshmi', 'Suresh', 'Meena', 'Kiran', 'Anil', 'Geeta', 'Mohan', 'Sita', 'Ramesh', 'Padma']
LAST = ['Kumar', 'Devi', 'Rao', 'Reddy', 'Sharma', 'Naidu', 'Patel', 'Singh', 'Bai', 'Yadav']


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument('--members', type=int, default=100000)
        parser.add_argument('--payments', type=int, default=500000)
        parser.add_argument('--i-know', action='store_true')

    def handle(self, *a, **o):
        if not (settings.DEBUG and o['i_know']):
            raise CommandError('Refusing: needs DJANGO_DEBUG=true and --i-know. Never run against production.')
        admin = User.objects.filter(role='super_admin').first()
        if admin is None:
            raise CommandError('Create a super admin first (createsuperuser).')
        n_m, n_p = o['members'], o['payments']
        first = Sequence.reserve('member', count=n_m, start=10000)
        rnd = random.Random(7)
        for start in range(0, n_m, 5000):
            Member.objects.bulk_create([
                Member(member_id=f'MEM-{first + i}', name=f'{rnd.choice(FIRST)} {rnd.choice(LAST)}',
                       mobile=str(rnd.randint(6_000_000_000, 9_999_999_999)), created_by=admin)
                for i in range(start, min(start + 5000, n_m))], batch_size=5000)
            self.stdout.write(f'members {min(start + 5000, n_m)}/{n_m}')
        ids = list(Member.objects.order_by('-id').values_list('id', flat=True)[:n_m])
        now = timezone.now()
        for start in range(0, n_p, 5000):
            batch = []
            for i in range(start, min(start + 5000, n_p)):
                batch.append(Payment(
                    txn_id=f'PAY-LOAD-{i:09d}', member_id=rnd.choice(ids), amount=Decimal(rnd.randint(50, 5000)),
                    method=rnd.choice(['cash', 'upi']), paid_at=now - timedelta(minutes=rnd.randint(0, 525600)),
                    recorded_by=admin))
            Payment.objects.bulk_create(batch, batch_size=5000)
            self.stdout.write(f'payments {min(start + 5000, n_p)}/{n_p}')
        agg = {r['member_id']: r for r in Payment.objects.filter(txn_id__startswith='PAY-LOAD-')
               .values('member_id').annotate(t=Sum('amount'), n=Count('id'))}
        for mid, r in agg.items():
            Member.objects.filter(pk=mid).update(total_contribution=r['t'], txn_count=r['n'])
        with connection.cursor() as cur:
            if connection.vendor == 'postgresql':
                cur.execute('ANALYZE')
        self.stdout.write(self.style.SUCCESS('Done. Now time /api/members/?search=..., /api/reports/summary/ etc.'))
