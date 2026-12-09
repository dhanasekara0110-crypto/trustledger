from django.db.models import Count, Sum
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.utils import apply_range, client_ip, d0
from apps.payments.serializers import ReasonSerializer, parse_idempotency_key

from . import balance, services
from .filters import apply_expense_filters
from .models import Expense
from .serializers import ExpenseCreateSerializer, ExpenseSerializer


class ExpenseViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ExpenseSerializer
    action_caps = {'list': 'expenses.view', 'retrieve': 'expenses.view', 'summary': 'expenses.view',
                   'categories': 'expenses.view', 'create': 'expenses.record', 'reverse': 'expenses.reverse'}

    def get_queryset(self):
        qs = Expense.objects.select_related('recorded_by')
        return apply_expense_filters(qs, self.request.query_params).order_by('-spent_at', '-id')

    def create(self, request):
        s = ExpenseCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        e, created = services.record_expense(
            actor=request.user, category=v['category'], amount=v['amount'], method=v['method'], payee=v['payee'],
            reference=v['reference'], spent_at=v['spent_at'], description=v['description'],
            idempotency_key=parse_idempotency_key(request), confirm_duplicate=v['confirm_duplicate'],
            ip=client_ip(request))
        e = self.get_queryset().get(pk=e.pk)
        return Response(ExpenseSerializer(e, context=self.get_serializer_context()).data,
                        status=201 if created else 200)

    @action(detail=True, methods=['post'])
    def reverse(self, request, pk=None):
        s = ReasonSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        services.reverse_expense(expense_id=int(pk), actor=request.user, reason=s.validated_data['reason'],
                                 ip=client_ip(request))
        return Response(ExpenseSerializer(self.get_queryset().get(pk=pk),
                                          context=self.get_serializer_context()).data)

    @action(detail=False, methods=['get'])
    def categories(self, request):
        return Response([{'value': v, 'label': l} for v, l in Expense.Category.choices])

    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Server-computed totals for the filtered range, plus the all-time available balance."""
        confirmed = apply_range(Expense.objects.filter(status='confirmed'), request.query_params, 'spent_at')
        by_cat = (confirmed.values('category').annotate(total=Sum('amount'), n=Count('id')).order_by('-total'))
        labels = dict(Expense.Category.choices)
        total = d0(confirmed.aggregate(t=Sum('amount'))['t'])
        return Response({
            'range_total': str(total),
            'range_count': confirmed.count(),
            'by_category': [{'category': r['category'], 'label': labels.get(r['category'], r['category']),
                             'total': str(r['total']), 'count': r['n']} for r in by_cat],
            'balance': {k: {m: str(x) for m, x in v.items()} for k, v in balance.totals().items()},
        })
