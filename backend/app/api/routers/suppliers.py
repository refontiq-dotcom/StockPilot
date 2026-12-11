"""Routes Fournisseurs (spec §3) : CRUD + soldes calculés.

L'isolation inter-comptes est appliquée dans le repository.
Écritures : admin only (règle produits). Lectures : tout utilisateur authentifié.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_current_user, require_admin, get_db
from app.models.supplier import SupplierCreate, SupplierUpdate, SupplierPublic, SupplierWithStats
from app.repositories import Database, SupplierRepository


router = APIRouter(prefix="/suppliers", tags=["suppliers"])


# --- Modèles de réponse ---------------------------------------------------------


class SupplierListResponse(BaseModel):
    items: list[SupplierPublic]
    total: int
    page: int
    page_size: int


class SupplierBalanceResponse(BaseModel):
    supplier_id: str
    purchased_xof: float
    paid_xof: float
    due_xof: float
    purchase_count: int


# --- Dépendance service ---------------------------------------------------------


def get_supplier_repo(db: Database = Depends(get_db)) -> SupplierRepository:
    return SupplierRepository(db)


# --- Routes ---------------------------------------------------------------------


@router.post(
    "",
    response_model=SupplierPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_supplier(
    data: SupplierCreate,
    current_user: dict = Depends(get_current_user),
    repo: SupplierRepository = Depends(get_supplier_repo),
):
    """Crée un fournisseur (admin only)."""
    doc = await repo.create(current_user["account_id"], **data.model_dump())
    return SupplierPublic.from_supplier(doc)


@router.get("", response_model=SupplierListResponse)
async def list_suppliers(
    active_only: bool = Query(True),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    repo: SupplierRepository = Depends(get_supplier_repo),
):
    """Liste les fournisseurs du compte (paginé)."""
    # Note: SupplierRepository.list ne renvoie pas le total — on fait un count séparé
    items = await repo.list(
        current_user["account_id"],
        active_only=active_only,
        page=page,
        page_size=page_size,
    )
    # Pour le total, on doit requêter séparément (repository n'expose pas count)
    query = {"account_id": current_user["account_id"]}
    if active_only:
        query["active"] = True
    total = await repo.coll.count_documents(query)
    return SupplierListResponse(
        items=[SupplierPublic.from_supplier(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{supplier_id}", response_model=SupplierWithStats)
async def get_supplier(
    supplier_id: str,
    current_user: dict = Depends(get_current_user),
    repo: SupplierRepository = Depends(get_supplier_repo),
):
    """Détail d'un fournisseur avec son solde calculé et son nb d'achats."""
    doc = await repo.get(supplier_id, current_user["account_id"], active_only=False)
    if doc is None:
        from app.core.errors import not_found
        raise not_found("Fournisseur introuvable.")
    balances = await repo.balances(current_user["account_id"], supplier_id)
    bal = balances.get(supplier_id, {"purchased_xof": 0.0, "paid_xof": 0.0, "due_xof": 0.0, "purchase_count": 0})
    public = SupplierPublic.from_supplier(doc)
    return SupplierWithStats(
        **public.model_dump(),
        purchase_count=bal["purchase_count"],
    )


@router.patch(
    "/{supplier_id}",
    response_model=SupplierPublic,
    dependencies=[Depends(require_admin)],
)
async def update_supplier(
    supplier_id: str,
    data: SupplierUpdate,
    current_user: dict = Depends(get_current_user),
    repo: SupplierRepository = Depends(get_supplier_repo),
):
    """Met à jour un fournisseur (admin only)."""
    updated = await repo.update(
        supplier_id,
        current_user["account_id"],
        **data.model_dump(exclude_unset=True),
    )
    if updated is None:
        from app.core.errors import not_found
        raise not_found("Fournisseur introuvable.")
    return SupplierPublic.from_supplier(updated)


@router.delete(
    "/{supplier_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_supplier(
    supplier_id: str,
    current_user: dict = Depends(get_current_user),
    repo: SupplierRepository = Depends(get_supplier_repo),
):
    """Supprime un fournisseur (admin only). Bloqué s'il a des achats liés."""
    if await repo.has_purchases(supplier_id, current_user["account_id"]):
        from app.core.errors import conflict
        raise conflict("Ce fournisseur a des achats liés : suppression interdite.", code="SUPPLIER_HAS_PURCHASES")
    ok = await repo.delete(supplier_id, current_user["account_id"])
    if not ok:
        from app.core.errors import not_found
        raise not_found("Fournisseur introuvable.")


@router.get("/{supplier_id}/balance", response_model=SupplierBalanceResponse)
async def get_supplier_balance(
    supplier_id: str,
    current_user: dict = Depends(get_current_user),
    repo: SupplierRepository = Depends(get_supplier_repo),
):
    """Solde calculé d'un fournisseur (achats XOF, paiements XOF, dû)."""
    # Vérifie que le fournisseur existe
    doc = await repo.get(supplier_id, current_user["account_id"], active_only=False)
    if doc is None:
        from app.core.errors import not_found
        raise not_found("Fournisseur introuvable.")
    balances = await repo.balances(current_user["account_id"], supplier_id)
    bal = balances.get(supplier_id, {"purchased_xof": 0.0, "paid_xof": 0.0, "due_xof": 0.0, "purchase_count": 0})
    return SupplierBalanceResponse(supplier_id=supplier_id, **bal)


# Importer get_db ici pour éviter les imports circulaires
from app.api.deps import get_db