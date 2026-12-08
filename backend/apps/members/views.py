import re

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.audit import services as audit
from apps.core.utils import apply_range, d0, mask_phone
from apps.payments.filters import apply_payment_filters
from apps.payments.models import Payment
from apps.payments.serializers import PaymentSerializer

from .importer import import_members as run_import
from .models import Member
from .serializers import AUDIT_FIELDS, MemberSerializer

ORDERING = {'name', 'member_id', 'total_contribution', 'registered_on', 'created_at', 'last_payment_at', 'txn_count'}
TRUNC = {'daily': TruncDay, 'weekly': TruncWeek, 'monthly': TruncMonth, 'yearly': TruncYear}
CODE_RE = re.compile(r'^(mem-)?\d{3,}$', re.I)


def apply_member_search(qs, q):
    q = (q or '').strip()
    if not q:
        return qs
    if CODE_RE.match(q):
        digits = re.sub(r'\D', '', q)
        return qs.filter(Q(member_id__iexact=f'MEM-{digits}') | Q(mobile__startswith=digits))
    if q.lower().startswith('mem-'):
        return qs.filter(member_id__istartswith=q)
    return qs.filter(Q(name__icontains=q))


class MemberViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                    mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """No DELETE route: members are deactivated (status=inactive), never removed."""
    serializer_class = MemberSerializer
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    action_caps = {
        'list': 'members.view', 'retrieve': 'members.view', 'payments': 'payments.view',
        'summary': 'members.view', 'create': 'members.manage', 'partial_update': 'members.manage',
        'import_members': 'members.manage',
    }

    def get_queryset(self):
        p = self.request.query_params
        qs = Member.objects.filter(is_deleted=False)
        if p.get('status') in Member.Status.values:
            qs = qs.filter(status=p['status'])
        if p.get('activity') == 'active':
            qs = qs.filter(txn_count__gt=0)
        elif p.get('activity') == 'none':
            qs = qs.filter(txn_count=0)
        qs = apply_member_search(qs, p.get('search'))
        order = p.get('ordering', 'name')
        if order.lstrip('-') in ORDERING:
            return qs.order_by(order, 'id')
        return qs.order_by('name', 'id')

    @transaction.atomic
    def perform_create(self, serializer):
        m = serializer.save(created_by=self.request.user)
        audit.record(action='member_create', entity_type='member', entity_id=m.member_id, request=self.request,
                     description=f'Created member {m.member_id} ({m.name})',
                     new=audit.snapshot(m, AUDIT_FIELDS))

    @transaction.atomic
    def perform_update(self, serializer):
        before = audit.snapshot(serializer.instance, AUDIT_FIELDS)
        m = serializer.save()
        prev, new = audit.diff(before, audit.snapshot(m, AUDIT_FIELDS))
        if prev:
            audit.record(action='member_update', entity_type='member', entity_id=m.member_id, request=self.request,
                         description=f'Updated member {m.member_id}', previous=prev, new=new,
                         reason=str(self.request.data.get('reason', '')))

    @action(detail=True, methods=['get'])
    def payments(self, request, pk=None):
        member = self.get_object()
        qs = apply_payment_filters(Payment.objects.filter(member=member).select_related('member', 'recorded_by',
                                                                                         'reversal'),
                                   request.query_params).order_by('-paid_at', '-id')
        page = self.paginate_queryset(qs)
        ser = PaymentSerializer(page, many=True, context=self.get_serializer_context())
        return self.get_paginated_response(ser.data)

    @action(detail=True, methods=['get'])
    def summary(self, request, pk=None):
        """Every figure here is computed by the database from confirmed transactions."""
        member = self.get_object()
        p = request.query_params
        confirmed = Payment.objects.filter(member=member, status=Payment.Status.CONFIRMED)
        ranged = apply_range(confirmed, p, 'paid_at')
        by_method = {r['method']: r for r in ranged.values('method').annotate(total=Sum('amount'), n=Count('id'))}
        period = p.get('period', 'monthly')
        if period not in TRUNC:
            raise ValidationError({'period': 'Use daily, weekly, monthly or yearly.'})
        series = (ranged.annotate(bucket=TRUNC[period]('paid_at')).values('bucket')
                  .annotate(total=Sum('amount'), n=Count('id')).order_by('-bucket')[:60])
        latest = confirmed.select_related('member', 'recorded_by').order_by('-paid_at', '-id').first()
        range_total = sum((r['total'] for r in by_method.values()), d0(None))
        return Response({
            'member': MemberSerializer(member, context=self.get_serializer_context()).data,
            'all_time': {
                'total_contribution': member.total_contribution, 'txn_count': member.txn_count,
                'target_amount': member.target_amount, 'remaining_balance': member.remaining_balance,
                'overpaid_amount': member.overpaid_amount,
            },
            'range': {
                'total': range_total, 'txn_count': sum(r['n'] for r in by_method.values()),
                'cash_total': d0(by_method.get('cash', {}).get('total')),
                'upi_total': d0(by_method.get('upi', {}).get('total')),
            },
            'breakdown': [{'method': m, 'total': r['total'], 'count': r['n']} for m, r in by_method.items()],
            'period': period,
            'by_period': [{'period': r['bucket'].date().isoformat(), 'total': r['total'], 'count': r['n']}
                          for r in series],
            'latest_payment': PaymentSerializer(latest, context=self.get_serializer_context()).data if latest else None,
        })

    @action(detail=False, methods=['post'], url_path='import', parser_classes=[MultiPartParser, FormParser, JSONParser])
    def import_members(self, request):
        upload = request.FILES.get('file')
        if upload is None:
            raise ValidationError({'file': 'Attach a .csv or .xlsx file.'})
        count = run_import(upload, request, allow_duplicates=str(request.data.get('allow_duplicates')) == 'true')
        return Response({'imported': count}, status=201)


__all__ = ['MemberViewSet', 'apply_member_search', 'mask_phone']
