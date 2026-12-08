import io

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib.pagesizes import A5
from reportlab.pdfgen import canvas
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit import services as audit
from apps.core.utils import apply_range, client_ip, d0
from apps.payments.serializers import ReasonSerializer, parse_idempotency_key

from . import services
from .filters import apply_donation_filters
from .models import Donation, Donor
from .serializers import DonationCreateSerializer, DonationSerializer, DonorSerializer

TRUNC = {'daily': TruncDay, 'weekly': TruncWeek, 'monthly': TruncMonth, 'yearly': TruncYear}


class DonorViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                   mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = DonorSerializer
    http_method_names = ['get', 'post', 'patch', 'head', 'options']
    action_caps = {'list': 'donations.view', 'retrieve': 'donations.view', 'summary': 'donations.view',
                   'create': 'donations.manage', 'partial_update': 'donations.manage'}

    def get_queryset(self):
        p = self.request.query_params
        qs = Donor.objects.filter(is_deleted=False)
        s = (p.get('search') or '').strip()
        if s:
            qs = qs.filter(Q(name__icontains=s) | Q(donor_id__iexact=s) | Q(mobile__startswith=s))
        return qs.order_by('name', 'id')

    @transaction.atomic
    def perform_create(self, serializer):
        d = serializer.save(created_by=self.request.user)
        audit.record(action='donor_create', entity_type='donor', entity_id=d.donor_id, request=self.request,
                     description=f'Created donor {d.donor_id} ({d.name})')

    @transaction.atomic
    def perform_update(self, serializer):
        fields = ['name', 'mobile', 'address', 'notes']
        before = {f: getattr(serializer.instance, f) for f in fields}
        d = serializer.save()
        after = {f: getattr(d, f) for f in fields}
        prev, new = audit.diff(before, after)
        if prev:
            audit.record(action='donor_update', entity_type='donor', entity_id=d.donor_id, request=self.request,
                         description=f'Updated donor {d.donor_id}', previous=prev, new=new,
                         reason=str(self.request.data.get('reason', '')))

    @action(detail=True, methods=['get'])
    def summary(self, request, pk=None):
        donor = self.get_object()
        p = request.query_params
        period = p.get('period', 'monthly')
        if period not in TRUNC:
            raise ValidationError({'period': 'Use daily, weekly, monthly or yearly.'})
        confirmed = apply_range(Donation.objects.filter(donor=donor, status='confirmed'), p, 'paid_at')
        by_method = list(confirmed.values('method').annotate(total=Sum('amount'), n=Count('id')))
        series = (confirmed.annotate(bucket=TRUNC[period]('paid_at')).values('bucket')
                  .annotate(total=Sum('amount'), n=Count('id')).order_by('-bucket')[:60])
        return Response({
            'donor': DonorSerializer(donor, context=self.get_serializer_context()).data,
            'range_total': sum((r['total'] for r in by_method), d0(None)),
            'breakdown': [{'method': r['method'], 'total': r['total'], 'count': r['n']} for r in by_method],
            'period': period,
            'by_period': [{'period': r['bucket'].date().isoformat(), 'total': r['total'], 'count': r['n']}
                          for r in series],
        })


class DonationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = DonationSerializer
    action_caps = {'list': 'donations.view', 'retrieve': 'donations.view', 'receipt': 'donations.view',
                   'create': 'donations.manage', 'reverse': 'donations.reverse'}

    def get_queryset(self):
        qs = Donation.objects.select_related('donor', 'recorded_by')
        return apply_donation_filters(qs, self.request.query_params).order_by('-paid_at', '-id')

    def create(self, request):
        s = DonationCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        d, created = services.record_donation(
            actor=request.user, donor_ref=v['donor_ref'], donor_name=v['donor_name'], donor_phone=v['donor_phone'],
            address=v['address'], amount=v['amount'], method=v['method'], reference=v['reference'],
            paid_at=v['paid_at'], purpose=v.get('purpose', ''), notes=v.get('notes', ''),
            idempotency_key=parse_idempotency_key(request), ip=client_ip(request))
        d = self.get_queryset().get(pk=d.pk)
        return Response(DonationSerializer(d, context=self.get_serializer_context()).data,
                        status=201 if created else 200)

    @action(detail=True, methods=['post'])
    def reverse(self, request, pk=None):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.reverse_donation(donation_id=int(pk), actor=request.user, reason=s.validated_data['reason'],
                                  ip=client_ip(request))
        return Response(DonationSerializer(self.get_queryset().get(pk=pk),
                                           context=self.get_serializer_context()).data)

    @action(detail=True, methods=['get'])
    def receipt(self, request, pk=None):
        """PDF receipt for one confirmed donation."""
        d = self.get_object()
        if d.status != Donation.Status.CONFIRMED:
            raise ValidationError({'detail': 'No receipt for a reversed donation.'})
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=A5)
        w, h = A5
        c.setFont('Helvetica-Bold', 18)
        c.drawString(40, h - 60, 'DONATION RECEIPT')
        c.setFont('Helvetica', 11)
        local = timezone.localtime(d.paid_at)
        rows = [('Receipt no.', d.txn_id), ('Donor', f'{d.donor.name} ({d.donor.donor_id})'),
                ('Amount', f'Rs {d.amount:,.2f}'), ('Method', d.get_method_display()),
                ('Reference', d.reference or '-'), ('Purpose', d.purpose or '-'),
                ('Date', local.strftime('%d-%m-%Y %H:%M')),
                ('Received by', d.recorded_by.get_full_name().strip() or d.recorded_by.username)]
        y = h - 110
        for k, v in rows:
            c.drawString(40, y, f'{k}:')
            c.drawString(150, y, str(v)[:60])
            y -= 22
        c.setFont('Helvetica-Oblique', 9)
        c.drawString(40, 40, 'System-generated receipt. Thank you for your generosity.')
        c.showPage()
        c.save()
        resp = HttpResponse(buf.getvalue(), content_type='application/pdf')
        resp['Content-Disposition'] = f'attachment; filename="receipt-{d.txn_id}.pdf"'
        return resp
