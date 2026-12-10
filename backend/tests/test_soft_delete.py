"""Tests de suppression douce (soft delete) et immuabilité des mouvements (règles 9 et 10)."""

import pytest
from app.models.product import ProductCreate, ProductUpdate
from app.models.movement import MovementType


class TestProductSoftDelete:
    """Produit avec historique → soft delete (active=false), sinon suppression réelle."""

    async def test_delete_product_no_movements_hard_delete(
        self, product_service, test_account, test_category
    ):
        """Produit sans mouvements : suppression physique (disparait de la base)."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="À Supprimer", sku="DEL-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        # Supprimer - doit réussir
        await product_service.delete(product["id"], test_account.id)

        # Le produit ne doit plus exister (get lève NOT_FOUND)
        with pytest.raises(Exception) as exc_info:
            await product_service.get(product["id"], test_account.id)
        assert exc_info.value.code == "NOT_FOUND"

    async def test_delete_product_with_movements_soft_delete(
        self, product_service, movement_service, test_account, test_category, test_user
    ):
        """Produit avec mouvements : soft delete (active=false)."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Avec Mouvements", sku="SOFT-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        # Créer un mouvement
        await movement_service.create(
            test_account.id, str(test_user.id),
            product["id"], MovementType.IN, 10, "Réception"
        )

        # Supprimer - doit faire un soft delete
        await product_service.delete(product["id"], test_account.id)

        # Le produit existe toujours mais active=false
        deleted = await product_service.get(product["id"], test_account.id)
        assert deleted["active"] is False

    async def test_list_products_excludes_inactive_by_default(
        self, product_service, movement_service, test_account, test_category, test_user
    ):
        """Listing par défaut n'affiche que les produits actifs."""
        # Produit actif
        prod_active = await product_service.create(
            test_account.id,
            ProductCreate(name="Actif", sku="LIST-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        # Produit avec mouvement → soft delete
        prod_inactive = await product_service.create(
            test_account.id,
            ProductCreate(name="Inactif", sku="LIST-02", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )
        await movement_service.create(
            test_account.id, str(test_user.id),
            prod_inactive["id"], MovementType.IN, 5, "Réception"
        )
        await product_service.delete(prod_inactive["id"], test_account.id)

        # Liste par défaut (actifs uniquement)
        items, _ = await product_service.list(test_account.id)
        assert len(items) == 1
        assert items[0]["id"] == prod_active["id"]

        # Liste avec active_only=False
        items_all, _ = await product_service.list(test_account.id, active_only=False)
        assert len(items_all) == 2

    async def test_update_product_does_not_modify_quantity(
        self, product_service, test_account, test_category
    ):
        """PUT /products ne modifie jamais quantity (règle métier)."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Modifiable", sku="UPD-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=50, minimum_quantity=5)
        )

        # Mettre à jour le prix de vente (les autres champs restent tels quels)
        updated = await product_service.update(
            product["id"], test_account.id,
            ProductUpdate(name=product["name"], purchase_price=product["purchase_price"],
                         selling_price=30.0, minimum_quantity=product["minimum_quantity"])
        )

        assert updated["selling_price"] == 30.0
        assert updated["quantity"] == 50  # Inchangé

    async def test_cannot_update_quantity_via_product_update(
        self, product_service, test_account, test_category
    ):
        """Tentative de modifier quantity via ProductUpdate ignorée ou rejetée."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Qty", sku="QTY-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=50, minimum_quantity=5)
        )

        # Le modèle ProductUpdate n'a pas de champ quantity ; le service ne peut pas
        # le modifier. On renomme le produit, la quantité reste inchangée.
        updated = await product_service.update(
            product["id"], test_account.id,
            ProductUpdate(name="Nouveau Nom", purchase_price=product["purchase_price"],
                         selling_price=product["selling_price"],
                         minimum_quantity=product["minimum_quantity"])
        )

        assert updated["name"] == "Nouveau Nom"
        assert updated["quantity"] == 50  # Toujours inchangé


class TestCategoryDeleteValidation:
    """Suppression catégorie : 409 si des produits l'utilisent."""

    async def test_delete_category_used_by_products_returns_409(
        self, category_service, product_service, test_account, test_category
    ):
        """Catégorie utilisée par des produits → conflit."""
        await product_service.create(
            test_account.id,
            ProductCreate(name="Produit Cat", sku="CAT-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        # Tenter de supprimer la catégorie → doit échouer
        with pytest.raises(Exception) as exc_info:
            await category_service.delete(test_category.id, test_account.id)
        assert exc_info.value.code == "CATEGORY_NOT_EMPTY"

    async def test_delete_empty_category_succeeds(
        self, category_service, test_account
    ):
        """Catégorie vide → suppression réussie."""
        cat = await category_service.create(test_account.id, "Vide")
        await category_service.delete(cat["id"], test_account.id)

        # Vérifier que la catégorie n'existe plus
        categories = await category_service.list(test_account.id)
        assert len(categories) == 0


class TestMovementImmutability:
    """stock_movements est immuable : pas de PUT, pas de DELETE."""

    async def test_no_update_movement_endpoint(
        self, async_client, auth_headers, movement_service, product_service,
        test_account, test_category, test_user
    ):
        """Pas de route PUT pour les mouvements."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Prod Mouvement", sku="MOV-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        await movement_service.create(
            test_account.id, str(test_user.id),
            product["id"], MovementType.IN, 10, "Réception"
        )

        # Tenter PUT → 404 ou 405 (route n'existe pas)
        response = await async_client.put(
            f"/api/movements/{product['id']}",
            headers=auth_headers,
            json={"quantity": 20, "reason": "Modifié"}
        )
        # La route n'existe pas dans le router
        assert response.status_code in (404, 405)

    async def test_no_delete_movement_endpoint(
        self, async_client, auth_headers, movement_service, product_service,
        test_account, test_category, test_user
    ):
        """Pas de route DELETE pour les mouvements."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Prod Mouvement Del", sku="MOV-02", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        await movement_service.create(
            test_account.id, str(test_user.id),
            product["id"], MovementType.IN, 10, "Réception"
        )

        # Tenter DELETE → 404 ou 405
        response = await async_client.delete(
            f"/api/movements/{product['id']}",
            headers=auth_headers
        )
        assert response.status_code in (404, 405)

    async def test_correction_via_inverse_movement(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Erreur corrigée par mouvement inverse (sortie compensant entrée)."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Correction", sku="CORR-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        # Entrée erronée : +50
        await movement_service.create(
            test_account.id, str(test_user.id),
            product["id"], MovementType.IN, 50, "Erreur saisie"
        )

        # Vérifier stock : 150
        prod_after_in = await product_service.get(product["id"], test_account.id)
        assert prod_after_in["quantity"] == 150

        # Correction : sortie de 50 (mouvement inverse)
        await movement_service.create(
            test_account.id, str(test_user.id),
            product["id"], MovementType.OUT, 50, "Correction erreur"
        )

        # Vérifier stock revenu à 100
        prod_after_out = await product_service.get(product["id"], test_account.id)
        assert prod_after_out["quantity"] == 100

        # Les deux mouvements existent dans l'historique
        movements, _ = await movement_service.list_for_product(product["id"], test_account.id)
        assert len(movements) == 2
        # Triés par date décroissante (le plus récent en premier)
        assert movements[0]["type"] == "out"
        assert movements[1]["type"] == "in"

    async def test_movement_preserves_previous_and_new_quantity(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Chaque mouvement conserve previous_quantity et new_quantity."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Historique", sku="HIST-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=20, minimum_quantity=5)
        )

        # Entrée de 30
        mvt1 = await movement_service.create(
            test_account.id, str(test_user.id),
            product["id"], MovementType.IN, 30, "Réception"
        )

        assert mvt1["previous_quantity"] == 20
        assert mvt1["new_quantity"] == 50

        # Sortie de 10
        mvt2 = await movement_service.create(
            test_account.id, str(test_user.id),
            product["id"], MovementType.OUT, 10, "Vente"
        )

        assert mvt2["previous_quantity"] == 50
        assert mvt2["new_quantity"] == 40

        # Vérifier cohérence : new_quantity du premier = previous_quantity du second
        movements, _ = await movement_service.list_for_product(product["id"], test_account.id)
        # Triés par date décroissante
        assert movements[0]["previous_quantity"] == movements[1]["new_quantity"]


class TestQuantityNeverNegative:
    """Règle 1 : quantité jamais négative."""

    async def test_out_movement_cannot_make_quantity_negative(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Sortie qui rendrait le stock négatif → rejetée."""
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Stock Faible", sku="NEG-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=5, minimum_quantity=1)
        )

        # Tenter sortie de 10 (stock = 5)
        with pytest.raises(Exception) as exc_info:
            await movement_service.create(
                test_account.id, str(test_user.id),
                product["id"], MovementType.OUT, 10, "Trop"
            )
        assert exc_info.value.code == "INSUFFICIENT_STOCK"

        # Stock inchangé
        prod = await product_service.get(product["id"], test_account.id)
        assert prod["quantity"] == 5
