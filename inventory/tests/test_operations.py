from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connection, connections
from django.db.models import Sum
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Category, Product
from core.mixins import Conflict
from inventory.models import Warehouse, StockLevel, StockMovement
from inventory.services import MAX_QUANTITY, receive_stock, issue_stock

pytestmark = pytest.mark.django_db

RECEIVE_URL = "/api/v1/stock/receive/"
ISSUE_URL = "/api/v1/stock/issue/"
ADJUST_URL = "/api/v1/stock/adjust/"
TRANSFER_URL = "/api/v1/stock/transfer/"
STOCK_URL = "/api/v1/stock-levels/"
MOVEMENT_URL = "/api/v1/movements/"


@pytest.fixture
def admin():
    return User.objects.create_user(
        username="admin",
        password="TestPassword@123",
        role=User.RoleChoices.ADMIN,
    )


@pytest.fixture
def staff():
    return User.objects.create_user(
        username="staff",
        password="TestPassword@123",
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


@pytest.fixture
def product():
    category = Category.objects.create(name="Electronics")

    return Product.objects.create(
        sku="LAP-001",
        name="Laptop",
        category=category,
        unit_cost="100.00",
        selling_price="150.00",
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


def test_receive_stock(staff_client, staff, product, warehouse):
    data = {
        "product": product.pk,
        "warehouse": warehouse.pk,
        "quantity": 100,
        "reference": "INV-001",
        "note": "New shipment",
    }

    response = staff_client.post(RECEIVE_URL, data, format="json")

    assert response.status_code == 201

    stock = StockLevel.objects.get(product=product, warehouse=warehouse)
    movement = StockMovement.objects.get()

    assert stock.quantity == 100
    assert movement.movement_type == "RECEIPT"
    assert movement.quantity_change == 100
    assert movement.balance_after == 100
    assert movement.performed_by == staff
    assert movement.reference == "INV-001"
    assert movement.note == "New shipment"

    data["quantity"] = 20

    response = staff_client.post(RECEIVE_URL, data, format="json")

    assert response.status_code == 201

    stock.refresh_from_db()

    assert stock.quantity == 120
    assert StockLevel.objects.count() == 1
    assert StockMovement.objects.count() == 2
    assert response.data["balance_after"] == 120


def test_issue_stock(staff_client, staff, product, warehouse):
    receive_stock(product, warehouse, 100, staff)

    response = staff_client.post(
        ISSUE_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "quantity": 30,
        },
        format="json",
    )

    assert response.status_code == 201

    stock = StockLevel.objects.get(product=product, warehouse=warehouse)
    movement = StockMovement.objects.get(movement_type="ISSUE")

    assert stock.quantity == 70
    assert movement.quantity_change == -30
    assert movement.balance_after == 70
    assert movement.performed_by == staff


def test_insufficient_stock(staff_client, staff, product, warehouse):
    receive_stock(product, warehouse, 10, staff)

    response = staff_client.post(
        ISSUE_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "quantity": 20,
        },
        format="json",
    )

    assert response.status_code == 409
    assert StockLevel.objects.get(product=product, warehouse=warehouse).quantity == 10
    assert StockMovement.objects.count() == 1


def test_invalid_quantities(admin_client, product, warehouse, destination):
    data = {
        "product": product.pk,
        "warehouse": warehouse.pk,
    }

    for quantity in [0, -5, 1.5, MAX_QUANTITY + 1]:
        response = admin_client.post(
            RECEIVE_URL,
            {**data, "quantity": quantity},
            format="json",
        )
        assert response.status_code == 400

    response = admin_client.post(
        ISSUE_URL,
        {**data, "quantity": -5},
        format="json",
    )
    assert response.status_code == 400

    response = admin_client.post(
        ADJUST_URL,
        {**data, "counted_quantity": -1},
        format="json",
    )
    assert response.status_code == 400

    response = admin_client.post(
        TRANSFER_URL,
        {
            "product": product.pk,
            "source_warehouse": warehouse.pk,
            "destination_warehouse": destination.pk,
            "quantity": 0,
        },
        format="json",
    )
    assert response.status_code == 400

    assert StockLevel.objects.count() == 0
    assert StockMovement.objects.count() == 0


def test_adjust_stock(admin_client, admin, product, warehouse):
    receive_stock(product, warehouse, 100, admin)

    response = admin_client.post(
        ADJUST_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "counted_quantity": 75,
        },
        format="json",
    )

    assert response.status_code == 201

    movement = StockMovement.objects.get(movement_type="ADJUSTMENT")

    assert movement.quantity_change == -25
    assert movement.balance_after == 75
    assert StockLevel.objects.get(product=product, warehouse=warehouse).quantity == 75

    response = admin_client.post(
        ADJUST_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "counted_quantity": 0,
        },
        format="json",
    )

    assert response.status_code == 201
    assert response.data["quantity_change"] == -75
    assert StockLevel.objects.get(product=product, warehouse=warehouse).quantity == 0


def test_no_change_adjustment(admin_client, admin, product, warehouse):
    receive_stock(product, warehouse, 50, admin)

    response = admin_client.post(
        ADJUST_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "counted_quantity": 50,
        },
        format="json",
    )

    assert response.status_code == 400
    assert StockLevel.objects.get(product=product, warehouse=warehouse).quantity == 50
    assert StockMovement.objects.count() == 1


def test_transfer_stock(staff_client, staff, product, warehouse, destination):
    receive_stock(product, warehouse, 100, staff)

    response = staff_client.post(
        TRANSFER_URL,
        {
            "product": product.pk,
            "source_warehouse": warehouse.pk,
            "destination_warehouse": destination.pk,
            "quantity": 30,
        },
        format="json",
    )

    assert response.status_code == 201
    assert len(response.data) == 2

    source_stock = StockLevel.objects.get(product=product, warehouse=warehouse)
    destination_stock = StockLevel.objects.get(product=product, warehouse=destination)

    assert source_stock.quantity == 70
    assert destination_stock.quantity == 30

    outgoing = StockMovement.objects.get(movement_type="TRANSFER_OUT")
    incoming = StockMovement.objects.get(movement_type="TRANSFER_IN")

    assert outgoing.quantity_change == -30
    assert incoming.quantity_change == 30
    assert outgoing.balance_after == 70
    assert incoming.balance_after == 30
    assert outgoing.warehouse == warehouse
    assert incoming.warehouse == destination
    assert outgoing.transfer_id is not None
    assert outgoing.transfer_id == incoming.transfer_id
    assert outgoing.performed_by == incoming.performed_by == staff
    assert StockMovement.objects.count() == 3


def test_invalid_transfers(staff_client, staff, product, warehouse, destination):
    receive_stock(product, warehouse, 10, staff)

    data = {
        "product": product.pk,
        "source_warehouse": warehouse.pk,
        "destination_warehouse": warehouse.pk,
        "quantity": 5,
    }

    response = staff_client.post(TRANSFER_URL, data, format="json")
    assert response.status_code == 400

    data["destination_warehouse"] = destination.pk
    data["quantity"] = 20

    response = staff_client.post(TRANSFER_URL, data, format="json")
    assert response.status_code == 409

    assert StockLevel.objects.count() == 1
    assert StockLevel.objects.get(product=product, warehouse=warehouse).quantity == 10
    assert StockMovement.objects.count() == 1


def test_transfer_rollback(staff_client, staff, product, warehouse, destination):
    receive_stock(product, warehouse, 100, staff)
    receive_stock(product, destination, MAX_QUANTITY, staff)

    response = staff_client.post(
        TRANSFER_URL,
        {
            "product": product.pk,
            "source_warehouse": warehouse.pk,
            "destination_warehouse": destination.pk,
            "quantity": 10,
        },
        format="json",
    )

    assert response.status_code == 400

    assert StockLevel.objects.get(product=product, warehouse=warehouse).quantity == 100

    assert (
        StockLevel.objects.get(product=product, warehouse=destination).quantity
        == MAX_QUANTITY
    )

    assert StockMovement.objects.count() == 2


def test_ledger_consistency(admin_client, admin, product, warehouse, destination):
    receive_stock(product, warehouse, 100, admin)
    issue_stock(product, warehouse, 20, admin)

    response = admin_client.post(
        ADJUST_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "counted_quantity": 90,
        },
        format="json",
    )
    assert response.status_code == 201

    response = admin_client.post(
        TRANSFER_URL,
        {
            "product": product.pk,
            "source_warehouse": warehouse.pk,
            "destination_warehouse": destination.pk,
            "quantity": 30,
        },
        format="json",
    )
    assert response.status_code == 201

    assert StockLevel.objects.count() == 2
    assert StockMovement.objects.count() == 5

    for stock in StockLevel.objects.all():
        total = StockMovement.objects.filter(
            product=stock.product,
            warehouse=stock.warehouse,
        ).aggregate(total=Sum("quantity_change"))["total"]

        assert stock.quantity == total


def test_inventory_permissions(staff_client, product, warehouse):
    anonymous = APIClient()

    data = {
        "product": product.pk,
        "warehouse": warehouse.pk,
        "quantity": 10,
    }

    assert anonymous.post(RECEIVE_URL, data, format="json").status_code == 401

    assert anonymous.get(STOCK_URL).status_code == 401
    assert anonymous.get(MOVEMENT_URL).status_code == 401

    response = staff_client.post(
        ADJUST_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "counted_quantity": 50,
        },
        format="json",
    )

    assert response.status_code == 403
    assert StockLevel.objects.count() == 0
    assert StockMovement.objects.count() == 0


def test_inactive_product(staff_client, product, warehouse):
    product.is_active = False
    product.save(update_fields=["is_active"])

    response = staff_client.post(
        RECEIVE_URL,
        {
            "product": product.pk,
            "warehouse": warehouse.pk,
            "quantity": 10,
        },
        format="json",
    )

    assert response.status_code == 400
    assert StockLevel.objects.count() == 0
    assert StockMovement.objects.count() == 0


def test_read_only_inventory(admin_client, staff_client, staff, product, warehouse):
    movement = receive_stock(product, warehouse, 100, staff)
    stock = StockLevel.objects.get(product=product, warehouse=warehouse)

    response = staff_client.get(STOCK_URL, {"product": product.pk})
    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["quantity"] == 100

    response = staff_client.get(MOVEMENT_URL, {"movement_type": "RECEIPT"})
    assert response.status_code == 200
    assert response.data["count"] == 1

    for url, pk in [
        (STOCK_URL, stock.pk),
        (MOVEMENT_URL, movement.pk),
    ]:
        detail_url = f"{url}{pk}/"

        assert staff_client.get(detail_url).status_code == 200

        assert admin_client.post(url, {}, format="json").status_code == 405

        assert admin_client.patch(detail_url, {}, format="json").status_code == 405

        assert admin_client.delete(detail_url).status_code == 405

    assert StockLevel.objects.get(pk=stock.pk).quantity == 100
    assert StockMovement.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_stock_issues(staff, product, warehouse):
    assert connection.vendor == "postgresql"

    receive_stock(product, warehouse, 10, staff)

    barrier = Barrier(2)

    def attempt_issue():
        try:
            barrier.wait(timeout=10)

            issue_stock(product, warehouse, 7, staff)

            return "success"

        except Conflict:
            return "insufficient_stock"

        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(attempt_issue)
        second = executor.submit(attempt_issue)

        results = [first.result(), second.result()]

    assert results.count("success") == 1
    assert results.count("insufficient_stock") == 1

    assert StockLevel.objects.get(product=product, warehouse=warehouse).quantity == 3

    assert StockMovement.objects.filter(movement_type="ISSUE").count() == 1

    assert StockMovement.objects.count() == 2
