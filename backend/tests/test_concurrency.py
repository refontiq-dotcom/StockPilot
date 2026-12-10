"""Tests de concurrence sur les mouvements de stock (règle 3 : atomicité)."""

import asyncio

import pytest
from app.core.errors import ApiError
from app.models.movement import MovementType
from app.models.product import ProductCreate


class TestConcurrentStockMovements:
    """Deux mouvements simultanés sur le même produit : le second doit voir le résultat du premier."""

    async def test_concurrent_in_movements_increase_stock_correctly(
        self, product_service, movement_service, test_account, test_category, test_user
    ):
        """Deux entrées simultanées s'additionnent correctement."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Concurrence", sku="CONC-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=5)
        )

        # Lancer deux entrées simultanées de +5 chacune
        async def create_in_movement():
            return await movement_service.create(
                test_account.id, str(test_user.id),
                product["id"], MovementType.IN, 5, "Réception"
            )

        results = await asyncio.gather(create_in_movement(), create_in_movement())

        # Les deux doivent réussir
        assert results[0]["quantity"] == 5
        assert results[1]["quantity"] == 5

        # Vérifier le stock final : 10 + 5 + 5 = 20
        updated = await product_service.get(product["id"], test_account.id)
        assert updated["quantity"] == 20

        # Vérifier qu'il y a bien 2 mouvements
        movements, _ = await movement_service.list_for_product(product["id"], test_account.id)
        assert len(movements) == 2

    async def test_concurrent_out_movements_second_rejected_if_insufficient_stock(
        self, product_service, movement_service, test_account, test_category, test_user
    ):
        """Deux sorties simultanées : la seconde échoue si stock insuffisant."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Concurrence Out", sku="CONC-02", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=5)
        )

        # Lancer deux sorties simultanées de 8 chacune (total 16 > stock 10)
        async def create_out_movement():
            return await movement_service.create(
                test_account.id, str(test_user.id),
                product["id"], MovementType.OUT, 8, "Vente"
            )

        # Exécuter en parallèle - l'une doit réussir, l'autre échouer
        results = await asyncio.gather(
            create_out_movement(),
            create_out_movement(),
            return_exceptions=True
        )

        # Une seule doit réussir (l'autre lève INSUFFICIENT_STOCK)
        successes = [r for r in results if not isinstance(r, Exception)]
        failures = [r for r in results if isinstance(r, Exception)]

        assert len(successes) == 1
        assert len(failures) == 1
        assert isinstance(failures[0], ApiError)
        assert failures[0].code == "INSUFFICIENT_STOCK"

        # Vérifier le stock final : 10 - 8 = 2 (pas 10 - 16 = -6 !)
        updated = await product_service.get(product["id"], test_account.id)
        assert updated["quantity"] == 2

        # Vérifier qu'il n'y a qu'un seul mouvement enregistré
        movements, _ = await movement_service.list_for_product(product["id"], test_account.id)
        assert len(movements) == 1
        assert movements[0]["quantity"] == 8

    async def test_mixed_in_out_concurrent(
        self, product_service, movement_service, test_account, test_category, test_user
    ):
        """Entrée et sortie simultanées : l'ordre n'importe pas, le résultat est cohérent."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Mixte", sku="CONC-03", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=50, minimum_quantity=5)
        )

        async def create_in():
            return await movement_service.create(
                test_account.id, str(test_user.id),
                product["id"], MovementType.IN, 20, "Réception"
            )

        async def create_out():
            return await movement_service.create(
                test_account.id, str(test_user.id),
                product["id"], MovementType.OUT, 15, "Vente"
            )

        # Exécuter en parallèle
        results = await asyncio.gather(create_in(), create_out(), return_exceptions=True)

        # Les deux doivent réussir (stock final = 50 + 20 - 15 = 55)
        successes = [r for r in results if not isinstance(r, Exception)]
        assert len(successes) == 2

        updated = await product_service.get(product["id"], test_account.id)
        assert updated["quantity"] == 55

    async def test_many_concurrent_out_movements_serialized(
        self, product_service, movement_service, test_account, test_category, test_user
    ):
        """Plusieurs sorties simultanées sont sérialisées par la transaction."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Many Out", sku="CONC-04", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        # 20 sorties simultanées de 6 chacune (total 120 > 100)
        # Seules 16 peuvent réussir (16*6=96), la 17ème échoue
        async def create_out(qty=6):
            return await movement_service.create(
                test_account.id, str(test_user.id),
                product["id"], MovementType.OUT, qty, "Vente"
            )

        tasks = [create_out() for _ in range(20)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        successes = [r for r in results if not isinstance(r, Exception)]

        # Stock final doit être >= 0
        updated = await product_service.get(product["id"], test_account.id)
        assert updated["quantity"] >= 0

        # La somme des quantités sorties ne doit pas dépasser 100
        total_out = sum(m["quantity"] for m in successes)
        assert total_out <= 100
        assert updated["quantity"] == 100 - total_out


class TestConcurrentProductCreation:
    """Création concurrente de produits avec même SKU."""

    async def test_concurrent_create_same_sku_one_succeeds(
        self, product_service, test_account, test_category
    ):
        """Deux créations simultanées même SKU : une seule réussit."""
        async def create_product():
            return await product_service.create(
                test_account.id,
                ProductCreate(name="Concurrent", sku="CONC-SKU", category_id=str(test_category.id),
                             purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
            )

        results = await asyncio.gather(create_product(), create_product(), return_exceptions=True)

        successes = [r for r in results if not isinstance(r, Exception)]
        failures = [r for r in results if isinstance(r, Exception)]

        assert len(successes) == 1
        assert len(failures) == 1
        assert isinstance(failures[0], ApiError)
        assert failures[0].code == "SKU_TAKEN"


class TestConcurrentCategoryCreation:
    """Création concurrente de catégories avec même nom."""

    async def test_concurrent_create_same_category_name_one_succeeds(
        self, category_service, test_account
    ):
        """Deux créations simultanées même nom : une seule réussit."""
        async def create_category():
            return await category_service.create(test_account.id, "Concurrent Cat")

        results = await asyncio.gather(create_category(), create_category(), return_exceptions=True)

        successes = [r for r in results if not isinstance(r, Exception)]
        failures = [r for r in results if isinstance(r, Exception)]

        assert len(successes) == 1
        assert len(failures) == 1
        assert isinstance(failures[0], ApiError)
        assert failures[0].code == "CATEGORY_EXISTS"
