from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from catalog.models import Category, Product, Supplier

pytestmark = pytest.mark.django_db


@pytest.fixture
def category():
    return Category.objects.create(name="Electronics")


@pytest.fixture
def supplier():
    return Supplier.objects.create(
        name="Tech Supplies",
        email="sales@example.com",
        phone="9876543210",
    )


@pytest.fixture
def product(category, supplier):
    return Product.objects.create(
        sku="LAP-001",
        name="Laptop",
        category=category,
        supplier=supplier,
        unit_cost=Decimal("40000.00"),
        selling_price=Decimal("50000.00"),
    )


# Category tests


def test_category_creation(category):
    category.refresh_from_db()

    assert category.pk is not None
    assert category.name == "Electronics"
    assert str(category) == "Electronics"


def test_category_name_unique(category):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Category.objects.create(name=category.name)


def test_category_timestamps(category):
    category.refresh_from_db()

    assert category.created_at is not None
    assert category.updated_at is not None
    assert category.updated_at >= category.created_at


def test_category_updated_at_changes(category):
    original_created_at = category.created_at
    original_updated_at = category.updated_at
    future_time = original_updated_at + timedelta(seconds=1)

    with patch.object(timezone, "now", return_value=future_time):
        category.name = "Computer Accessories"
        category.save()

    category.refresh_from_db()

    assert category.created_at == original_created_at
    assert category.updated_at == future_time
    assert category.updated_at > original_updated_at


# Supplier tests


def test_supplier_creation(supplier):
    supplier.refresh_from_db()

    assert supplier.pk is not None
    assert supplier.name == "Tech Supplies"
    assert supplier.email == "sales@example.com"
    assert supplier.phone == "9876543210"
    assert str(supplier) == "Tech Supplies"


def test_supplier_optional_contact_fields():
    supplier = Supplier.objects.create(name="Local Supplier")
    supplier.refresh_from_db()

    assert supplier.email == ""
    assert supplier.phone == ""


def test_supplier_duplicate_names_allowed(supplier):
    Supplier.objects.create(name=supplier.name)

    assert Supplier.objects.filter(name=supplier.name).count() == 2


def test_supplier_invalid_email():
    supplier = Supplier(
        name="Invalid Supplier",
        email="invalid-email",
    )

    with pytest.raises(ValidationError) as exc_info:
        supplier.full_clean()

    assert "email" in exc_info.value.message_dict


# Product tests


def test_product_creation(product, category, supplier):
    product.refresh_from_db()

    assert product.pk is not None
    assert product.sku == "LAP-001"
    assert product.name == "Laptop"
    assert product.category == category
    assert product.supplier == supplier
    assert product.unit_cost == Decimal("40000.00")
    assert product.selling_price == Decimal("50000.00")
    assert product.reorder_level == 0
    assert product.is_active is True
    assert str(product) == "LAP-001 - Laptop"


def test_product_sku_normalization(product):
    product.sku = "  lap-002  "
    product.save()
    product.refresh_from_db()

    assert product.sku == "LAP-002"


def test_product_sku_unique(product, category):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Product.objects.create(
                sku="  lap-001  ",
                name="Another Laptop",
                category=category,
                unit_cost=Decimal("100.00"),
                selling_price=Decimal("200.00"),
            )


@pytest.mark.parametrize(
    "invalid_sku, constraint_name",
    [
        ("lap-002", "product_sku_uppercase"),
        ("", "product_sku_not_empty"),
        (" LAP-002 ", "product_sku_trimmed"),
    ],
)
def test_product_sku_database_constraints(product, invalid_sku, constraint_name):
    with pytest.raises(IntegrityError) as exc_info:
        with transaction.atomic():
            Product.objects.filter(pk=product.pk).update(sku=invalid_sku)

    assert exc_info.value.__cause__.diag.constraint_name == constraint_name


@pytest.mark.parametrize(
    "unit_cost, selling_price, constraint_name",
    [
        (
            Decimal("-1.00"),
            Decimal("100.00"),
            "product_cost_non_negative",
        ),
        (
            Decimal("100.00"),
            Decimal("99.00"),
            "product_price_gte_cost",
        ),
    ],
)
def test_product_price_constraints(product, unit_cost, selling_price, constraint_name):
    with pytest.raises(IntegrityError) as exc_info:
        with transaction.atomic():
            Product.objects.filter(pk=product.pk).update(
                unit_cost=unit_cost,
                selling_price=selling_price,
            )

    assert exc_info.value.__cause__.diag.constraint_name == constraint_name


def test_product_negative_selling_price(product):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Product.objects.filter(pk=product.pk).update(selling_price=Decimal("-1.00"))


@pytest.mark.parametrize(
    "unit_cost, selling_price",
    [
        (Decimal("0.00"), Decimal("0.00")),
        (Decimal("100.00"), Decimal("100.00")),
        (Decimal("100.00"), Decimal("150.00")),
    ],
)
def test_product_valid_price_boundaries(product, unit_cost, selling_price):
    Product.objects.filter(pk=product.pk).update(
        unit_cost=unit_cost,
        selling_price=selling_price,
    )

    product.refresh_from_db()

    assert product.unit_cost == unit_cost
    assert product.selling_price == selling_price


def test_product_negative_reorder_level(product):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Product.objects.filter(pk=product.pk).update(reorder_level=-1)


def test_product_optional_supplier(category):
    product = Product.objects.create(
        sku="ACC-001",
        name="Keyboard",
        category=category,
        unit_cost=Decimal("500.00"),
        selling_price=Decimal("800.00"),
    )

    product.refresh_from_db()

    assert product.supplier is None


def test_product_category_required(product):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Product.objects.filter(pk=product.pk).update(category=None)


def test_category_deletion_protected(category, product):
    with pytest.raises(ProtectedError):
        category.delete()

    assert Category.objects.filter(pk=category.pk).exists()


def test_supplier_deletion_sets_null(supplier, product):
    supplier.delete()
    product.refresh_from_db()

    assert product.supplier is None
