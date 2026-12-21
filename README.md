# Inventory Management REST API

A backend API for managing inventory across multiple warehouses. It maintains current stock balances and a movement ledger, with transactional stock operations, role-based access and warehouse-level low-stock reporting.

## Features

- Product, category, supplier and warehouse management.
- JWT authentication, refresh rotation, logout and password changes.
- Administrator and staff roles.
- Stock receipts, issues, adjustments and transfers.
- Atomic stock updates, row-level locking and movement history.
- Low-stock reporting, filtering, searching and pagination.
- Swagger UI, OpenAPI schema and database health check.

## Technology stack

Python 3.13.3, Django 6.1.4, Django REST Framework 3.18.3, PostgreSQL, psycopg, Simple JWT, drf-spectacular, django-filter, django-environ, pytest and pytest-django. Exact dependency versions are pinned in `requirements.txt`.

## Local setup

Install Python and PostgreSQL, then run:

```bash
git clone https://github.com/sadikahmad-hanagi/inventory-api.git
cd inventory-api
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Create a PostgreSQL database and a login role with access to it. For local testing, the role also needs permission to create the test database (CREATEDB). Edit `.env` with your own values:

```dotenv
SECRET_KEY=replace-with-a-private-random-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgres://user:password@localhost:5432/dbname
```

Never commit `.env`. The example values are placeholders, not production credentials.

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Local interfaces:

- Swagger UI: http://127.0.0.1:8000/api/docs/
- OpenAPI schema: http://127.0.0.1:8000/api/schema/
- Django Admin: http://127.0.0.1:8000/admin/

## Application architecture

```text
config/       Settings and root URL routing
accounts/     Users, authentication and permissions
catalog/      Products, categories and suppliers
inventory/    Warehouses, stock, movements and reports
core/         Shared models, health check and API utilities
```

Requests pass through DRF authentication, permissions and serializer validation. Inventory operation views call `inventory/services.py`, which updates stock and creates movement records using Django ORM transactions. PostgreSQL enforces database constraints. Read-only views retrieve balances, movements and reports without modifying inventory.

## Database Architecture

The application uses PostgreSQL as its relational database
and Django ORM for database interactions.

The database is organized into four application domains:

- `accounts`: Custom user model and application roles.
- `core`: Shared abstract timestamp model.
- `catalog`: Categories, suppliers, and products.
- `inventory`: Warehouses, stock levels, and movement history.

### Entity Relationship Diagram

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : contains
    SUPPLIER o|--o{ PRODUCT : supplies
    PRODUCT ||--o{ STOCK_LEVEL : has
    WAREHOUSE ||--o{ STOCK_LEVEL : stores
    PRODUCT ||--o{ STOCK_MOVEMENT : records
    WAREHOUSE ||--o{ STOCK_MOVEMENT : occurs_at
    USER ||--o{ STOCK_MOVEMENT : performs

    USER {
        bigint id PK
        string username UK
        string role
    }

    CATEGORY {
        bigint id PK
        string name UK
        datetime created_at
        datetime updated_at
    }

    SUPPLIER {
        bigint id PK
        string name
        string email
        string phone
        datetime created_at
        datetime updated_at
    }

    PRODUCT {
        bigint id PK
        string sku UK
        string name
        bigint category_id FK
        bigint supplier_id FK
        decimal unit_cost
        decimal selling_price
        integer reorder_level
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    WAREHOUSE {
        bigint id PK
        string name UK
        string location
        datetime created_at
        datetime updated_at
    }

    STOCK_LEVEL {
        bigint id PK
        bigint product_id FK
        bigint warehouse_id FK
        integer quantity
        datetime created_at
        datetime updated_at
    }

    STOCK_MOVEMENT {
        bigint id PK
        bigint product_id FK
        bigint warehouse_id FK
        bigint performed_by_id FK
        string movement_type
        integer quantity_change
        integer balance_after
        string reference
        text note
        uuid transfer_id
        datetime created_at
    }
```

The diagram represents application-relevant fields.
Inherited Django authentication fields are omitted for clarity.

### Design Decisions

#### Multi-Warehouse Inventory

Stock quantities are stored in the StockLevel model rather
than directly on Product.

Each product can exist in multiple warehouses, and each
warehouse can contain multiple products.

A composite unique constraint on product and warehouse
prevents duplicate stock records for the same combination.

#### Current State and Movement History

StockLevel represents the current inventory balance.

StockMovement represents historical inventory changes using
the following movement types:

- RECEIPT
- ISSUE
- ADJUSTMENT
- TRANSFER_IN
- TRANSFER_OUT

Movement quantities are signed integers. Incoming movements
are positive, outgoing movements are negative, and adjustments
may be either positive or negative.

Transfer movements use a shared UUID to associate outgoing
and incoming records.

StockMovement is designed as an append-only ledger and
contains a creation timestamp without an update timestamp.

#### Database Integrity

PostgreSQL constraints enforce:

- Unique category names, warehouse names, and product SKUs.
- Uppercase, non-empty, space-trimmed product SKUs.
- Non-negative product costs and selling prices.
- Selling prices greater than or equal to unit costs.
- Non-negative reorder levels and stock quantities.
- Unique product-warehouse stock combinations.
- Valid stock movement types.
- Non-zero movement quantities.
- Correct quantity signs for incoming and outgoing movements.
- Non-negative resulting stock balances.
- Required transfer identifiers for transfer movements.
- Null transfer identifiers for non-transfer movements.

Product SKUs are normalized during ordinary model saves.
Database constraints provide additional protection when
model save methods are bypassed.

#### Relationship and Deletion Policies

Django's PROTECT deletion policy prevents deletion of
referenced categories, products, warehouses, and users
where their removal would violate application relationships
or historical integrity.

Supplier relationships are optional and use SET_NULL,
allowing supplier removal without deleting products.

Products support soft deactivation through the is_active field.

#### Monetary Precision

Monetary values use DecimalField instead of floating-point
fields to avoid binary floating-point precision errors.

The current implementation assumes a single currency and
integer inventory quantities.

#### Shared Timestamps

An abstract TimeStampedModel provides reusable created_at
and updated_at fields for applicable models without creating
a separate database table.

## REST API

Business endpoints are versioned under `/api/v1/`.

### Master Data Endpoints

| Endpoint | Supported Methods |
|---|---|
| `/api/v1/categories/` | GET, POST |
| `/api/v1/categories/{id}/` | GET, PUT, PATCH, DELETE |
| `/api/v1/suppliers/` | GET, POST |
| `/api/v1/suppliers/{id}/` | GET, PUT, PATCH, DELETE |
| `/api/v1/products/` | GET, POST |
| `/api/v1/products/{id}/` | GET, PUT, PATCH |
| `/api/v1/warehouses/` | GET, POST |
| `/api/v1/warehouses/{id}/` | GET, PUT, PATCH, DELETE |

### User Management Endpoints

| Endpoint | Supported Methods |
|---|---|
| `/api/v1/users/` | GET, POST |
| `/api/v1/users/{id}/` | GET, PUT, PATCH |
| `/api/v1/auth/me/` | GET |

### Validation and Data Integrity

- Product SKUs are normalized and checked for uniqueness.
- Monetary values must be non-negative.
- Selling prices cannot be lower than unit costs.
- Foreign key relationships are validated.
- Protected deletions return HTTP 409 Conflict.
- Products and users are deactivated rather than deleted.
- Passwords are validated and securely hashed using Django's authentication mechanisms.
- Administrators cannot demote or deactivate themselves.
- Ordinary application administrators cannot modify Django superuser accounts.

PostgreSQL constraints provide the final guarantee of database integrity.

### Searching, Filtering and Pagination

List endpoints use standard page-number pagination with 20 records per page.

Example product queries:

- `/api/v1/products/?search=laptop`
- `/api/v1/products/?category=1`
- `/api/v1/products/?supplier=1`
- `/api/v1/products/?is_active=true`
- `/api/v1/products/?ordering=-selling_price`
- `/api/v1/products/?page=2`

## Authentication and Account Security

The REST API uses JWT authentication through `djangorestframework-simplejwt`. Django Admin continues to use Django's standard session authentication.

### Authentication Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/auth/token/` | Obtain access and refresh tokens |
| POST | `/api/v1/auth/token/refresh/` | Refresh and rotate tokens |
| POST | `/api/v1/auth/logout/` | Blacklist a refresh token |
| GET | `/api/v1/auth/me/` | Retrieve the authenticated user |
| POST | `/api/v1/auth/change-password/` | Change the current user's password |

### Login

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"your_username","password":"your_password"}'
```

The response contains an access token and a refresh token.

### Authenticated Requests

```bash
curl http://127.0.0.1:8000/api/v1/products/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

### Refresh Tokens

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh":"YOUR_REFRESH_TOKEN"}'
```

Refresh rotation returns a replacement refresh token and blacklists the previous token. Clients must retain the latest refresh token.

### Logout

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/logout/ \
  -H "Content-Type: application/json" \
  -d '{"refresh":"YOUR_REFRESH_TOKEN"}'
```

Logout blacklists the submitted refresh token. Previously issued access tokens remain valid until expiration unless another account security check rejects them.

### Change Password

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/change-password/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"current_password":"old_password","new_password":"new_password"}'
```

The current password is verified, and the new password is validated and securely hashed using Django.

Clients must log in again after a successful password change.

### Security Configuration

- Access token lifetime: five minutes.
- Refresh token lifetime: one day, renewed through rotation.
- Refresh token rotation and blacklisting enabled.
- Password-change token revocation enabled.
- Login throttling: ten requests per minute per identified anonymous client.
- Authorization uses the current database user's role.
- Inactive accounts cannot authenticate.

### HTTP Status Codes

| Status | Meaning |
|---|---|
| 400 | Invalid request data |
| 401 | Missing or invalid authentication |
| 403 | Insufficient permissions |
| 429 | Request rate exceeded |

## Inventory Operations

Inventory changes are performed through dedicated operation endpoints rather than direct stock balance updates.

### Inventory Endpoints

| Method | Endpoint | Required Role |
|---|---|---|
| POST | `/api/v1/stock/receive/` | ADMIN, STAFF |
| POST | `/api/v1/stock/issue/` | ADMIN, STAFF |
| POST | `/api/v1/stock/adjust/` | ADMIN |
| POST | `/api/v1/stock/transfer/` | ADMIN, STAFF |
| GET | `/api/v1/stock-levels/` | ADMIN, STAFF |
| GET | `/api/v1/stock-levels/{id}/` | ADMIN, STAFF |
| GET | `/api/v1/movements/` | ADMIN, STAFF |
| GET | `/api/v1/movements/{id}/` | ADMIN, STAFF |

All inventory endpoints require JWT authentication.

### Operation Inputs

- Receive: product, warehouse, quantity.
- Issue: product, warehouse, quantity.
- Adjust: product, warehouse, counted_quantity.
- Transfer: product, source_warehouse, destination_warehouse, quantity.

All operations accept optional reference and note fields. The authenticated user is automatically recorded as performed_by.

Receipt, issue and transfer quantities must be positive integers. Adjustment accepts the actual counted quantity, including zero.

### Example Receipt

POST `/api/v1/stock/receive/`

Authorization: Bearer ACCESS_TOKEN

Request body:

```json
{
    "product": 1,
    "warehouse": 1,
    "quantity": 100,
    "reference": "INV-001"
}
```

Successful operations return HTTP 201 with the resulting movement record. Transfers return two movement records sharing a transfer UUID.

### Response Status Codes

- 201: Stock operation completed successfully.
- 400: Invalid input or invalid stock operation.
- 401: Missing or invalid authentication.
- 403: Insufficient role permissions.
- 409: Insufficient available stock.

### Inventory Queries

Stock levels support filtering by product and warehouse.

Movements support filtering by product, warehouse and movement_type.

Both resources use page-number pagination. Movement history is ordered by creation time and ID, with recent records first.

### Transaction and Consistency Guarantees

Inventory business logic is implemented in `inventory/services.py`.

- Stock updates and movement creation execute within atomic database transactions.
- PostgreSQL row-level locking protects stock balances against concurrent read-modify-write operations.
- The product-warehouse uniqueness constraint and Django's get_or_create handle first-time stock creation.
- Transfers acquire stock locks in ascending warehouse ID order to reduce deadlock risk.
- Both transfer movements share a UUID.
- Failed transfers roll back both stock updates and movement records.
- Supported operations prevent negative stock and reject quantities exceeding the database integer limit.
- Stock levels and movement history are read-only through their direct resource APIs.
- Movement history is append-only through supported application interfaces.

## Low-stock reporting

`GET /api/v1/reports/low-stock/` is available to ADMIN and STAFF. It returns existing warehouse stock records for active products whose quantity is less than or equal to the product reorder level, including zero balances. The comparison runs in the database using a Django `F` expression. Results contain product ID, name, SKU, warehouse ID, name, quantity and reorder level. Standard pagination applies.

Filter by warehouse: `/api/v1/reports/low-stock/?warehouse=1`.

Products without a stock record in a warehouse are not included.

## Role-based access

| Capability | ADMIN | STAFF |
|---|---|---|
| Read master data | Yes | Yes |
| Manage master data | Yes | No |
| Manage user accounts | Yes | No |
| Read own profile / change own password | Yes | Yes |
| Receive, issue and transfer stock | Yes | Yes |
| Adjust stock | Yes | No |
| Read balances, movements and low-stock report | Yes | Yes |

Anonymous users cannot access business endpoints. Token acquisition, refresh, logout, API documentation and the database health check are exposed without requiring an access token; token operations still validate the submitted credentials or tokens. Application roles are separate from Django Admin privileges.

## Example inventory workflow

In Swagger UI, obtain tokens through the login endpoint and enter the access token in Authorize. As an ADMIN, create a category, product (reorder level 10) and two warehouses. Substitute the actual IDs in the following example, which assumes fresh stock records.

| Operation | Request body | Expected balance (source, destination) |
|---|---|---|
| Receive | `{"product":1,"warehouse":1,"quantity":100}` | 100, no record |
| Issue | `{"product":1,"warehouse":1,"quantity":20}` | 80, no record |
| Transfer | `{"product":1,"source_warehouse":1,"destination_warehouse":2,"quantity":30}` | 50, 30 |
| Adjust | `{"product":1,"warehouse":1,"counted_quantity":10}` | 10, 30 |

Use the operation endpoints listed above. Retrieve stock levels and movements to verify balances and the five movement records (including the two linked transfer movements). The source warehouse should appear in the low-stock report. These are illustrative expected results, not recorded production activity.

## Django Administration

Django Admin supports user, catalog and warehouse management. User management extends Django's `UserAdmin` with the application role field. Stock levels and movements are read-only through Admin. Related-object queries use `list_select_related` where applicable.

## Testing and verification

The test suite uses PostgreSQL, pytest-django and DRF APIClient. It covers database constraints, CRUD, permissions, JWT authentication, password handling, stock validation, ledger consistency, transfer rollback, concurrent stock issues and low-stock reporting.

```bash
pytest -q
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pip check
python manage.py spectacular --file /tmp/inventory-schema.yaml --validate --fail-on-warn
python manage.py check --deploy
```

### Final verification results

- Automated tests: **142 passed in 53.68s**.
- Django system check: No issues.
- Migration check: No changes detected.
- Dependency check: No broken requirements.
- OpenAPI schema validation: Zero warnings and errors.
- Deployment check: One error and five warnings, documented under production deployment requirements.

## Known limitations

- Repeated valid requests are separate operations; idempotency keys are not implemented.
- Privileged ORM or SQL writes can bypass service guarantees and ledger immutability. Bulk updates can bypass model save methods and automatic timestamps.
- Concurrent product deactivation is not serialized with stock operations.
- Consistent lock ordering reduces but does not eliminate deadlocks. Concurrency guarantees rely on PostgreSQL.
- Concurrent master-data uniqueness conflicts are not translated into friendly API errors; database constraints still enforce uniqueness.
- Python SKU normalization removes surrounding whitespace; the database Trim constraint primarily checks ordinary spaces.
- Logout does not immediately revoke issued access tokens. Simple JWT 5.5.1 may accept an old refresh token after a password change, but the resulting access token cannot authenticate.
- Login throttling is basic rate control, not comprehensive brute-force or DDoS protection.
- Low-stock reporting covers existing stock records only.
- Quantities are integers and monetary values assume a single currency.

## Production deployment requirements

Deployment is a separate step. Configure a private production secret key, PostgreSQL credentials, allowed hosts and `DEBUG=False`. Run migrations, create a superuser, configure static file serving for Admin and Swagger, and use a production WSGI server with `config.wsgi.application` instead of `runserver`.

The current local configuration intentionally retains development settings. Before production, address all six findings from `check --deploy`:

| Finding | Required action |
|---|---|
| mail.E001 | Replace the console email backend with a production-appropriate backend |
| security.W004 | Configure HSTS after verifying HTTPS |
| security.W008 | Enforce HTTPS at Django or the reverse proxy |
| security.W012 | Enable secure session cookies |
| security.W016 | Enable secure CSRF cookies |
| security.W018 | Disable DEBUG |

Configure trusted proxy settings only as appropriate to the hosting environment. Re-run deployment checks and verify the public health endpoint, authentication and static assets after deployment.

Periodically remove expired JWT blacklist and outstanding-token records:

```bash
python manage.py flushexpiredtokens
```

Passing local tests and dependency consistency checks does not establish production readiness or absence of security vulnerabilities.
