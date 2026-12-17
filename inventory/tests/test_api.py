import pytest

from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Category, Product
from inventory.models import Warehouse, StockLevel

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client():
    user = User.objects.create_user(
        username="admin",
        password="TestPassword@123",
        role=User.RoleChoices.ADMIN,
    )

    client = APIClient()
    client.force_authenticate(user=user)
    return client


def test_admin_can_create_warehouse(admin_client):
    response = admin_client.post(
        "/api/v1/warehouses/",
        {
            "name": "Central Warehouse",
            "location": "Bengaluru",
        },
        format="json",
    )

    assert response.status_code == 201

    assert Warehouse.objects.filter(name="Central Warehouse").exists()


def test_protected_warehouse_deletion(admin_client):
    category = Category.objects.create(name="Electronics")

    product = Product.objects.create(
        sku="LAP-001",
        name="Laptop",
        category=category,
        unit_cost="100.00",
        selling_price="150.00",
    )

    warehouse = Warehouse.objects.create(
        name="Central Warehouse",
        location="Bengaluru",
    )

    StockLevel.objects.create(
        product=product,
        warehouse=warehouse,
        quantity=10,
    )

    response = admin_client.delete(f"/api/v1/warehouses/{warehouse.pk}/")

    assert response.status_code == 409
    assert Warehouse.objects.filter(pk=warehouse.pk).exists()
