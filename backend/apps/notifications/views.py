from django.db.models import Q
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit import services as audit
from apps.core.utils import apply_range, mask_phone

from .models import Notification
from .services import dispatch


class NotificationSerializer(serializers.ModelSerializer):
    recipient = serializers.CharField(source='recipient_phone')
    member_name = serializers.CharField(source='member.name', default=None, read_only=True)
    donor_name = serializers.CharField(source='donor.name', default=None, read_only=True)

    class Meta:
        model = Notification
        fields = ['id', 'kind', 'status', 'recipient', 'message', 'member_name', 'donor_name', 'attempts',
                  'last_error', 'provider_ref', 'sent_at', 'delivered_at', 'created_at']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context['request'].user.has_cap('members.sensitive'):
            data['recipient'] = mask_phone(data['recipient'])
        return data


class NotificationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    action_caps = {'list': 'notifications.view', 'retrieve': 'notifications.view', 'retry': 'notifications.manage'}

    def get_queryset(self):
        p = self.request.query_params
        qs = Notification.objects.select_related('member', 'donor')
        if p.get('status'):
            qs = qs.filter(status=p['status'])
        if p.get('kind'):
            qs = qs.filter(kind=p['kind'])
        if p.get('search'):
            s = p['search'].strip()
            qs = qs.filter(Q(member__name__icontains=s) | Q(member__member_id__iexact=s) | Q(donor__name__icontains=s))
        return apply_range(qs, p, 'created_at')

    @action(detail=True, methods=['post'])
    def retry(self, request, pk=None):
        n = self.get_object()
        if n.status != Notification.Status.FAILED:
            raise ValidationError({'detail': 'Only failed notifications can be retried.'})
        Notification.objects.filter(pk=n.pk).update(status=Notification.Status.PENDING, attempts=0, last_error='')
        audit.record(action='sms_retry', entity_type='notification', entity_id=n.pk, request=request,
                     description='Manual SMS retry')
        dispatch(n.pk)
        n.refresh_from_db()
        return Response(self.get_serializer(n).data)
