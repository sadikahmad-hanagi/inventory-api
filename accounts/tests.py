import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.mark.django_db
def test_user_default_role():
    user = User.objects.create_user(
        username="regularuser",
        email="regularuser@example.com",
        password="strongpassword123",
    )

    assert user.role == User.RoleChoices.STAFF
    assert user.is_staff is False
    assert user.is_superuser is False


@pytest.mark.django_db
def test_superuser_default_role():
    superuser = User.objects.create_superuser(
        username="adminuser",
        email="adminuser@example.com",
        password="strongpassword124",
    )

    assert superuser.role == User.RoleChoices.ADMIN
    assert superuser.is_staff is True
    assert superuser.is_superuser is True


@pytest.mark.django_db
def test_superuser_role_enforcement():
    superuser = User.objects.create_superuser(
        username="forceduser",
        email="forced@example.com",
        password="strongpassword456",
        role=User.RoleChoices.STAFF,
    )

    assert superuser.role == User.RoleChoices.ADMIN
    assert superuser.is_staff is True
    assert superuser.is_superuser is True
