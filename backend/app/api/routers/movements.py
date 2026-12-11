"""Routes mouvements de stock (entrées/sorties + historique)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_current_user, get_movement_service
from app.models.movement import Movement, MovementCreate, MovementType
from app.services.movement_service import MovementService

router = APIRouter(prefix="/movements", tags=["movements"])


class MovementListResponse(BaseModel):
    items: list[Movement]
    total: int
    page: int
    page_size: int


@router.post("", response_model=Movement, status_code=status.HTTP_201_CREATED)
async def create_movement(
    payload: MovementCreate,
    service: MovementService = Depends(get_movement_service),
    current_user: dict = Depends(get_current_user),
):
    return await service.create(
        account_id=current_user["account_id"],
        user_id=current_user["_id"],
        product_id=payload.product_id,
        movement_type=payload.movement_type,
        quantity=payload.quantity,
        reason=payload.reason,
    )


@router.get("", response_model=MovementListResponse)
async def list_movements(
    product_id: Optional[str] = Query(None, description="Filtrer par produit"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: MovementService = Depends(get_movement_service),
    current_user: dict = Depends(get_current_user),
):
    if product_id:
        items, total = await service.list_for_product(
            product_id, current_user["account_id"], page=page, page_size=page_size
        )
    else:
        # Sans product_id, on liste les derniers mouvements du compte
        items = await service.list_recent(current_user["account_id"], limit=page_size)
        total = len(items)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{product_id}", response_model=MovementListResponse)
async def get_movements_for_product(
    product_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: MovementService = Depends(get_movement_service),
    current_user: dict = Depends(get_current_user),
):
    items, total = await service.list_for_product(
        product_id, current_user["account_id"], page=page, page_size=page_size
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}
