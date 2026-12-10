from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator


class InventoryTransactionCreate(BaseModel):
    medicine_batch_id: str
    change_quantity: int
    reason: str = Field(min_length=3, max_length=255)

    @field_validator("change_quantity")
    @classmethod
    def must_be_non_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("change_quantity cannot be 0")
        return value


class MedicineBatchOut(BaseModel):
    id: str
    medicine_item_id: str
    batch_reference: str
    quantity: int
    expiry_date: date
    storage_location: str
    is_expiring_soon: bool
    is_expired: bool
    updated_at: datetime


class MedicineItemOut(BaseModel):
    id: str
    item_name: str
    strength_or_form: str
    unit: str
    reorder_threshold: int
    is_active: bool
    total_quantity: int
    is_low_stock: bool
    has_expiring_soon: bool
    has_expired: bool
    batches: list[MedicineBatchOut] = []


class InventoryTransactionOut(BaseModel):
    id: str
    medicine_batch_id: str
    change_quantity: int
    resulting_quantity: int
    reason: str
    performed_by: str | None
    created_at: datetime
