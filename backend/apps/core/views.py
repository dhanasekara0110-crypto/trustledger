from django.db import connection
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ContactMessage
from .utils import client_ip


class HealthView(APIView):
    """Load-balancer health check. Reveals nothing but up/down."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        try:
            with connection.cursor() as cur:
                cur.execute('SELECT 1')
        except Exception:
            return Response({'status': 'down'}, status=503)
        return Response({'status': 'ok'})


class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ['name', 'email', 'subject', 'message']


class ContactView(APIView):
    """Public contact form endpoint (set VITE_CONTACT_ENDPOINT=/contact/ in the frontend)."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = 'contact'

    def post(self, request):
        s = ContactSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        ContactMessage.objects.create(**s.validated_data, ip_address=client_ip(request))
        return Response({'detail': 'Message received.'}, status=201)
