from django.db import models
from django.contrib.auth.models import AbstractUser, UserManager


# Create your models here.
class CustomUserManager(UserManager):
    def create_superuser(self, username, email, password, **extra_fields):
        extra_fields.setdefault("role", User.RoleChoices.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)

class User(AbstractUser):
    class RoleChoices(models.TextChoices):
        ADMIN = 'ADMIN'
        STAFF = 'STAFF'

    role = models.CharField(max_length=5,choices=RoleChoices.choices ,default=RoleChoices.STAFF)

    objects = CustomUserManager()