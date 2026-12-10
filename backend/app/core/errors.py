"""Erreurs métier et gestion uniformisée des exceptions FastAPI.

Chaque erreur renvoyée à l'API a la forme :
    { "detail": "message lisible", "code": "IDENTIFIANT_STABLE" }

Le front réagit sur `code`, jamais sur le texte de `detail`.
"""

import logging
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("app")


class ApiError(Exception):
    """Erreur métier connue : statut et code stables."""

    def __init__(self, message: str, *, code: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.code = code
        self.status_code = status_code

    def to_body(self) -> dict:
        return {"detail": self.message, "code": self.code}


# --- Erreurs métier pré-définies -------------------------------------------

def not_found(message: str = "Ressource introuvable") -> ApiError:
    return ApiError(message, code="NOT_FOUND", status_code=status.HTTP_404_NOT_FOUND)


def forbidden(message: str = "Accès refusé") -> ApiError:
    return ApiError(message, code="FORBIDDEN", status_code=status.HTTP_403_FORBIDDEN)


def conflict(message: str, code: str = "CONFLICT") -> ApiError:
    return ApiError(message, code=code, status_code=status.HTTP_409_CONFLICT)


def unauthorized(message: str = "Non authentifié") -> ApiError:
    return ApiError(message, code="UNAUTHORIZED", status_code=status.HTTP_401_UNAUTHORIZED)


def too_many_attempts(message: str = "Trop de tentatives. Réessayez plus tard.") -> ApiError:
    return ApiError(message, code="TOO_MANY_ATTEMPTS", status_code=status.HTTP_429_TOO_MANY_REQUESTS)


# --- Handlers FastAPI --------------------------------------------------------

def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_body())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # 422 avec un résumé stable, sans déverser l'intégralité de l'excuse brute.
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(loc) for loc in first.get("loc", ()))
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": f"Donnée invalide : {field} ({first.get('msg', 'contrainte non satisfaite')})",
                "code": "VALIDATION_ERROR",
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        # File d'exception dans les logs serveur uniquement, jamais dans la réponse.
        logger.exception("Erreur non gérée sur %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Erreur interne du serveur", "code": "INTERNAL"},
        )
