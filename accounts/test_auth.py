import pytest

from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import User

pytestmark = pytest.mark.django_db

TOKEN_URL = "/api/v1/auth/token/"
REFRESH_URL = "/api/v1/auth/token/refresh/"
LOGOUT_URL = "/api/v1/auth/logout/"
ME_URL = "/api/v1/auth/me/"
PASSWORD_URL = "/api/v1/auth/change-password/"

PASSWORD = "SecureEmployee@2026"
NEW_PASSWORD = "UpdatedSecure@2026"


@pytest.fixture
def client():
    cache.clear()
    yield APIClient()
    cache.clear()


@pytest.fixture
def staff():
    return User.objects.create_user(
        username="employee",
        email="employee@example.com",
        password=PASSWORD,
        role=User.RoleChoices.STAFF,
    )


@pytest.fixture
def admin():
    return User.objects.create_user(
        username="manager",
        email="manager@example.com",
        password=PASSWORD,
        role=User.RoleChoices.ADMIN,
    )


@pytest.fixture
def tokens(client, staff):
    response = client.post(
        TOKEN_URL,
        {
            "username": staff.username,
            "password": PASSWORD,
        },
        format="json",
    )

    assert response.status_code == 200
    return response.data


def test_login_and_authenticated_access(client, staff, tokens):
    assert tokens["access"]
    assert tokens["refresh"]

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    response = client.get(ME_URL)

    assert response.status_code == 200
    assert response.data["id"] == staff.pk


def test_invalid_credentials(client, staff):
    response = client.post(
        TOKEN_URL,
        {
            "username": staff.username,
            "password": "wrong-password",
        },
        format="json",
    )

    assert response.status_code == 401


def test_missing_and_invalid_tokens(client):
    assert client.get(ME_URL).status_code == 401

    client.credentials(HTTP_AUTHORIZATION="Bearer invalid-token")

    assert client.get(ME_URL).status_code == 401


def test_inactive_account(client, staff, tokens):
    staff.is_active = False
    staff.save(update_fields=["is_active"])

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    assert client.get(ME_URL).status_code == 401

    client.credentials()

    response = client.post(
        TOKEN_URL,
        {
            "username": staff.username,
            "password": PASSWORD,
        },
        format="json",
    )

    assert response.status_code == 401

    response = client.post(
        REFRESH_URL,
        {"refresh": tokens["refresh"]},
        format="json",
    )

    assert response.status_code == 401


def test_refresh_rotation(client, tokens):
    response = client.post(
        REFRESH_URL,
        {"refresh": tokens["refresh"]},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["refresh"] != tokens["refresh"]

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    assert client.get(ME_URL).status_code == 200

    response = client.post(
        REFRESH_URL,
        {"refresh": tokens["refresh"]},
        format="json",
    )

    assert response.status_code == 401


def test_logout(client, tokens):
    response = client.post(
        LOGOUT_URL,
        {"refresh": tokens["refresh"]},
        format="json",
    )

    assert response.status_code == 200

    response = client.post(
        REFRESH_URL,
        {"refresh": tokens["refresh"]},
        format="json",
    )

    assert response.status_code == 401

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    assert client.get(ME_URL).status_code == 200


def test_staff_permissions(client, tokens):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    assert client.get("/api/v1/products/").status_code == 200

    response = client.post(
        "/api/v1/categories/",
        {"name": "Electronics"},
        format="json",
    )

    assert response.status_code == 403
    assert client.get("/api/v1/users/").status_code == 403


def test_admin_permissions(client, admin):
    response = client.post(
        TOKEN_URL,
        {
            "username": admin.username,
            "password": PASSWORD,
        },
        format="json",
    )

    assert response.status_code == 200

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    response = client.post(
        "/api/v1/categories/",
        {"name": "Electronics"},
        format="json",
    )

    assert response.status_code == 201
    assert client.get("/api/v1/users/").status_code == 200
    assert client.get(ME_URL).status_code == 200

    # Permissions must reflect the current database role.
    admin.role = User.RoleChoices.STAFF
    admin.save(update_fields=["role"])

    assert client.get("/api/v1/users/").status_code == 403


def test_incorrect_current_password(client, tokens):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    response = client.post(
        PASSWORD_URL,
        {
            "current_password": "wrong-password",
            "new_password": NEW_PASSWORD,
        },
        format="json",
    )

    assert response.status_code == 400
    assert "current_password" in response.data


def test_weak_new_password(client, tokens):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    response = client.post(
        PASSWORD_URL,
        {
            "current_password": PASSWORD,
            "new_password": "123",
        },
        format="json",
    )

    assert response.status_code == 400
    assert "new_password" in response.data


def test_password_change(client, staff, tokens):
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    response = client.post(
        PASSWORD_URL,
        {
            "current_password": PASSWORD,
            "new_password": NEW_PASSWORD,
        },
        format="json",
    )

    assert response.status_code == 200
    assert "current_password" not in response.data
    assert "new_password" not in response.data

    staff.refresh_from_db()

    assert staff.check_password(NEW_PASSWORD)
    assert not staff.check_password(PASSWORD)
    assert staff.password != NEW_PASSWORD

    assert client.get(ME_URL).status_code == 401

    client.credentials()

    response = client.post(
        TOKEN_URL,
        {
            "username": staff.username,
            "password": NEW_PASSWORD,
        },
        format="json",
    )

    assert response.status_code == 200


def test_old_refresh_token_after_password_change(client, staff, tokens):
    staff.set_password(NEW_PASSWORD)
    staff.save(update_fields=["password"])

    response = client.post(
        REFRESH_URL,
        {"refresh": tokens["refresh"]},
        format="json",
    )

    # Simple JWT 5.5.1 accepts the old refresh token,
    # but the resulting access token cannot authenticate.
    assert response.status_code == 200

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    assert client.get(ME_URL).status_code == 401


def test_login_throttling(client):
    for _ in range(10):
        response = client.post(
            TOKEN_URL,
            {
                "username": "nonexistent-user",
                "password": "wrong-password",
            },
            format="json",
        )

        assert response.status_code == 401

    response = client.post(
        TOKEN_URL,
        {
            "username": "nonexistent-user",
            "password": "wrong-password",
        },
        format="json",
    )

    assert response.status_code == 429
