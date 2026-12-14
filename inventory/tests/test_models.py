from decimal import Decimal
from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError

from catalog.models import Category, Product
from inventory.models import Warehouse, StockLevel, StockMovement

pytestmark = pytest.mark.django_db


@pytest.fixture
def product():
    category = Category.objects.create(name="Electronics")

    return Product.objects.create(
        sku="LAP-001",
        name="Laptop",
        category=category,
        unit_cost=Decimal("40000.00"),
        selling_price=Decimal("50000.00"),
    )


@pytest.fixture
def warehouse():
    return Warehouse.objects.create(
        name="Central Warehouse",
        location="Bengaluru",
    )


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user(
        username="inventory_staff",
        password="test-password-123",
    )


@pytest.fixture
def stock_level(product, warehouse):
    return StockLevel.objects.create(
        product=product,
        warehouse=warehouse,
        quantity=100,
    )


@pytest.fixture
def movement_factory(product, warehouse, user):
    def create_movement(**overrides):
        data = {
            "product": product,
            "warehouse": warehouse,
            "performed_by": user,
            "movement_type": StockMovement.MovementType.RECEIPT,
            "quantity_change": 100,
            "balance_after": 100,
        }

        data.update(overrides)

        return StockMovement.objects.create(**data)

    return create_movement


@pytest.fixture
def movement(movement_factory):
    return movement_factory()


# Warehouse tests


def test_warehouse_creation(warehouse):
    warehouse.refresh_from_db()

    assert warehouse.pk is not None
    assert warehouse.name == "Central Warehouse"
    assert warehouse.location == "Bengaluru"
    assert str(warehouse) == "Central Warehouse"
    assert warehouse.created_at is not None
    assert warehouse.updated_at is not None


def test_warehouse_name_unique(warehouse):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Warehouse.objects.create(
                name=warehouse.name,
                location="Mumbai",
            )


# StockLevel tests


def test_stock_level_creation(stock_level, product, warehouse):
    stock_level.refresh_from_db()

    assert stock_level.product == product
    assert stock_level.warehouse == warehouse
    assert stock_level.quantity == 100
    assert stock_level.created_at is not None
    assert stock_level.updated_at is not None


def test_stock_level_default_quantity(product, warehouse):
    stock_level = StockLevel.objects.create(
        product=product,
        warehouse=warehouse,
    )

    stock_level.refresh_from_db()

    assert stock_level.quantity == 0


def test_stock_level_negative_quantity(product, warehouse):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            StockLevel.objects.create(
                product=product,
                warehouse=warehouse,
                quantity=-1,
            )


def test_stock_level_negative_quantity_update(stock_level):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            StockLevel.objects.filter(pk=stock_level.pk).update(quantity=-1)

    stock_level.refresh_from_db()

    assert stock_level.quantity == 100


def test_stock_level_unique_product_warehouse(stock_level):
    with pytest.raises(IntegrityError) as exc_info:
        with transaction.atomic():
            StockLevel.objects.create(
                product=stock_level.product,
                warehouse=stock_level.warehouse,
                quantity=50,
            )

    assert exc_info.value.__cause__.diag.constraint_name == "unique_product_warehouse"


def test_product_can_exist_in_multiple_warehouses(stock_level, product):
    second_warehouse = Warehouse.objects.create(
        name="Secondary Warehouse",
        location="Mumbai",
    )

    StockLevel.objects.create(
        product=product,
        warehouse=second_warehouse,
        quantity=50,
    )

    assert product.stock_levels.count() == 2


def test_warehouse_can_hold_multiple_products(stock_level, warehouse, product):
    second_product = Product.objects.create(
        sku="ACC-001",
        name="Keyboard",
        category=product.category,
        unit_cost=Decimal("500.00"),
        selling_price=Decimal("800.00"),
    )

    StockLevel.objects.create(
        product=second_product,
        warehouse=warehouse,
        quantity=25,
    )

    assert warehouse.stock_levels.count() == 2


# StockMovement tests


def test_stock_movement_creation(movement, product, warehouse, user):
    movement.refresh_from_db()

    assert movement.pk is not None
    assert movement.product == product
    assert movement.warehouse == warehouse
    assert movement.performed_by == user
    assert movement.movement_type == "RECEIPT"
    assert movement.quantity_change == 100
    assert movement.balance_after == 100
    assert movement.created_at is not None
    assert not hasattr(movement, "updated_at")
    assert movement.reference == ""
    assert movement.note == ""
    assert movement.transfer_id is None


@pytest.mark.parametrize(
    "movement_type, quantity_change, is_transfer",
    [
        ("RECEIPT", 10, False),
        ("ISSUE", -10, False),
        ("ADJUSTMENT", 10, False),
        ("ADJUSTMENT", -10, False),
        ("TRANSFER_IN", 10, True),
        ("TRANSFER_OUT", -10, True),
    ],
)
def test_valid_stock_movements(
    movement_factory,
    movement_type,
    quantity_change,
    is_transfer,
):
    transfer_id = uuid4() if is_transfer else None

    movement = movement_factory(
        movement_type=movement_type,
        quantity_change=quantity_change,
        balance_after=100 + quantity_change,
        transfer_id=transfer_id,
    )

    movement.refresh_from_db()

    assert movement.movement_type == movement_type
    assert movement.quantity_change == quantity_change
    assert movement.balance_after == 100 + quantity_change
    assert movement.transfer_id == transfer_id


def test_invalid_movement_type(movement_factory):
    with pytest.raises(IntegrityError) as exc_info:
        with transaction.atomic():
            movement_factory(movement_type="INVALID")

    assert exc_info.value.__cause__.diag.constraint_name == "movement_type_valid"


@pytest.mark.parametrize(
    "movement_type",
    [
        "RECEIPT",
        "ISSUE",
        "ADJUSTMENT",
        "TRANSFER_IN",
        "TRANSFER_OUT",
    ],
)
def test_zero_quantity_change(movement_factory, movement_type):
    transfer_id = uuid4() if movement_type in ("TRANSFER_IN", "TRANSFER_OUT") else None

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            movement_factory(
                movement_type=movement_type,
                quantity_change=0,
                transfer_id=transfer_id,
            )


@pytest.mark.parametrize(
    "movement_type, quantity_change, constraint_name",
    [
        ("RECEIPT", -10, "movement_incoming_positive"),
        ("TRANSFER_IN", -10, "movement_incoming_positive"),
        ("ISSUE", 10, "movement_outgoing_negative"),
        ("TRANSFER_OUT", 10, "movement_outgoing_negative"),
    ],
)
def test_invalid_movement_sign(
    movement_factory,
    movement_type,
    quantity_change,
    constraint_name,
):
    transfer_id = uuid4() if movement_type in ("TRANSFER_IN", "TRANSFER_OUT") else None

    with pytest.raises(IntegrityError) as exc_info:
        with transaction.atomic():
            movement_factory(
                movement_type=movement_type,
                quantity_change=quantity_change,
                transfer_id=transfer_id,
            )

    assert exc_info.value.__cause__.diag.constraint_name == constraint_name


def test_negative_balance_after(movement_factory):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            movement_factory(
                movement_type="ISSUE",
                quantity_change=-10,
                balance_after=-1,
            )


def test_zero_balance_after_allowed(movement_factory):
    movement = movement_factory(
        movement_type="ISSUE",
        quantity_change=-100,
        balance_after=0,
    )

    movement.refresh_from_db()

    assert movement.balance_after == 0


@pytest.mark.parametrize(
    "movement_type, quantity_change",
    [
        ("TRANSFER_IN", 10),
        ("TRANSFER_OUT", -10),
    ],
)
def test_transfer_requires_identifier(movement_factory, movement_type, quantity_change):
    with pytest.raises(IntegrityError) as exc_info:
        with transaction.atomic():
            movement_factory(
                movement_type=movement_type,
                quantity_change=quantity_change,
                transfer_id=None,
            )

    assert (
        exc_info.value.__cause__.diag.constraint_name == "movement_transfer_id_required"
    )


@pytest.mark.parametrize(
    "movement_type, quantity_change",
    [
        ("RECEIPT", 10),
        ("ISSUE", -10),
        ("ADJUSTMENT", 10),
    ],
)
def test_non_transfer_rejects_identifier(
    movement_factory, movement_type, quantity_change
):
    with pytest.raises(IntegrityError) as exc_info:
        with transaction.atomic():
            movement_factory(
                movement_type=movement_type,
                quantity_change=quantity_change,
                transfer_id=uuid4(),
            )

    assert (
        exc_info.value.__cause__.diag.constraint_name == "movement_non_transfer_id_null"
    )


def test_transfer_movements_can_share_identifier(movement_factory, product):
    destination = Warehouse.objects.create(
        name="Destination Warehouse",
        location="Mumbai",
    )

    transfer_id = uuid4()

    outgoing = movement_factory(
        movement_type="TRANSFER_OUT",
        quantity_change=-30,
        balance_after=70,
        transfer_id=transfer_id,
    )

    incoming = movement_factory(
        warehouse=destination,
        movement_type="TRANSFER_IN",
        quantity_change=30,
        balance_after=80,
        transfer_id=transfer_id,
    )

    assert outgoing.transfer_id == incoming.transfer_id
    assert outgoing.warehouse != incoming.warehouse
    assert outgoing.product == incoming.product == product
    assert outgoing.quantity_change + incoming.quantity_change == 0

    assert StockMovement.objects.filter(transfer_id=transfer_id).count() == 2


def test_movement_requires_performer(movement_factory):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            movement_factory(performed_by=None)


# Relationship and historical integrity tests


def test_product_with_stock_cannot_be_deleted(product, stock_level):
    with pytest.raises(ProtectedError):
        product.delete()

    assert Product.objects.filter(pk=product.pk).exists()


def test_warehouse_with_stock_cannot_be_deleted(warehouse, stock_level):
    with pytest.raises(ProtectedError):
        warehouse.delete()

    assert Warehouse.objects.filter(pk=warehouse.pk).exists()


def test_product_with_movement_cannot_be_deleted(product, movement):
    with pytest.raises(ProtectedError):
        product.delete()

    assert Product.objects.filter(pk=product.pk).exists()


def test_warehouse_with_movement_cannot_be_deleted(warehouse, movement):
    with pytest.raises(ProtectedError):
        warehouse.delete()

    assert Warehouse.objects.filter(pk=warehouse.pk).exists()


def test_user_with_movement_cannot_be_deleted(user, movement):
    user_model = type(user)

    with pytest.raises(ProtectedError):
        user.delete()

    assert user_model.objects.filter(pk=user.pk).exists()
