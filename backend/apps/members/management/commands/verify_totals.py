from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, Sum

from apps.donations.models import Donor
from apps.members.models import Member
from apps.payments.models import Payment


class Command(BaseCommand):
    help = ('Recompute every member/donor total from confirmed transactions and report mismatches '
            'against the stored totals. Read-only; run daily and after any incident.')

    def handle(self, *args, **opts):
        bad = []
        real = {r['member_id']: r for r in Payment.objects.filter(status='confirmed').values('member_id')
                .annotate(t=Sum('amount'), n=Count('id'))}
        for m in Member.objects.all().only('id', 'member_id', 'total_contribution', 'txn_count').iterator(2000):
            r = real.get(m.id, {'t': 0, 'n': 0})
            if m.total_contribution != r['t'] or m.txn_count != r['n']:
                bad.append(f'{m.member_id}: stored {m.total_contribution}/{m.txn_count} actual {r["t"]}/{r["n"]}')
        from apps.donations.models import Donation
        real_d = {r['donor_id']: r for r in Donation.objects.filter(status='confirmed').values('donor_id')
                  .annotate(t=Sum('amount'), n=Count('id'))}
        for d in Donor.objects.all().only('id', 'donor_id', 'total_donated', 'donation_count').iterator(2000):
            r = real_d.get(d.id, {'t': 0, 'n': 0})
            if d.total_donated != r['t'] or d.donation_count != r['n']:
                bad.append(f'{d.donor_id}: stored {d.total_donated}/{d.donation_count} actual {r["t"]}/{r["n"]}')
        if bad:
            raise CommandError('TOTAL MISMATCHES FOUND:\n' + '\n'.join(bad[:200]))
        self.stdout.write(self.style.SUCCESS('All member and donor totals match their transactions.'))
