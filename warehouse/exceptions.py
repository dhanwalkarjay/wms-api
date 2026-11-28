from rest_framework.views import exception_handler
from rest_framework.exceptions import NotAuthenticated, AuthenticationFailed, PermissionDenied
from rest_framework.response import Response


class APIError(Exception):
    def __init__(self, code, message, status=400, fields=None):
        self.code = code
        self.message = message
        self.status = status
        self.fields = fields or {}


def custom_exception_handler(exc, context):
    if isinstance(exc, APIError):
        return Response({'code': exc.code, 'message': exc.message, 'fields': exc.fields}, status=exc.status)
    response = exception_handler(exc, context)
    if response is None:
        return Response({'code': 'SERVER_ERROR', 'message': 'An unexpected server error occurred.', 'fields': {}}, status=500)
    if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        return Response({'code': 'UNAUTHENTICATED', 'message': 'Authentication is required.', 'fields': {}}, status=401)
    if isinstance(exc, PermissionDenied):
        return Response({'code': 'FORBIDDEN', 'message': 'You do not have permission to perform this action.', 'fields': {}}, status=403)
    fields = response.data if isinstance(response.data, dict) else {}
    return Response({'code': 'VALIDATION_ERROR', 'message': 'Invalid request.', 'fields': fields}, status=response.status_code)
