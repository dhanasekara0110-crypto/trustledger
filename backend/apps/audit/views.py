from django.db.models import Q
from rest_framework import mixins, serializers, viewsets

from apps.core.utils import apply_range, mask_phone  # noqa: F401

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source='actor_name')
    actor_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = AuditLog
        fields = ['id', 'timestamp', 'actor', 'actor_id', 'action', 'entity_type', 'entity_id', 'description',
                  'previous_values', 'new_values', 'reason', 'ip_address', 'status']


class AuditLogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Read-only. There is intentionally no create/update/delete route."""
    serializer_class = AuditLogSerializer
    required_cap = 'audit.view'

    def get_queryset(self):
        p = self.request.query_params
        qs = AuditLog.objects.all()
        if p.get('action'):
            qs = qs.filter(action=p['action'])
        if p.get('entity_type'):
            qs = qs.filter(entity_type=p['entity_type'])
        if p.get('entity_id'):
            qs = qs.filter(entity_id=p['entity_id'])
        if p.get('actor'):
            qs = qs.filter(actor_id=p['actor']) if p['actor'].isdigit() else qs.filter(actor_name__icontains=p['actor'])
        if p.get('search'):
            s = p['search'].strip()
            qs = qs.filter(Q(actor_name__icontains=s) | Q(description__icontains=s) | Q(entity_id__icontains=s))
        qs = apply_range(qs, p, 'timestamp')
        return qs.order_by('-timestamp', '-id')
