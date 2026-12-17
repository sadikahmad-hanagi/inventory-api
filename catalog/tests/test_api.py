import pytest

from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Category, Product, Supplier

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


@pytest.fixture
def staff_client():
    user = User.objects.create_user(
        username="staff",
        password="TestPassword@123",
        role=User.RoleChoices.STAFF,
    )

    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.fixture
def category():
    return Category.objects.create(name="Electronics")


@pytest.fixture
def product(category):
    return Product.objects.create(
        sku="LAP-001",
        name="Laptop",
        category=category,
        unit_cost="100.00",
        selling_price="150.00",
    )


@pytest.fixture
def product_data(category):
    return {
        "sku": "  lap-002  ",
        "name": "Laptop Pro",
        "category": category.pk,
        "unit_cost": "200.00",
        "selling_price": "250.00",
    }


def test_anonymous_access_denied():
    response = APIClient().get("/api/v1/products/")

    assert response.status_code in (401, 403)


def test_staff_can_read_products(staff_client, product):
    response = staff_client.get("/api/v1/products/")

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["sku"] == product.sku


def test_staff_cannot_create_category(staff_client):
    response = staff_client.post(
        "/api/v1/categories/",
        {"name": "Furniture"},
        format="json",
    )

    assert response.status_code == 403
    assert not Category.objects.filter(name="Furniture").exists()


def test_staff_cannot_update_product(staff_client, product):
    response = staff_client.patch(
        f"/api/v1/products/{product.pk}/",
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 403

    product.refresh_from_db()
    assert product.is_active is True


def test_staff_cannot_delete_category(staff_client, category):
    response = staff_client.delete(f"/api/v1/categories/{category.pk}/")

    assert response.status_code == 403
    assert Category.objects.filter(pk=category.pk).exists()


def test_admin_category_crud(admin_client):
    response = admin_client.post(
        "/api/v1/categories/",
        {"name": "Furniture"},
        format="json",
    )

    assert response.status_code == 201

    url = f"/api/v1/categories/{response.data['id']}/"

    response = admin_client.get(url)
    assert response.status_code == 200

    response = admin_client.put(
        url,
        {"name": "Office Furniture"},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["name"] == "Office Furniture"

    response = admin_client.delete(url)
    assert response.status_code == 204

    assert admin_client.get(url).status_code == 404


def test_create_product_normalizes_sku(admin_client, product_data):
    response = admin_client.post(
        "/api/v1/products/",
        product_data,
        format="json",
    )

    assert response.status_code == 201
    assert response.data["sku"] == "LAP-002"
    assert Product.objects.filter(sku="LAP-002").exists()


def test_duplicate_normalized_sku(admin_client, product, product_data):
    product_data["sku"] = "  lap-001  "

    response = admin_client.post(
        "/api/v1/products/",
        product_data,
        format="json",
    )

    assert response.status_code == 400
    assert "sku" in response.data
    assert Product.objects.count() == 1


def test_product_can_keep_its_own_sku(admin_client, product):
    response = admin_client.patch(
        f"/api/v1/products/{product.pk}/",
        {"sku": "lap-001"},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["sku"] == "LAP-001"


@pytest.mark.parametrize(
    "changes, error_field",
    [
        ({"sku": "   "}, "sku"),
        ({"unit_cost": "-1.00"}, "unit_cost"),
        ({"selling_price": "-1.00"}, "selling_price"),
        ({"selling_price": "100.00"}, "selling_price"),
        ({"category": 999999}, "category"),
    ],
)
def test_invalid_product_data(admin_client, product_data, changes, error_field):
    product_data.update(changes)

    response = admin_client.post(
        "/api/v1/products/",
        product_data,
        format="json",
    )

    assert response.status_code == 400
    assert error_field in response.data
    assert Product.objects.count() == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"unit_cost": "200.00"},
        {"selling_price": "50.00"},
    ],
)
def test_partial_update_preserves_price_rule(admin_client, product, changes):
    response = admin_client.patch(
        f"/api/v1/products/{product.pk}/",
        changes,
        format="json",
    )

    assert response.status_code == 400
    assert "selling_price" in response.data

    product.refresh_from_db()
    assert str(product.unit_cost) == "100.00"
    assert str(product.selling_price) == "150.00"


def test_protected_category_deletion(admin_client, product):
    response = admin_client.delete(f"/api/v1/categories/{product.category_id}/")

    assert response.status_code == 409
    assert Category.objects.filter(pk=product.category_id).exists()


def test_supplier_deletion_preserves_product(admin_client, product):
    supplier = Supplier.objects.create(name="Tech Supplier")

    product.supplier = supplier
    product.save()

    response = admin_client.delete(f"/api/v1/suppliers/{supplier.pk}/")

    assert response.status_code == 204

    product.refresh_from_db()
    assert product.supplier is None


def test_product_deactivation(admin_client, product):
    response = admin_client.patch(
        f"/api/v1/products/{product.pk}/",
        {"is_active": False},
        format="json",
    )

    assert response.status_code == 200

    product.refresh_from_db()
    assert product.is_active is False


def test_product_deletion_not_supported(admin_client, product):
    response = admin_client.delete(f"/api/v1/products/{product.pk}/")

    assert response.status_code == 405
    assert Product.objects.filter(pk=product.pk).exists()


def test_product_search_and_filter(admin_client, product, category):
    Product.objects.create(
        sku="LAP-002",
        name="Laptop Pro",
        category=category,
        unit_cost="200.00",
        selling_price="250.00",
        is_active=False,
    )

    Product.objects.create(
        sku="MOU-001",
        name="Mouse",
        category=category,
        unit_cost="10.00",
        selling_price="20.00",
    )

    response = admin_client.get(
        "/api/v1/products/",
        {"search": "laptop", "is_active": "true"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["id"] == product.pk


def test_product_pagination(admin_client, category):
    for i in range(21):
        Product.objects.create(
            sku=f"SKU-{i:03}",
            name=f"Product {i}",
            category=category,
            unit_cost="10.00",
            selling_price="20.00",
        )

    response = admin_client.get("/api/v1/products/")

    assert response.status_code == 200
    assert response.data["count"] == 21
    assert len(response.data["results"]) == 20
    assert response.data["next"] is not None

    response = admin_client.get(
        "/api/v1/products/",
        {"page": 2},
    )

    assert response.status_code == 200
    assert len(response.data["results"]) == 1
    assert response.data["next"] is None
