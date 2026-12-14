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
