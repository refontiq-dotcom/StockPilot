"""Service d'authentification (inscription + login).

Découpe la logique métier du transport HTTP : les routes appellent ce service
et traduisent ses `ApiError`.
"""

from app.core import ratelimit
from app.core.errors import conflict, too_many_attempts, unauthorized
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import Role
from app.repositories import (
    AccountRepository,
    Database,
    UserRepository,
)

from app.config import settings


class AuthService:
    def __init__(self, db: Database):
        self.db = db
        self.accounts = AccountRepository(db)
        self.users = UserRepository(db)

    async def register(self, account_name: str, full_name: str, email: str, password: str) -> dict:
        """Crée le compte commercial + l'administrateur. Retourne l'utilisateur public."""
        email_norm = email.lower().strip()

        # L'email est unique globalement (index unique) : on refuse en amont.
        if await self.users.email_exists(email_norm):
            raise conflict("Un compte existe déjà avec cet email.", code="EMAIL_TAKEN")

        # Le nom du compte doit être unique au sein du compte... par construction
        # ici le compte n'existe pas encore ; on vérifie juste qu'un email ne
        # désigne pas déjà un compte.
        account = await self.accounts.create(account_name)

        password_hash = hash_password(password)
        user = await self.users.create(
            account_id=account["_id"],
            full_name=full_name,
            email=email_norm,
            password_hash=password_hash,
            role=Role.ADMIN.value,
        )

        public = self._to_public(user, account_name)
        token = create_access_token(user["_id"], account["_id"], user["role"])
        return {"token": token, "user": public}

    async def login(self, email: str, password: str) -> dict:
        email_norm = email.lower().strip()

        # 1. Verrouillage ?
        if await ratelimit.is_locked_out(self.db, email_norm, settings.login_max_attempts):
            raise too_many_attempts()

        user = await self.users.get_by_email(email_norm)
        account = await self.accounts.get(user["account_id"]) if user else None
        # 2. Comptes inconnus et inactifs : on compte l'échec mais sans message
        #    distinct (pas d'oracle utilisateur).
        if user is None or not user.get("active", True) or not verify_password(password, user["password_hash"]):
            await ratelimit.register_failure(self.db, email_norm, settings.login_lockout_minutes)
            if user is None:
                raise unauthorized("Identifiants invalides.")
            # inactif ou mauvais mdp -> même code pour ne pas révéler laquelle
            raise unauthorized("Identifiants invalides.")

        # 3. Succès : effacer le compteur.
        await ratelimit.clear_failures(self.db, email_norm)
        public = self._to_public(user, account["name"])
        token = create_access_token(user["_id"], user["account_id"], user["role"])
        return {"token": token, "user": public}

    @staticmethod
    def _to_public(user_doc: dict, account_name: str) -> dict:
        return {
            "id": str(user_doc["_id"]),
            "account_id": str(user_doc["account_id"]),
            "account_name": account_name,
            "full_name": user_doc["full_name"],
            "email": user_doc["email"],
            "role": user_doc["role"],
        }
