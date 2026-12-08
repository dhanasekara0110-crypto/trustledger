from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.utils import client_ip

from . import services
from .filters import apply_payment_filters
from .models import Payment
from .serializers import (CorrectionSerializer, PaymentCreateSerializer, PaymentSerializer, ReasonSerializer,
                          parse_idempotency_key)

ORDERING = {'paid_at', 'amount', 'created_at', 'txn_id'}


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """No update or delete routes exist for payments."""
    serializer_class = PaymentSerializer
    action_caps = {
        'list': 'payments.view', 'retrieve': 'payments.view', 'create': 'payments.record',
        'reverse': 'payments.reverse', 'correct': 'payments.reverse',
    }

    def get_queryset(self):
        qs = Payment.objects.select_related('member', 'recorded_by', 'reversal')
        qs = apply_payment_filters(qs, self.request.query_params)
        order = self.request.query_params.get('ordering', '-paid_at')
        if order.lstrip('-') in ORDERING:
            return qs.order_by(order, '-id')
        return qs.order_by('-paid_at', '-id')

    def create(self, request):
        s = PaymentCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        payment, created = services.record_payment(
            actor=request.user, member_ref=v['member_ref'], amount=v['amount'], method=v['method'],
            reference=v['reference'], paid_at=v['paid_at'], notes=v['notes'],
            idempotency_key=parse_idempotency_key(request), confirm_duplicate=v['confirm_duplicate'],
            ip=client_ip(request))
        payment = self.get_queryset().get(pk=payment.pk)
        return Response(PaymentSerializer(payment, context=self.get_serializer_context()).data,
                        status=201 if created else 200)

    @action(detail=True, methods=['post'])
    def reverse(self, request, pk=None):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.reverse_payment(payment_id=int(pk), actor=request.user, reason=s.validated_data['reason'],
                                 ip=client_ip(request))
        return Response(PaymentSerializer(self.get_queryset().get(pk=pk), context=self.get_serializer_context()).data)

    @action(detail=True, methods=['post'])
    def correct(self, request, pk=None):
        s = CorrectionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        new = services.correct_payment(
            payment_id=int(pk), actor=request.user, reason=v['reason'], amount=v['amount'], method=v['method'],
            reference=v['reference'], paid_at=v['paid_at'], notes=v['notes'],
            idempotency_key=parse_idempotency_key(request), ip=client_ip(request))
        return Response(PaymentSerializer(self.get_queryset().get(pk=new.pk),
                                          context=self.get_serializer_context()).data, status=201)
