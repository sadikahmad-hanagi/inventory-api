#Inventory API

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

## Django Administration

Django Admin supports catalog and warehouse management.

StockLevel and StockMovement are read-only through the
administration interface, preventing independent manual
changes to inventory balances and movement history.

Related-object queries are optimized using list_select_related.

## Automated Testing

The project uses pytest and pytest-django with PostgreSQL.

The model test suite covers:

- Model creation and persistence.
- Database uniqueness and check constraints.
- SKU normalization.
- Monetary validation and boundary values.
- Timestamp behavior.
- Multi-warehouse inventory relationships.
- Stock movement types and quantity signs.
- Transfer identifier requirements.
- Relationship deletion protection.

Run the complete test suite:

```bash
pytest -q
```

## Current Limitations and Planned Work

The current database layer enforces row-level integrity
but does not yet implement complete inventory operations.

The following functionality is reserved for subsequent stages:

- Transactional inventory service layer.
- Atomic stock receipts, issues, adjustments, and transfers.
- Concurrent stock update protection.
- Stock balance and movement ledger synchronization.
- Transfer pair consistency enforcement.
- REST API endpoints.
- API authentication and role-based authorization.

Stock movement immutability is currently enforced through
Django Admin restrictions, not database-level append-only
permissions or triggers.

Django model save methods and automatic update timestamps
can be bypassed by bulk updates and direct SQL.

Python SKU normalization removes surrounding whitespace,
while PostgreSQL's Trim-based constraint primarily checks
ordinary spaces.

## REST API

The application exposes versioned REST endpoints under `/api/v1/` using Django REST Framework.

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

### Role-Based Access Control

- ADMIN: Read and manage master data and user accounts.
- STAFF: Read master data and retrieve their own account information.
- Anonymous users: No access to business endpoints.
- Both authenticated roles can access the current-user endpoint.
- Application roles are independent of Django framework privileges.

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

### Known Security Limitations

- Logout does not immediately revoke previously issued access tokens.
- Simple JWT 5.5.1 may accept an otherwise valid refresh token issued before a password change, but the resulting access token cannot authenticate.
- DRF throttling provides basic request-rate control, not comprehensive brute-force or DDoS protection.
- HTTPS is required for secure token transmission in production.

Expired outstanding and blacklisted token records can be removed periodically using:

```bash
python manage.py flushexpiredtokens
```

### Testing

Authentication and security behavior are tested using pytest and DRF APIClient with actual JWTs.

Run authentication tests:

```bash
pytest -q accounts/test_auth.py
```

Run the complete regression suite:

```bash
pytest -q
```

### API Testing

The project uses pytest, pytest-django and DRF APIClient to test API behavior, business validation, access control, password handling and database integrity.

Run the automated test suite:


pytest -q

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

### Known Limitations

- Inventory consistency depends on stock changes passing through the supported service functions.
- Direct database or ORM modifications can bypass application-level guarantees.
- Repeated valid requests are treated as separate stock operations; idempotency keys are not implemented.
- Consistent lock ordering reduces deadlock risk but does not eliminate every possible database deadlock.
- Concurrent product deactivation is not independently serialized with stock operations.
- Concurrency guarantees rely on PostgreSQL transaction and row-locking behavior.

### Inventory Testing

Run the inventory operation tests:

```bash
pytest -q inventory/tests/test_operations.py
```

Run the complete regression suite:

```bash
pytest -q
```

The inventory tests cover stock operations, validation, ledger consistency, permissions, transfer rollback and concurrent stock issues.