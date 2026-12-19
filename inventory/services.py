from uuid import uuid4

from django.db import transaction
from rest_framework.exceptions import ValidationError

from core.mixins import Conflict
from inventory.models import StockLevel, StockMovement


MAX_QUANTITY = 2_147_483_647


def _validate_quantity(quantity, minimum=1):
    if type(quantity) is not int:
        raise ValidationError("Quantity must be an integer.")

    if not minimum <= quantity <= MAX_QUANTITY:
        raise ValidationError(f"Quantity must be between {minimum} and {MAX_QUANTITY}.")


def _validate_product(product):
    if not product.is_active:
        raise ValidationError("Inactive products cannot be used.")


def _get_locked_stock(product, warehouse):
    stock, _ = StockLevel.objects.select_for_update().get_or_create(
        product=product,
        warehouse=warehouse,
        defaults={"quantity": 0},
    )

    return stock


def _record_movement(
    stock,
    quantity_change,
    movement_type,
    performed_by,
    reference="",
    note="",
    transfer_id=None,
):
    new_quantity = stock.quantity + quantity_change

    if new_quantity < 0:
        raise Conflict("Insufficient stock.")

    if new_quantity > MAX_QUANTITY:
        raise ValidationError("Maximum stock quantity exceeded.")

    stock.quantity = new_quantity
    stock.save()

    return StockMovement.objects.create(
        product=stock.product,
        warehouse=stock.warehouse,
        movement_type=movement_type,
        quantity_change=quantity_change,
        balance_after=new_quantity,
        performed_by=performed_by,
        reference=reference,
        note=note,
        transfer_id=transfer_id,
    )


@transaction.atomic
def receive_stock(
    product,
    warehouse,
    quantity,
    performed_by,
    reference="",
    note="",
):
    _validate_product(product)
    _validate_quantity(quantity)

    stock = _get_locked_stock(product, warehouse)

    return _record_movement(
        stock=stock,
        quantity_change=quantity,
        movement_type=StockMovement.MovementType.RECEIPT,
        performed_by=performed_by,
        reference=reference,
        note=note,
    )


@transaction.atomic
def issue_stock(
    product,
    warehouse,
    quantity,
    performed_by,
    reference="",
    note="",
):
    _validate_product(product)
    _validate_quantity(quantity)

    stock = _get_locked_stock(product, warehouse)

    return _record_movement(
        stock=stock,
        quantity_change=-quantity,
        movement_type=StockMovement.MovementType.ISSUE,
        performed_by=performed_by,
        reference=reference,
        note=note,
    )


@transaction.atomic
def adjust_stock(
    product,
    warehouse,
    counted_quantity,
    performed_by,
    reference="",
    note="",
):
    _validate_product(product)
    _validate_quantity(counted_quantity, minimum=0)

    stock = _get_locked_stock(product, warehouse)

    quantity_change = counted_quantity - stock.quantity

    if quantity_change == 0:
        raise ValidationError("Adjustment does not change stock.")

    return _record_movement(
        stock=stock,
        quantity_change=quantity_change,
        movement_type=StockMovement.MovementType.ADJUSTMENT,
        performed_by=performed_by,
        reference=reference,
        note=note,
    )


@transaction.atomic
def transfer_stock(
    product,
    source_warehouse,
    destination_warehouse,
    quantity,
    performed_by,
    reference="",
    note="",
):
    _validate_product(product)
    _validate_quantity(quantity)

    if source_warehouse.pk == destination_warehouse.pk:
        raise ValidationError("Source and destination warehouses must be different.")

    # Always acquire locks in ascending warehouse ID order.
    if source_warehouse.pk < destination_warehouse.pk:
        source_stock = _get_locked_stock(product, source_warehouse)
        destination_stock = _get_locked_stock(product, destination_warehouse)
    else:
        destination_stock = _get_locked_stock(product, destination_warehouse)
        source_stock = _get_locked_stock(product, source_warehouse)

    transfer_id = uuid4()

    outgoing_movement = _record_movement(
        stock=source_stock,
        quantity_change=-quantity,
        movement_type=StockMovement.MovementType.TRANSFER_OUT,
        performed_by=performed_by,
        reference=reference,
        note=note,
        transfer_id=transfer_id,
    )

    incoming_movement = _record_movement(
        stock=destination_stock,
        quantity_change=quantity,
        movement_type=StockMovement.MovementType.TRANSFER_IN,
        performed_by=performed_by,
        reference=reference,
        note=note,
        transfer_id=transfer_id,
    )

    return outgoing_movement, incoming_movement
