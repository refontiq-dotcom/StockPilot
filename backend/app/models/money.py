"""Types de monnaie partagés par tout le module achats (spec §8).

Les montants sont toujours stockés dans un jeu `{ montant, devise, taux, montant_xof }`
: le taux est figé au moment de l'écriture et les historiques ne sont JAMAIS
recalculés. La devise de valorisation de référence est le FCFA (XOF).
"""

from typing import Optional

from pydantic import BaseModel, Field

CURRENCY_CODES = ("XOF", "USD", "EUR", "CNY")
VALUATION_CURRENCY = "XOF"


class Money(BaseModel):
    """Un montant dans sa devise d'origine + son équivalent FCFA figé.

    - `amount` : montant dans `currency` (le "montant d'origine").
    - `rate_to_xof` : taux de conversion utilisé au moment de l'écriture ;
      nul / non fourni pour une devise XOF (taux implicite 1).
    - `amount_xof` : équivalent FCFA = `amount * taux`. C'est la valeur
      utilisée par la valorisation (CMP, dashboard, rapports).
    """

    amount: float = Field(ge=0, description="Montant dans la devise d'origine")
    currency: str = Field(min_length=3, max_length=3, description="Code devise ISO (ex. XOF)")
    rate_to_xof: Optional[float] = Field(default=None, gt=0, description="Taux devise -> XOF figé à l'écriture")
    amount_xof: float = Field(default=0.0, ge=0, description="Équivalent FCFA (valeur de référence)")

    def __init__(self, **data):
        super().__init__(**data)
        # La valeur XOF est calculée une seule fois, à l'écriture ; on ne recalcule jamais.
        if data.get("currency", "").upper() == VALUATION_CURRENCY:
            self.amount_xof = self.amount
        else:
            rate = data.get("rate_to_xof") or 1.0
            self.amount_xof = round(self.amount * rate, 4)


class ExchangeRate(BaseModel):
    """Taux de change courant d'un compte (modifiable à tout moment, historique figé)."""

    currency: str
    rate_to_xof: float = Field(gt=0)
    source: str = "manual"  # "manual" ou "provider"
