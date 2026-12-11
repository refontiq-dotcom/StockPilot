"""Dépendances FastAPI (injection de services, utilisateur courant).

Ces dépendances isolent la logique d'accès à la base, d'authentification et
d'autorisation des routes.
"""

from typing import Optional

from fastapi import Depends, Header, HTTPException, status

from app.config import settings
from app.core.security import decode_access_token
from app.repositories import Database, UserRepository
from app.services import (
    AuthService,
    CategoryService,
    DashboardService,
    ImportService,
    MovementService,
    ProductService,
    PurchaseExpenseService,
    PurchasePaymentService,
    PurchaseService,
    ReceptionService,
)


async def get_db() -> Database:
    """Dépendance base de données (yield pour gestion du cycle de vie si besoin)."""
    # Le client Mongo est attaché à l'app state au démarrage (main.py).
    # Cette dépendance ne fait que l'exposer.
    from app.main import app

    return app.state.db


async def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Database = Depends(get_db),
) -> dict:
    """Extrait et valide le JWT, renvoie le document utilisateur complet (avec rôle)."""
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token manquant")
    token = authorization.split(" ", 1)[1]
    try:
        payload = decode_access_token(token)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalide ou expiré")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalide (sub manquant)")

    user = await UserRepository(db).get(user_id)
    if user is None or not user.get("active", True):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utilisateur introuvable ou inactif")

    return user


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    """Dépendance pour routes admin-only."""
    if current_user.get("role") != "admin":
        from app.core.errors import forbidden
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=forbidden().to_body()["detail"])
    return current_user


# --- Services en dépendances -------------------------------------------------


def get_auth_service(db: Database = Depends(get_db)) -> AuthService:
    return AuthService(db)


def get_product_service(db: Database = Depends(get_db)) -> ProductService:
    return ProductService(db)


def get_category_service(db: Database = Depends(get_db)) -> CategoryService:
    return CategoryService(db)


def get_movement_service(db: Database = Depends(get_db)) -> MovementService:
    return MovementService(db)


def get_dashboard_service(db: Database = Depends(get_db)) -> DashboardService:
    return DashboardService(db)


def get_purchase_service(db: Database = Depends(get_db)) -> PurchaseService:
    return PurchaseService(db)


def get_purchase_expense_service(db: Database = Depends(get_db)) -> PurchaseExpenseService:
    return PurchaseExpenseService(db)


def get_purchase_payment_service(db: Database = Depends(get_db)) -> PurchasePaymentService:
    return PurchasePaymentService(db)


def get_reception_service(db: Database = Depends(get_db)) -> ReceptionService:
    return ReceptionService(db)


def get_import_service(db: Database = Depends(get_db)) -> ImportService:
    return ImportService(db)
