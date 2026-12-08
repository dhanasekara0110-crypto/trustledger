import logging

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

from .immutability import ImmutableRecordError

log = logging.getLogger(__name__)


class ConflictError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'Conflict.'
    default_code = 'conflict'


class DuplicateSuspected(ConflictError):
    default_code = 'duplicate_suspected'


class Unauthorized(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = 'Authentication failed.'
    default_code = 'unauthorized'


class AccountLocked(APIException):
    status_code = 423
    default_detail = 'Account temporarily locked. Try again later.'
    default_code = 'account_locked'


def exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(detail=exc.message_dict if hasattr(exc, 'error_dict') else exc.messages)
    if isinstance(exc, ImmutableRecordError):
        return Response({'detail': str(exc), 'code': 'immutable_record'}, status=status.HTTP_403_FORBIDDEN)
    response = drf_handler(exc, context)
    if response is None:
        if settings.DEBUG:
            return None
        log.exception('Unhandled error')
        return Response({'detail': 'Internal server error.'}, status=500)
    if isinstance(exc, APIException) and isinstance(response.data, dict) and 'detail' in response.data:
        response.data['code'] = getattr(exc, 'default_code', 'error')
    return response
