from unittest.mock import patch

import pytest
from django.db import DatabaseError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_check_success():
    client = APIClient()
    url = reverse("health-check")

    response = client.get(url)

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok", "database": "connected"}
    

def test_health_check_failure():
    client = APIClient()
    url = reverse("health-check")

    with patch("core.views.connection.cursor", side_effect=DatabaseError):
        response = client.get(url)

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json() == {"status": "error", "database": "unavailable"}
