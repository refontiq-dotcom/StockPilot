"""Résolution de taux & conversion partagées (spec §8).

Règle du module : le taux est figé à l'écriture, l'historique n'est jamais
recalculé. Le taux explicite fourni prime ; à défaut, le taux courant du
compte ; si la devise est inconnue du compte, l'écriture est refusée (400
`RATE_REQUIRED`). XOF (devise de référence) : taux implicite 1, non stocké.
"""

from typing import Optional

from app.core.errors import ApiError
from app.models.money import VALUATION_CURRENCY
from app.repositories import CurrencyRepository


def to_xof(amount: float, currency: str, rate: Optional[float]) -> float:
    """Valeur XOF figée de `amount` exprimé en `currency`."""
    if currency == VALUATION_CURRENCY:
        return amount
    # `rate` est garanti non-None ici : `resolve_rate` l'aurait refusée avant.
    return round(amount * (rate or 1.0), 4)


async def resolve_rate(
    currencies: CurrencyRepository,
    account_id: str,
    currency: str,
    explicit: Optional[float],
) -> Optional[float]:
    """Résout le taux `currency` -> XOF à figer dans l'écriture courante."""
    if currency == VALUATION_CURRENCY:
        return None
    rate = explicit if explicit else await currencies.resolve_rate(account_id, currency)
    if rate is None:
        raise ApiError(
            f"Taux de change {currency} requis : aucun taux courant renseigné pour ce compte.",
            code="RATE_REQUIRED",
        )
    return rate
