"""Catalogue des devises (global, seedé idempotemment au démarrage) et
taux de change courants par compte (modifiables, mais l'historique figé).

La devise de valorisation de référence est le FCFA (XOF). Un compte peut
ajouter d'autres devises (configurables, spec §8) et renseigner des taux
courants ; chaque écriture métier capture le taux au moment de l'opération
et ne le recalcule jamais.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.money import CURRENCY_CODES, VALUATION_CURRENCY


class Currency(BaseModel):
    """Entrée du catalogue global (collection `currencies`, hors tenant)."""

    model_config = ConfigDict(extra="ignore")

    code: str
    name: str
    is_valuation: bool = False
    is_active: bool = True


# Catalogue de base : le cœur de l'application + les devises de la spec §8.
DEFAULT_CURRENCIES: list[dict] = [
    {"code": "XOF", "name": "Franc CFA (BEAC)", "is_valuation": True, "is_active": True},
    {"code": "USD", "name": "Dollar américain", "is_valuation": False, "is_active": True},
    {"code": "EUR", "name": "Euro", "is_valuation": False, "is_active": True},
    {"code": "CNY", "name": "Yuan chinois", "is_valuation": False, "is_active": True},
]


class AccountExchangeRate(BaseModel):
    """Taux courant d'un compte pour une devise (modifiable à tout moment).

    C'est LA source de taux que le service utilise pour convertir une saisie.
    Il est ensuite copié (figé) dans chaque enregistrement métier.
    """

    model_config = ConfigDict(extra="ignore")

    currency: str
    rate_to_xof: float = Field(gt=0)
    source: str = "manual"
    updated_at: Optional[datetime] = None

    @classmethod
    def from_doc(cls, doc: dict) -> "AccountExchangeRate":
        data = {k: v for k, v in doc.items() if k != "_id"}
        return cls(**data)


__all__ = [
    "Currency",
    "AccountExchangeRate",
    "DEFAULT_CURRENCIES",
    "CURRENCY_CODES",
    "VALUATION_CURRENCY",
]
