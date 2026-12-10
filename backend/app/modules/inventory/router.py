from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.responses import success_response
from app.modules.auth.dependencies import get_current_user
from app.modules.inventory.schemas import InventoryTransactionCreate
from app.modules.inventory.service import (
    adjust_inventory_stock,
    get_inventory_item,
    list_inventory_items,
)
from app.modules.users.models import User

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("/items")
def get_items(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = list_inventory_items(db, current_user, limit=limit, offset=offset)
    return success_response(items, meta={"total": total, "limit": limit, "offset": offset})


@router.get("/items/{item_id}")
def get_item_detail(
    item_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(get_inventory_item(db, current_user, item_id))


@router.post("/transactions", status_code=status.HTTP_201_CREATED)
def post_transaction(
    payload: InventoryTransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return success_response(adjust_inventory_stock(db, current_user, payload))
