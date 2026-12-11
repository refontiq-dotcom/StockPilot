"""Routes Réceptions (spec §10, §11, §12) : CRUD + validation + régularisation."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_current_user, get_db, require_admin
from app.models.reception import (
    CostHistoryEntry,
    Reception,
    ReceptionCreate,
    ReceptionRegularization,
    ReceptionStatus,
)
from app.repositories import Database
from app.services.reception_service import ReceptionService


router = APIRouter(prefix="/receptions", tags=["receptions"])


class ReceptionListResponse(BaseModel):
    items: list[Reception]
    total: int
    page: int
    page_size: int


class ReceptionCreateRequest(ReceptionCreate):
    purchase_id: str


def get_reception_service(db: Database = Depends(get_db)) -> ReceptionService:
    return ReceptionService(db)


@router.get("", response_model=ReceptionListResponse)
async def list_receptions(
    purchase_id: Optional[str] = Query(None),
    status_filter: Optional[ReceptionStatus] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    service: ReceptionService = Depends(get_reception_service),
):
    """Liste les réceptions du compte (paginé)."""
    items, total = await service.list(
        current_user["account_id"],
        purchase_id=purchase_id,
        status=status_filter.value if status_filter else None,
        page=page,
        page_size=page_size,
    )
    return ReceptionListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/from-purchase/{purchase_id}")
async def get_receivable_lines(
    purchase_id: str,
    current_user: dict = Depends(get_current_user),
    service: ReceptionService = Depends(get_reception_service),
):
    """Retourne les lignes d'un achat avec les quantités commandées et restantes à recevoir."""
    account_id = current_user["account_id"]
    purchase = await service._purchase(purchase_id, account_id)
    await service._assert_receivable(purchase)
    already_by_line = await service._validated_received_by_line(purchase_id, account_id)
    lines = []
    for idx, line in enumerate(purchase.get("lines", [])):
        ordered = int(line["quantity"])
        already = int(already_by_line.get(idx, 0))
        remaining = max(0, ordered - already)
        lines.append(
            {
                "line_index": idx,
                "product_id": str(line["product_id"]),
                "ordered_quantity": ordered,
                "already_received_quantity": already,
                "remaining_quantity": remaining,
            }
        )
    return {"purchase_id": purchase_id, "reference": purchase.get("reference"), "lines": lines}


@router.get("/{reception_id}", response_model=Reception)
async def get_reception(
    reception_id: str,
    current_user: dict = Depends(get_current_user),
    service: ReceptionService = Depends(get_reception_service),
):
    """Détail d'une réception."""
    return await service.get(current_user["account_id"], reception_id)


@router.post(
    "",
    response_model=Reception,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_reception(
    data: ReceptionCreateRequest,
    current_user: dict = Depends(get_current_user),
    service: ReceptionService = Depends(get_reception_service),
):
    """Crée une réception pour un achat (admin only)."""
    reception_data = ReceptionCreate(
        received_at=data.received_at,
        lines=data.lines,
        notes=data.notes,
        validate_now=data.validate_now,
    )
    return await service.create(
        current_user["account_id"],
        current_user["_id"],
        data.purchase_id,
        reception_data,
    )


@router.post(
    "/{reception_id}/validate",
    response_model=Reception,
    dependencies=[Depends(require_admin)],
)
async def validate_reception(
    reception_id: str,
    current_user: dict = Depends(get_current_user),
    service: ReceptionService = Depends(get_reception_service),
):
    """Valide une réception en attente et met à jour le stock + CMP (admin only)."""
    return await service.validate(
        current_user["account_id"],
        current_user["_id"],
        reception_id,
    )


@router.post(
    "/{reception_id}/cancel",
    response_model=Reception,
    dependencies=[Depends(require_admin)],
)
async def cancel_reception(
    reception_id: str,
    current_user: dict = Depends(get_current_user),
    service: ReceptionService = Depends(get_reception_service),
):
    """Annule une réception en attente (admin only)."""
    return await service.cancel(
        current_user["account_id"],
        current_user["_id"],
        reception_id,
    )


@router.post(
    "/{reception_id}/regularize",
    response_model=CostHistoryEntry,
    dependencies=[Depends(require_admin)],
)
async def regularize_reception(
    reception_id: str,
    data: ReceptionRegularization,
    current_user: dict = Depends(get_current_user),
    service: ReceptionService = Depends(get_reception_service),
):
    """Régularise le coût d'acquisition d'une réception validée (admin only)."""
    return await service.regularize(
        current_user["account_id"],
        current_user["_id"],
        reception_id,
        data,
    )
