from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from django.db import connection
from django.db.utils import DatabaseError
from rest_framework.response import Response
from rest_framework import status, serializers

from drf_spectacular.utils import extend_schema, inline_serializer

health_response = inline_serializer(
    name="HealthCheckResponse",
    fields={
        "status": serializers.CharField(),
        "database": serializers.CharField(),
    },
)


class HealthCheckView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        responses={
            200: health_response,
            503: health_response,
        }
    )
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")

            return Response(
                {"status": "ok", "database": "connected"},
                status=status.HTTP_200_OK,
            )

        except DatabaseError:
            return Response(
                {"status": "error", "database": "unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
