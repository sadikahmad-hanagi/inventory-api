import pytest

from rest_framework.test import APIClient

from accounts.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin():
    return User.objects.create_user(
        username="admin",
        password="AdminPassword@123",
        role=User.RoleChoices.ADMIN,
    )


@pytest.fixture
def staff():
    return User.objects.create_user(
        username="staff",
        password="StaffPassword@123",
        role=User.RoleChoices.STAFF,
    )


@pytest.fixture
def admin_client(admin):
    client = APIClient()
    client.force_authenticate(user=admin)
    return client


@pytest.fixture
def staff_client(staff):
    client = APIClient()
    client.force_authenticate(user=staff)
    return client


def test_staff_cannot_manage_users(staff_client, staff):
    response = staff_client.get("/api/v1/users/")

    assert response.status_code == 403

    response = staff_client.patch(
        f"/api/v1/users/{staff.pk}/",
        {"role": User.RoleChoices.ADMIN},
        format="json",
    )

    assert response.status_code == 403

    staff.refresh_from_db()
    assert staff.role == User.RoleChoices.STAFF


def test_admin_can_list_users(admin_client):
    response = admin_client.get("/api/v1/users/")

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert "password" not in response.data["results"][0]


def test_user_creation_hashes_password(admin_client):
    password = "SecureEmployee@2026"

    response = admin_client.post(
        "/api/v1/users/",
        {
            "username": "employee",
            "role": User.RoleChoices.STAFF,
            "password": password,
        },
        format="json",
    )

    assert response.status_code == 201
    assert "password" not in response.data

    user = User.objects.get(username="employee")

    assert user.password != password
    assert user.check_password(password)
    assert user.role == User.RoleChoices.STAFF


@pytest.mark.parametrize(
    "password",
    ["123", "password", ""],
)
def test_weak_password_rejected(admin_client, password):
    response = admin_client.post(
        "/api/v1/users/",
        {
            "username": "employee",
            "password": password,
        },
        format="json",
    )

    assert response.status_code == 400
    assert "password" in response.data
    assert not User.objects.filter(username="employee").exists()


def test_password_required_on_creation(admin_client):
    response = admin_client.post(
        "/api/v1/users/",
        {"username": "employee"},
        format="json",
    )

    assert response.status_code == 400
    assert "password" in response.data


def test_framework_privileges_cannot_be_assigned(admin_client):
    response = admin_client.post(
        "/api/v1/users/",
        {
            "username": "employee",
            "password": "SecureEmployee@2026",
            "role": User.RoleChoices.ADMIN,
            "is_superuser": True,
            "is_staff": True,
        },
        format="json",
    )

    assert response.status_code == 201

    user = User.objects.get(username="employee")

    assert user.role == User.RoleChoices.ADMIN
    assert user.is_superuser is False
    assert user.is_staff is False


def test_framework_privileges_cannot_be_updated(admin_client, staff):
    response = admin_client.patch(
        f"/api/v1/users/{staff.pk}/",
        {
            "is_superuser": True,
            "is_staff": True,
        },
        format="json",
    )

    assert response.status_code == 200

    staff.refresh_from_db()
    assert staff.is_superuser is False
    assert staff.is_staff is False


def test_password_update_not_supported(admin_client, staff):
    original_password = staff.password

    response = admin_client.patch(
        f"/api/v1/users/{staff.pk}/",
        {"password": "DifferentPassword@123"},
        format="json",
    )

    assert response.status_code == 400

    staff.refresh_from_db()
    assert staff.password == original_password


def test_admin_can_change_staff_role(admin_client, staff):
    response = admin_client.patch(
        f"/api/v1/users/{staff.pk}/",
        {"role": User.RoleChoices.ADMIN},
        format="json",
    )

    assert response.status_code == 200

    staff.refresh_from_db()
    assert staff.role == User.RoleChoices.ADMIN


@pytest.mark.parametrize(
    "changes",
    [
        {"role": User.RoleChoices.STAFF},
        {"is_active": False},
    ],
)
def test_admin_cannot_lock_out_self(admin_client, admin, changes):
    response = admin_client.patch(
        f"/api/v1/users/{admin.pk}/",
        changes,
        format="json",
    )

    assert response.status_code == 400

    admin.refresh_from_db()
    assert admin.role == User.RoleChoices.ADMIN
    assert admin.is_active is True


def test_ordinary_admin_cannot_modify_superuser(admin_client):
    superuser = User.objects.create_superuser(
        username="superuser",
        email="superuser@example.com",
        password="SuperPassword@123",
    )

    response = admin_client.patch(
        f"/api/v1/users/{superuser.pk}/",
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 403

    superuser.refresh_from_db()
    assert superuser.is_active is True


def test_user_deactivation_prevents_login(admin_client, staff):
    response = admin_client.patch(
        f"/api/v1/users/{staff.pk}/",
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 200

    staff.refresh_from_db()
    assert staff.is_active is False

    client = APIClient()

    assert not client.login(
        username="staff",
        password="StaffPassword@123",
    )


def test_user_deletion_not_supported(admin_client, staff):
    response = admin_client.delete(f"/api/v1/users/{staff.pk}/")

    assert response.status_code == 405
    assert User.objects.filter(pk=staff.pk).exists()


def test_current_user_endpoint(staff_client, staff):
    response = staff_client.get("/api/v1/auth/me/")

    assert response.status_code == 200
    assert response.data["id"] == staff.pk
    assert response.data["role"] == User.RoleChoices.STAFF
    assert "password" not in response.data


def test_anonymous_current_user_access_denied():
    response = APIClient().get("/api/v1/auth/me/")

    assert response.status_code in (401, 403)


def test_real_session_authentication(staff):
    client = APIClient()

    assert client.login(
        username="staff",
        password="StaffPassword@123",
    )

    response = client.get("/api/v1/auth/me/")

    assert response.status_code == 200
    assert response.data["id"] == staff.pk
