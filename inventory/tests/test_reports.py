import pytest

from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Category, Product
from inventory.models import Warehouse
from inventory.services import receive_stock, issue_stock

pytestmark = pytest.mark.django_db

REPORT_URL = "/api/v1/reports/low-stock/"


@pytest.fixture
def staff():
    return User.objects.create_user(
        username="staff",
        password="TestPassword@123",
        role=User.RoleChoices.STAFF,
    )


@pytest.fixture
def staff_client(staff):
    client = APIClient()
    client.force_authenticate(user=staff)
    return client


@pytest.fixture
def product():
    category = Category.objects.create(name="Electronics")

    return Product.objects.create(
        sku="LAP-001",
        name="Laptop",
        category=category,
        unit_cost="100.00",
        selling_price="150.00",
        reorder_level=10,
    )


@pytest.fixture
def warehouse():
    return Warehouse.objects.create(
        name="Central Warehouse",
        location="Bengaluru",
    )


@pytest.fixture
def destination():
    return Warehouse.objects.create(
        name="Secondary Warehouse",
        location="Mysuru",
    )


def test_low_stock_report(staff_client, staff, product, warehouse, destination):
    zero_stock_product = Product.objects.create(
        sku="KEY-001",
        name="Keyboard",
        category=product.category,
        unit_cost="50.00",
        selling_price="75.00",
        reorder_level=5,
    )

    inactive_product = Product.objects.create(
        sku="MON-001",
        name="Monitor",
        category=product.category,
        unit_cost="100.00",
        selling_price="150.00",
        reorder_level=10,
    )

    never_stocked_product = Product.objects.create(
        sku="MOU-001",
        name="Mouse",
        category=product.category,
        unit_cost="20.00",
        selling_price="30.00",
        reorder_level=5,
    )

    receive_stock(product, warehouse, 10, staff)
    receive_stock(product, destination, 20, staff)

    receive_stock(zero_stock_product, warehouse, 5, staff)
    issue_stock(zero_stock_product, warehouse, 5, staff)

    receive_stock(inactive_product, warehouse, 2, staff)

    inactive_product.is_active = False
    inactive_product.save(update_fields=["is_active"])

    response = staff_client.get(REPORT_URL)

    assert response.status_code == 200
    assert response.data["count"] == 2

    results = response.data["results"]

    assert results[0] == {
        "product": product.pk,
        "product_name": product.name,
        "sku": product.sku,
        "warehouse": warehouse.pk,
        "warehouse_name": warehouse.name,
        "quantity": 10,
        "reorder_level": 10,
    }

    assert results[1]["product"] == zero_stock_product.pk
    assert results[1]["quantity"] == 0

    assert all(row["product"] != inactive_product.pk for row in results)

    assert all(row["product"] != never_stocked_product.pk for row in results)

    assert all(row["warehouse"] != destination.pk for row in results)


def test_low_stock_warehouse_filter(
    staff_client, staff, product, warehouse, destination
):
    receive_stock(product, warehouse, 5, staff)
    receive_stock(product, destination, 8, staff)

    response = staff_client.get(
        REPORT_URL,
        {"warehouse": destination.pk},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1

    result = response.data["results"][0]

    assert result["product"] == product.pk
    assert result["warehouse"] == destination.pk
    assert result["quantity"] == 8


def test_low_stock_report_permissions(staff_client):
    anonymous = APIClient()

    assert anonymous.get(REPORT_URL).status_code == 401
    assert staff_client.get(REPORT_URL).status_code == 200

    admin = User.objects.create_user(
        username="admin",
        password="TestPassword@123",
        role=User.RoleChoices.ADMIN,
    )

    admin_client = APIClient()
    admin_client.force_authenticate(user=admin)

    assert admin_client.get(REPORT_URL).status_code == 200
