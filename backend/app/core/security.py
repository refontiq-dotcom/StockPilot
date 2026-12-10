"""Hachage de mots de passe (Argon2id) et jetons JWT.

Ce module ne connaît ni FastAPI ni MongoDB : il est testable seul.
"""

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from datetime import datetime, timezone

from app.config import settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hache un mot de passe en clair avec Argon2id. Le clair ne doit jamais être loggé."""
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerificationError:
        return False


def create_access_token(user_id: str, account_id: str, role: str) -> str:
    """Génère un JWT signé, avec expiration (architecture §6 : 60 min par défaut).

    Les claims sont des strings (contrat du JWT) : on normalise en amont, car
    les documents bruts de Mongo peuvent encore porter des ObjectId.
    """
    now = int(datetime.now(timezone.utc).timestamp())
    payload = {
        "sub": str(user_id),
        "account_id": str(account_id),
        "role": role,
        "iss": settings.jwt_issuer,
        "iat": now,
        "exp": now + settings.jwt_expires_minutes * 60,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Vérifie signature, expiration et émetteur. Lève `jwt.PyJWTError` sinon.

    Le rôle est lu du claim, jamais du corps de requête : c'est la source de
    vérité côté serveur (cahier §5, règle 10).
    """
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
    )
