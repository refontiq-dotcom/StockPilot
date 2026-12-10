"""Routes d'authentification (inscription, connexion)."""

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from app.api.deps import get_auth_service, get_current_user
from app.models.user import Login, Register
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenResponse(BaseModel):
    token: str
    user: dict


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: Register, service: AuthService = Depends(get_auth_service)):
    return await service.register(
        account_name=payload.account_name,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: Login, service: AuthService = Depends(get_auth_service)):
    return await service.login(email=payload.email, password=payload.password)


@router.get("/me", response_model=dict)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Vérification de session : renvoie les infos de l'utilisateur connecté."""
    return {
        "id": current_user["id"],
        "account_id": current_user["account_id"],
        "full_name": current_user["full_name"],
        "email": current_user["email"],
        "role": current_user["role"],
    }
