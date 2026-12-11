"""Routes Achats (spec §5, §7, §8) : CRUD, gestion des dépenses et paiements.

Écritures : admin only. Lectures : tout utilisateur authentifié.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import get_current_user, require_admin, get_db
from app.models.purchase import (
    Purchase,
    PurchaseCreate,
    PurchasePublic,
    PurchaseStatus,
    PurchaseUpdate,
)
from app.models.purchase_expense import PurchaseExpenseCreate
from app.models.purchase_payment import PurchasePaymentCreate
from app.repositories import Database, PurchaseRepository, PurchaseExpenseRepository, PurchasePaymentRepository


router = APIRouter(prefix="/purchases", tags=["purchases"])


# --- Modèles de réponse ---------------------------------------------------------


class PurchaseListResponse(BaseModel):
    items: list[PurchasePublic]
    total: int
    page: int
    page_size: int


# --- Dépendances services ---------------------------------------------------------


def get_purchase_repo(db: Database = Depends(get_db)) -> PurchaseRepository:
    return PurchaseRepository(db)


def get_expense_repo(db: Database = Depends(get_db)) -> PurchaseExpenseRepository:
    return PurchaseExpenseRepository(db)


def get_payment_repo(db: Database = Depends(get_db)) -> PurchasePaymentRepository:
    return PurchasePaymentRepository(db)


# --- Routes ---------------------------------------------------------------------


@router.post(
    "",
    response_model=PurchasePublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_purchase(
    data: PurchaseCreate,
    current_user: dict = Depends(get_current_user),
    purchase_repo: PurchaseRepository = Depends(get_purchase_repo),
    expense_repo: PurchaseExpenseRepository = Depends(get_expense_repo),
    payment_repo: PurchasePaymentRepository = Depends(get_payment_repo),
    currency_repo=None,  # will be set inline
):
    """Crée un achat (+ dépenses/paiements éventuels) en statut `ordered`."""
    from app.core.errors import not_found
    from app.services.purchase_service import PurchaseService

    service = PurchaseService(current_user.db) if hasattr(current_user, "db") else None

    # On utilise le service existant
    from app.main import app
    db = app.state.db
    service = PurchaseService(db)

    result = await service.create(
        current_user["account_id"],
        current_user["_id"],
        data,
    )
    return result


@router.get("", response_model=PurchaseListResponse)
async def list_purchases(
    status: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    supplier_id: Optional[str] = Query(None),
    currency: Optional[str] = Query(None),
    from_date=None,
    to_date=None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    purchase_repo: PurchaseRepository = Depends(get_purchase_repo),
):
    """Liste les achats du compte (paginé)."""
    from app.core.errors import not_found

    docs, total = await purchase_repo.list(
        current_user["account_id"],
        status=status,
        type=type,
        supplier_id=supplier_id,
        currency=currency,
        from_date=from_date,
        to_date=to_date,
        page=page,
        page_size=page_size,
    )
    return PurchaseListResponse(
        items=docs,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{purchase_id}", response_model=PurchasePublic)
async def get_purchase(
    purchase_id: str,
    current_user: dict = Depends(get_current_user),
    purchase_repo: PurchaseRepository = Depends(get_purchase_repo),
):
    """Détail d'un achat avec champs calculés."""
    from app.core.errors import not_found

    doc = await purchase_repo.get(purchase_id, current_user["account_id"])
    if doc is None:
        raise not_found("Achat introuvable.")
    # On utilise le service pour les champs calculés
    from app.services import PurchaseService
    from app.main import app
    svc = PurchaseService(app.state.db)
    return await svc.get(current_user["account_id"], purchase_id)


@router.post(
    "/{purchase_id}/expenses",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_purchase_expense(
    purchase_id: str,
    data: PurchaseExpenseCreate,
    current_user: dict = Depends(get_current_user),
    expense_repo: PurchaseExpenseRepository = Depends(get_expense_repo),
    purchase_repo: PurchaseRepository = Depends(get_purchase_repo),
):
    """Ajoute une dépense à un achat (admin only)."""
    from app.core.errors import conflict, not_found

    # Vérifier que l'achat existe
    purchase = await purchase_repo.get(purchase_id, current_user["account_id"])
    if purchase is None:
        raise not_found("Achat introuvable.")

    # Vérifier que l'achat n'est pas annulé
    if purchase.get("status") == PurchaseStatus.CANCELLED.value:
        raise conflict("Cet achat est annulé : dépenses impossibles.", code="PURCHASE_CANCELLED")

    # Vérifier qu'il y a déjà une réception validée
    from app.repositories.receptions import ReceptionRepository
    from app.services.reception_service import ReceptionService
    from app.main import app
    rs = ReceptionService(app.state.db)
    receptions = await rs.list_for_purchase(purchase_id, current_user["account_id"])
    if any(r.get("status") == "validated" for r in receptions):
        raise conflict("Impossible d'ajouter des dépenses à une réception validée.", code="RECEPTION_VALIDATED")

    # On utilise le service existant
    from app.services.purchase_expense_service import PurchaseExpenseService
    from app.main import app
    ps = PurchaseExpenseService(app.state.db)

    result = await ps.create(
        current_user["account_id"],
        purchase_id,
        data,
    )
    return result


@router.post(
    "/{purchase_id}/payments",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_purchase_payment(
    purchase_id: str,
    data: PurchasePaymentCreate,
    current_user: dict = Depends(get_current_user),
    payment_repo: PurchasePaymentRepository = Depends(get_payment_repo),
    purchase_repo: PurchaseRepository = Depends(get_purchase_repo),
):
    """Ajoute un paiement à un achat (admin only)."""
    from app.core.errors import conflict, not_found

    # Vérifier que l'achat existe
    purchase = await purchase_repo.get(purchase_id, current_user["account_id"])
    if purchase is None:
        raise not_found("Achat introuvable.")

    # Vérifier que l'achat n'est pas annulé
    if purchase.get("status") == PurchaseStatus.CANCELLED.value:
        raise conflict("Cet achat est annulé : paiements impossibles.", code="PURCHASE_CANCELLED")

    # Vérifier que l'achat n'est pas entièrement réceptionné
    if purchase.get("status") == PurchaseStatus.RECEIVED.value:
        raise conflict("Cet achat est entièrement réceptionné : paiements impossibles.", code="PURCHASE_RECEIVED")

    # On utilise le service existant
    from app.services.purchase_payment_service import PurchasePaymentService
    from app.main import app
    ps = PurchasePaymentService(app.state.db)

    result = await ps.create(
        current_user["account_id"],
        purchase_id,
        current_user["_id"],
        data,
    )
    return result


@router.post(
    "/{purchase_id}/cancel",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def cancel_purchase(
    purchase_id: str,
    current_user: dict = Depends(get_current_user),
    purchase_repo: PurchaseRepository = Depends(get_purchase_repo),
):
    """Annule un achat (admin only)."""
    from app.core.errors import conflict, not_found
    from app.services.purchase_service import PurchaseService
    from app.main import app
    svc = PurchaseService(app.state.db)

    result = await svc.cancel(current_user["account_id"], purchase_id)
    return result


@router.post(
    "/{purchase_id}/regularize-expenses",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def regularize_purchase_expenses(
    purchase_id: str,
    current_user: dict = Depends(get_current_user),
    expense_repo: PurchaseExpenseRepository = Depends(get_expense_repo),
    purchase_repo: PurchaseRepository = Depends(get_purchase_repo),
):
    """Regularise les dépenses d'un achat."""
    from app.core.errors import not_found

    purchase = await purchase_repo.get(purchase_id, current_user["account_id"])
    if purchase is None:
        raise not_found("Achat introuvable.")
    # TODO: implémenter la régularisation des dépenses
    return {"detail": "Non implémenté pour l'instant"}