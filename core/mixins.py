from django.db.models.deletion import ProtectedError
from rest_framework.exceptions import APIException


class Conflict(APIException):
    status_code = 409
    default_detail = "This record is used by other records and cannot be deleted."
    default_code = "conflict"


class ProtectedDeleteMixin:
    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError:
            raise Conflict()
