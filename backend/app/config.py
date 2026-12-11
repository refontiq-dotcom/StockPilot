from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres du service, tous pilotables par variables d'environnement.

    Aucune valeur sensible n'est codée en dur ici : les défauts sont sûrs pour le
    développement local et doivent être remplacés en CI/production via .env.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Environnement : production impose un secret JWT dédié et suffisamment long.
    app_env: str = "development"

    # Base de données
    mongo_uri: str = "mongodb://127.0.0.1:27017/?replicaSet=rs0"
    mongo_db: str = "stockpilot"

    # JWT — en dev, valeur à usage local uniquement ; en CI/production, exiger via .env
    jwt_secret: str = "dev-only-change-me-dont-use-in-prod"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 60
    jwt_issuer: str = "stockpilot"

    # CORS
    cors_origins: str = "http://localhost:5173"

    # Limitation des tentatives de connexion
    login_max_attempts: int = 5
    login_lockout_minutes: int = 15

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if self.app_env.strip().lower() in {"prod", "production"}:
            if self.jwt_secret == "dev-only-change-me-dont-use-in-prod" or len(self.jwt_secret) < 32:
                raise ValueError(
                    "JWT_SECRET doit être défini avec au moins 32 caractères aléatoires "
                    "en environnement de production."
                )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
