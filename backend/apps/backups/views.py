from rest_framework.response import Response
from rest_framework.views import APIView

from .services import status_payload


class BackupStatusView(APIView):
    required_cap = 'backups.view'

    def get(self, request):
        return Response(status_payload())
