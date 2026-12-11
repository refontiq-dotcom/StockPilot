"""Routes Transporteurs / Transitaires (spec §4, §9) : CRUD + soldes calculés.

L'isolation inter-comptes est appliquée dans le repository.
Écritures : admin only. Lectures : tout utilisateur authentifié.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from pymongo.errors import DuplicateKeyError

from app.api.deps import get_current_user, require_admin, get_db
from app.core.errors import conflict, not_found
from app.models.carrier import CarrierCreate, CarrierUpdate, CarrierPublic, CarrierWithStats
from app.repositories import Database, CarrierRepository


router = APIRouter(prefix="/carriers", tags=["carriers"])


# --- Modèles de réponse ---------------------------------------------------------


class CarrierListResponse(BaseModel):
    items: list[CarrierPublic]
    total: int
    page: int
    page_size: int


class CarrierBalanceResponse(BaseModel):
    carrier_id: str
    paid_xof: float
    purchase_count: int


# --- Dépendance service ---------------------------------------------------------


def get_carrier_repo(db: Database = Depends(get_db)) -> CarrierRepository:
    return CarrierRepository(db)


# --- Routes ---------------------------------------------------------------------


@router.post(
    "",
    response_model=CarrierPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_carrier(
    data: CarrierCreate,
    current_user: dict = Depends(get_current_user),
    repo: CarrierRepository = Depends(get_carrier_repo),
):
    """Crée un transitaire (admin only)."""
    try:
        doc = await repo.create(current_user["account_id"], **data.model_dump())
    except DuplicateKeyError:
        raise conflict("Un transitaire porte déjà ce nom dans ce compte.", code="CARRIER_EXISTS")
    return CarrierPublic.from_carrier(doc)


@router.get("", response_model=CarrierListResponse)
async def list_carriers(
    active_only: bool = Query(True),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    repo: CarrierRepository = Depends(get_carrier_repo),
):
    """Liste les transitaires du compte (paginé)."""
    items = await repo.list(
        current_user["account_id"],
        active_only=active_only,
        page=page,
        page_size=page_size,
    )
    query = {"account_id": current_user["account_id"]}
    if active_only:
        query["active"] = True
    total = await repo.coll.count_documents(query)
    return CarrierListResponse(
        items=[CarrierPublic.from_carrier(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{carrier_id}", response_model=CarrierWithStats)
async def get_carrier(
    carrier_id: str,
    current_user: dict = Depends(get_current_user),
    repo: CarrierRepository = Depends(get_carrier_repo),
):
    """Détail d'un transitaire avec son solde calculé et son nb de dossiers."""
    doc = await repo.get(carrier_id, current_user["account_id"], active_only=False)
    if doc is None:
        from app.core.errors import not_found
        raise not_found("Transitaire introuvable.")
    balances = await repo.balances(current_user["account_id"], carrier_id)
    bal = balances.get(carrier_id, {"paid_xof": 0.0, "purchase_count": 0})
    public = CarrierPublic.from_carrier(doc)
    return CarrierWithStats(
        **public.model_dump(),
        purchase_count=bal["purchase_count"],
    )


@router.patch(
    "/{carrier_id}",
    response_model=CarrierPublic,
    dependencies=[Depends(require_admin)],
)
async def update_carrier(
    carrier_id: str,
    data: CarrierUpdate,
    current_user: dict = Depends(get_current_user),
    repo: CarrierRepository = Depends(get_carrier_repo),
):
    """Met à jour un transitaire (admin only)."""
    try:
        updated = await repo.update(
            carrier_id,
            current_user["account_id"],
            **data.model_dump(exclude_unset=True),
        )
    except DuplicateKeyError:
        raise conflict("Un transitaire porte déjà ce nom dans ce compte.", code="CARRIER_EXISTS")
    if updated is None:
        raise not_found("Transitaire introuvable.")
    return CarrierPublic.from_carrier(updated)


@router.delete(
    "/{carrier_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_carrier(
    carrier_id: str,
    current_user: dict = Depends(get_current_user),
    repo: CarrierRepository = Depends(get_carrier_repo),
):
    """Supprime un transitaire (admin only). Bloqué s'il a des achats liés."""
    if await repo.has_purchases(carrier_id, current_user["account_id"]):
        from app.core.errors import conflict
        raise conflict("Ce transitaire a des achats liés : suppression interdite.", code="CARRIER_HAS_PURCHASES")
    ok = await repo.delete(carrier_id, current_user["account_id"])
    if not ok:
        from app.core.errors import not_found
        raise not_found("Transitaire introuvable.")


@router.get("/{carrier_id}/balance", response_model=CarrierBalanceResponse)
async def get_carrier_balance(
    carrier_id: str,
    current_user: dict = Depends(get_current_user),
    repo: CarrierRepository = Depends(get_carrier_repo),
):
    """Solde calculé d'un transitaire (paiements XOF, nb dossiers)."""
    doc = await repo.get(carrier_id, current_user["account_id"], active_only=False)
    if doc is None:
        from app.core.errors import not_found
        raise not_found("Transitaire introuvable.")
    balances = await repo.balances(current_user["account_id"], carrier_id)
    bal = balances.get(carrier_id, {"paid_xof": 0.0, "purchase_count": 0})
    return CarrierBalanceResponse(carrier_id=carrier_id, **bal)


# Importer get_db ici pour éviter les imports circulaires
from app.api.deps import get_db