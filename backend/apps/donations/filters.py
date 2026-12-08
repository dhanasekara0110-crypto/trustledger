from django.db.models import Q

from apps.core.utils import apply_range

from .models import Donation


def apply_donation_filters(qs, p):
    if p.get('donor'):
        d = p['donor'].strip()
        qs = qs.filter(donor_id=d) if d.isdigit() else qs.filter(donor__donor_id__iexact=d)
    if p.get('method') in Donation.Method.values:
        qs = qs.filter(method=p['method'])
    if p.get('status') in Donation.Status.values:
        qs = qs.filter(status=p['status'])
    if p.get('search'):
        s = p['search'].strip()
        qs = qs.filter(Q(donor__name__icontains=s) | Q(donor__donor_id__iexact=s) | Q(donor__mobile__startswith=s)
                       | Q(purpose__icontains=s) | Q(txn_id__iexact=s) | Q(reference__icontains=s))
    return apply_range(qs, p, 'paid_at')
