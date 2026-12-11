"""Régressions ciblées : coûts d'acquisition et configuration de production."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.services.reception_service import ReceptionService


def test_direct_expense_is_prorated_across_partial_receptions():
    total = 10_000.0
    first_receipt = ReceptionService._direct_expense_share(total, 0, 4, 10)
    second_receipt = ReceptionService._direct_expense_share(total, 4, 6, 10)

    assert first_receipt == pytest.approx(4_000.0)
    assert second_receipt == pytest.approx(6_000.0)
    assert first_receipt + second_receipt == pytest.approx(total)


def test_direct_expense_is_not_counted_in_shared_allocable_pool():
    expenses = [
        {
            "allocable": True,
            "allocation_method": "direct",
            "product_id": "product-1",
            "amount_xof": 10_000.0,
        },
        {
            "allocable": True,
            "allocation_method": None,
            "product_id": "product-2",
            "amount_xof": 2_000.0,
        },
        {
            "allocable": True,
            "allocation_method": "value",
            "product_id": None,
            "amount_xof": 5_000.0,
        },
        {
            "allocable": False,
            "allocation_method": "value",
            "amount_xof": 3_000.0,
        },
    ]

    assert ReceptionService._shared_allocable_total(expenses) == pytest.approx(5_000.0)
    direct = ReceptionService._direct_expense_totals(
        expenses,
        {0: {"product_id": "product-1"}, 1: {"product_id": "product-2"}},
    )
    assert direct == {"product-1": 10_000.0, "product-2": 2_000.0}


def test_production_rejects_default_jwt_secret():
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(
            app_env="production",
            jwt_secret="dev-only-change-me-dont-use-in-prod",
        )


def test_production_accepts_a_long_random_jwt_secret():
    settings = Settings(
        app_env="production",
        jwt_secret="a" * 64,
    )

    assert settings.app_env == "production"
