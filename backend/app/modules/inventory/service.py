from datetime import timedelta

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import UserRole
from app.core.responses import AppError
from app.core.time import ensure_utc, utc_now
from app.modules.audit.service import record_audit_event
from app.modules.inventory.models import InventoryTransaction, MedicineBatch, MedicineItem
from app.modules.inventory.schemas import (
    InventoryTransactionCreate,
    InventoryTransactionOut,
    MedicineBatchOut,
    MedicineItemOut,
)
from app.modules.users.models import User

INVENTORY_READ_ROLES = {
    UserRole.RESOURCE_MANAGER,
    UserRole.ADMIN,
    UserRole.DOCTOR,
    UserRole.NURSE,
}


def _serialize_item(db: Session, item: MedicineItem, *, include_batches: bool = True) -> dict:
    settings = get_settings()
    today = utc_now().date()
    warning_cutoff = today + timedelta(days=settings.inventory_expiry_warning_days)

    batch_rows = db.scalars(
        select(MedicineBatch)
        .where(MedicineBatch.medicine_item_id == item.id)
        .order_by(MedicineBatch.expiry_date.asc())
    ).all()

    total_qty = sum(b.quantity for b in batch_rows)
    batches_out: list[MedicineBatchOut] = []
    has_expiring = False
    has_expired = False

    for b in batch_rows:
        is_expired = b.quantity > 0 and b.expiry_date <= today
        is_expiring = b.quantity > 0 and not is_expired and b.expiry_date <= warning_cutoff
        if is_expired:
            has_expired = True
        if is_expiring:
            has_expiring = True
        if include_batches:
            batches_out.append(
                MedicineBatchOut(
                    id=b.id,
                    medicine_item_id=b.medicine_item_id,
                    batch_reference=b.batch_reference,
                    quantity=b.quantity,
                    expiry_date=b.expiry_date,
                    storage_location=b.storage_location,
                    is_expiring_soon=is_expiring,
                    is_expired=is_expired,
                    updated_at=ensure_utc(b.updated_at),
                )
            )

    return MedicineItemOut(
        id=item.id,
        item_name=item.item_name,
        strength_or_form=item.strength_or_form,
        unit=item.unit,
        reorder_threshold=item.reorder_threshold,
        is_active=item.is_active,
        total_quantity=total_qty,
        is_low_stock=total_qty <= item.reorder_threshold,
        has_expiring_soon=has_expiring,
        has_expired=has_expired,
        batches=batches_out,
    ).model_dump(mode="json")


def list_inventory_items(db: Session, current_user: User, limit: int = 50, offset: int = 0) -> tuple[list[dict], int]:
    if UserRole(current_user.role) not in INVENTORY_READ_ROLES:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot view medicine inventory.")

    rows = db.scalars(select(MedicineItem).order_by(MedicineItem.item_name.asc())).all()
    total = len(rows)
    return [_serialize_item(db, item) for item in rows[offset : offset + limit]], total


def get_inventory_item(db: Session, current_user: User, item_id: str) -> dict:
    if UserRole(current_user.role) not in INVENTORY_READ_ROLES:
        raise AppError(status.HTTP_403_FORBIDDEN, "FORBIDDEN", "You cannot view medicine inventory.")

    item = db.get(MedicineItem, item_id)
    if not item:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Medicine item not found.")
    return _serialize_item(db, item, include_batches=True)


def adjust_inventory_stock(
    db: Session,
    current_user: User,
    payload: InventoryTransactionCreate,
) -> dict:
    if UserRole(current_user.role) not in {UserRole.RESOURCE_MANAGER, UserRole.ADMIN}:
        raise AppError(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "Only resource managers or admins can record inventory adjustments.",
        )

    batch = db.get(MedicineBatch, payload.medicine_batch_id)
    if not batch:
        raise AppError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Medicine batch not found.")

    new_qty = batch.quantity + payload.change_quantity
    if new_qty < 0:
        raise AppError(
            status.HTTP_400_BAD_REQUEST,
            "NEGATIVE_STOCK_FORBIDDEN",
            f"Adjustment would result in negative stock ({new_qty}).",
        )

    batch.quantity = new_qty
    batch.updated_at = utc_now()

    txn = InventoryTransaction(
        medicine_batch_id=batch.id,
        change_quantity=payload.change_quantity,
        reason=payload.reason.strip(),
        performed_by=current_user.id,
        created_at=utc_now(),
    )
    db.add(txn)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="inventory.adjusted",
        entity_type="medicine_batch",
        entity_id=batch.id,
        metadata={
            "change_quantity": payload.change_quantity,
            "resulting_quantity": new_qty,
            "reason": txn.reason,
        },
    )
    db.commit()
    db.refresh(txn)
    return InventoryTransactionOut(
        id=txn.id,
        medicine_batch_id=txn.medicine_batch_id,
        change_quantity=txn.change_quantity,
        resulting_quantity=new_qty,
        reason=txn.reason,
        performed_by=txn.performed_by,
        created_at=ensure_utc(txn.created_at),
    ).model_dump(mode="json")
