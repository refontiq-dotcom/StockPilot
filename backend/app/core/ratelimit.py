"""Limitation des tentatives de connexion, persistée en base.

Le compteur vit dans `login_attempts` (pas en mémoire) pour fonctionner avec
plusieurs workers de l'API. Un index TTL purge les documents expirés.

Le module ne connaît pas FastAPI : il renvoie des résultats que le service
traduit en `ApiError`.

Comportement :
- Chaque échec incrémente `attempts`.
- Quand `attempts >= max`, le compte est verrouillé jusqu'à `expires_at`
  (now + fenêtre de blocage, réinitialisée à chaque nouvel échec).
- Un essai réussi efface le compteur.
- Après expiration du verrou, la série recommence à zéro.
"""

from datetime import datetime, timedelta, timezone


def _key(email: str) -> str:
    return email.lower().strip()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def is_locked_out(db, email: str, max_attempts: int) -> bool:
    """Vrai si l'email est actuellement verrouillé (échecs récents >= max, pas encore expiré)."""
    doc = await db.login_attempts.find_one({"email": _key(email)})
    if doc is None:
        return False
    if doc["attempts"] < max_attempts:
        return False
    # Verrouillage actif si expires_at est dans le futur ; sinon la série est expirée
    return doc.get("expires_at", _utcnow()) > _utcnow()


async def register_failure(db, email: str, lockout_minutes: int) -> None:
    now = _utcnow()
    # `expires_at` est TOUJOURS défini (now + fenêtre) : l'index TTL purge le document
    # après la fenêtre, qu'il soit ou non au seuil de verrouillage.
    expires = now + timedelta(minutes=lockout_minutes)
    doc = await db.login_attempts.find_one({"email": _key(email)})
    if doc is None:
        await db.login_attempts.insert_one(
            {"email": _key(email), "attempts": 1, "last_at": now, "expires_at": expires}
        )
        return
    # Série expirée : on repart à zéro
    if doc.get("expires_at") and doc["expires_at"] < now:
        attempts = 1
    else:
        attempts = doc["attempts"] + 1
    await db.login_attempts.update_one(
        {"_id": doc["_id"]},
        {"$set": {"attempts": attempts, "last_at": now, "expires_at": expires}},
    )


async def clear_failures(db, email: str) -> None:
    await db.login_attempts.delete_one({"email": _key(email)})
