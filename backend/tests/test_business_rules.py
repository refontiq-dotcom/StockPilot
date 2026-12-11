"""Tests des règles métier du cahier des charges (§5)."""

import pytest
from app.models.product import ProductCreate, ProductUpdate
from app.models.movement import MovementCreate, MovementType
from app.models.category import CategoryCreate
from app.models.user import Register, Role
from app.core.errors import (
    conflict, not_found, unauthorized, forbidden, too_many_attempts
)
from app.core.security import hash_password


class TestBusinessRule1_QuantityNeverNegative:
    """Règle 1 : Une quantité ne peut jamais être négative."""

    async def test_product_initial_quantity_non_negative(
        self, product_service, test_account, test_category
    ):
        """Création produit avec quantité négative → rejetée par Pydantic."""
        from app.models.product import ProductCreate

        with pytest.raises(Exception) as exc_info:
            await product_service.create(
                test_account.id,
                ProductCreate(name="Test", sku="NEG-01", category_id=str(test_category.id),
                             purchase_price=10, selling_price=20, quantity=-5, minimum_quantity=1)
            )
        # Validation Pydantic (ge=0)

    async def test_product_minimum_quantity_non_negative(
        self, product_service, test_account, test_category
    ):
        """Seuil minimal négatif → rejeté."""
        from app.models.product import ProductCreate

        with pytest.raises(Exception):
            await product_service.create(
                test_account.id,
                ProductCreate(name="Test", sku="NEG-02", category_id=str(test_category.id),
                             purchase_price=10, selling_price=20, quantity=10, minimum_quantity=-1)
            )


class TestBusinessRule2_OutMovementNotExceedStock:
    """Règle 2 : Une sortie ne peut pas dépasser le stock disponible."""

    async def test_out_movement_exceeding_stock_rejected(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Sortie > stock → 409 OUT_OF_STOCK."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementCreate

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Stock 5", sku="RULE2-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=5, minimum_quantity=1)
        )

        with pytest.raises(Exception) as exc_info:
            await movement_service.create(
                test_account.id, str(test_user.id),
                str(product["id"]), MovementType.OUT, 6, "Vente"
            )
        assert exc_info.value.code == "INSUFFICIENT_STOCK" or exc_info.value.code == "OUT_OF_STOCK"

    async def test_out_movement_equal_to_stock_allowed(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Sortie = stock → autorisée (stock passe à 0)."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementCreate, MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Stock 5", sku="RULE2-02", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=5, minimum_quantity=1)
        )

        movement = await movement_service.create(
            test_account.id, str(test_user.id),
            str(product["id"]), MovementType.OUT, 5, "Vente totale"
        )

        assert movement["new_quantity"] == 0
        updated = await product_service.get(str(product["id"]), test_account.id)
        assert updated["quantity"] == 0


class TestBusinessRule3_Atomicity:
    """Règle 3 : Mouvement + mise à jour stock atomiques (transaction MongoDB)."""

    async def test_movement_and_stock_update_atomic(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Vérifier que previous_quantity et new_quantity sont cohérents."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Atomicité", sku="ATOM-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        movement = await movement_service.create(
            test_account.id, str(test_user.id),
            str(product["id"]), MovementType.OUT, 30, "Vente"
        )

        # previous_quantity = stock avant, new_quantity = stock après
        assert movement["previous_quantity"] == 100
        assert movement["new_quantity"] == 70

        # Le produit en base a bien la nouvelle quantité
        updated = await product_service.get(str(product["id"]), test_account.id)
        assert updated["quantity"] == 70
        assert updated["quantity"] == movement["new_quantity"]


class TestBusinessRule4_MovementLinkedToUserAndAccount:
    """Règle 4 : Mouvement rattaché à un utilisateur et un compte."""

    async def test_movement_has_user_id_from_jwt(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """user_id du mouvement = utilisateur authentifié (pas du body)."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="User Link", sku="USER-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        movement = await movement_service.create(
            test_account.id, str(test_user.id),
            str(product["id"]), MovementType.IN, 5, "Test"
        )

        assert str(movement["user_id"]) == str(test_user.id)

    async def test_movement_has_account_id_from_jwt(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """account_id du mouvement = compte de l'utilisateur (pas du body)."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Account Link", sku="ACC-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        movement = await movement_service.create(
            test_account.id, str(test_user.id),
            str(product["id"]), MovementType.IN, 5, "Test"
        )

        assert str(movement["account_id"]) == str(test_account.id)

    async def test_cannot_create_movement_for_other_account_product(
        self, movement_service, product_service, test_account, test_account_2, test_category, test_user, test_user_2
    ):
        """Impossible de créer un mouvement sur produit d'un autre compte."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        # Produit dans compte A
        product_a = await product_service.create(
            test_account.id,
            ProductCreate(name="Produit A", sku="PROD-A", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        # Utilisateur compte B tente mouvement sur produit A
        with pytest.raises(Exception) as exc_info:
            await movement_service.create(
                test_account_2.id, str(test_user_2.id),  # Compte B
                str(product_a["id"]), MovementType.IN, 10, "Tentative"
            )
        assert exc_info.value.code == "NOT_FOUND"


class TestBusinessRule5_Isolation:
    """Règle 5 : Isolation inter-comptes (testée dans test_isolation.py)."""
    pass  # Couvert par test_isolation.py


class TestBusinessRule6_SKUUniquePerAccount:
    """Règle 6 : SKU unique dans un même compte."""

    async def test_sku_unique_enforced_by_index(
        self, product_service, test_account, test_category
    ):
        """Index unique {account_id, sku} empêche les doublons."""
        from app.models.product import ProductCreate

        await product_service.create(
            test_account.id,
            ProductCreate(name="P1", sku="UNIQUE-SKU", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        with pytest.raises(Exception) as exc_info:
            await product_service.create(
                test_account.id,
                ProductCreate(name="P2", sku="UNIQUE-SKU", category_id=str(test_category.id),
                             purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
            )
        assert exc_info.value.code == "SKU_TAKEN"


class TestBusinessRule7_QuantitiesPositiveIntegers:
    """Règle 7 : Quantités entières strictement positives (mouvements)."""

    async def test_movement_quantity_must_be_positive(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Quantité mouvement ≥ 1 (Pydantic ge=1)."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Qty", sku="QTY-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        # Quantité 0 → rejeté
        with pytest.raises(Exception):
            await movement_service.create(
                test_account.id, str(test_user.id),
                str(product.id), MovementType.IN, 0, "Test"
            )

        # Quantité négative → rejeté
        with pytest.raises(Exception):
            await movement_service.create(
                test_account.id, str(test_user.id),
                str(product.id), MovementType.IN, -5, "Test"
            )

    async def test_movement_quantity_integer(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Quantité doit être entier (pas de float)."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Int", sku="INT-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        # Float → rejeté par Pydantic (int requis)
        with pytest.raises(Exception):
            await movement_service.create(
                test_account.id, str(test_user.id),
                str(product.id), MovementType.IN, 3.5, "Test"
            )


class TestBusinessRule8_PricesNonNegative:
    """Règle 8 : Prix positifs ou nuls."""

    async def test_purchase_price_non_negative(
        self, product_service, test_account, test_category
    ):
        """Prix achat ≥ 0."""
        from app.models.product import ProductCreate

        with pytest.raises(Exception):
            await product_service.create(
                test_account.id,
                ProductCreate(name="Test", sku="PRICE-01", category_id=str(test_category.id),
                             purchase_price=-10, selling_price=20, quantity=10, minimum_quantity=1)
            )

    async def test_selling_price_non_negative(
        self, product_service, test_account, test_category
    ):
        """Prix vente ≥ 0."""
        from app.models.product import ProductCreate

        with pytest.raises(Exception):
            await product_service.create(
                test_account.id,
                ProductCreate(name="Test", sku="PRICE-02", category_id=str(test_category.id),
                             purchase_price=10, selling_price=-5, quantity=10, minimum_quantity=1)
            )

    async def test_price_zero_allowed(
        self, product_service, test_account, test_category
    ):
        """Prix = 0 autorisé (produits gratuits, échantillons)."""
        from app.models.product import ProductCreate

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Gratuit", sku="FREE-01", category_id=str(test_category.id),
                         purchase_price=0, selling_price=0, quantity=100, minimum_quantity=10)
        )
        assert product["purchase_price"] == 0
        assert product["selling_price"] == 0

    async def test_price_two_decimals_max(
        self, product_service, test_account, test_category
    ):
        """Prix max 2 décimales (multiple_of=0.01)."""
        from app.models.product import ProductCreate

        # 2 décimales OK
        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test", sku="DEC-01", category_id=str(test_category.id),
                         purchase_price=10.99, selling_price=20.50, quantity=10, minimum_quantity=1)
        )
        assert product["purchase_price"] == 10.99

        # 3 décimales → rejeté
        with pytest.raises(Exception):
            await product_service.create(
                test_account.id,
                ProductCreate(name="Test", sku="DEC-02", category_id=str(test_category.id),
                             purchase_price=10.999, selling_price=20, quantity=10, minimum_quantity=1)
            )


class TestBusinessRule9_NoHardDeleteWithHistory:
    """Règle 9 : Produit avec historique → pas de suppression physique."""

    async def test_product_with_movements_soft_deleted(
        self, product_service, movement_service, test_account, test_category, test_user
    ):
        """Produit avec mouvements → active=false au lieu de suppression."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Avec Historique", sku="HIST-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=50, minimum_quantity=5)
        )

        await movement_service.create(
            test_account.id, str(test_user.id),
            str(product["id"]), MovementType.IN, 10, "Réception"
        )

        await product_service.delete(str(product["id"]), test_account.id)

        # Produit existe mais inactive
        deleted = await product_service.get(str(product["id"]), test_account.id)
        assert deleted["active"] is False

    async def test_product_without_movements_hard_deleted(
        self, product_service, test_account, test_category
    ):
        """Produit sans mouvements → suppression physique."""
        from app.models.product import ProductCreate

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Sans Historique", sku="HARD-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=50, minimum_quantity=5)
        )

        await product_service.delete(str(product["id"]), test_account.id)

        # Produit n'existe plus
        with pytest.raises(Exception) as exc_info:
            await product_service.get(str(product["id"]), test_account.id)
        assert exc_info.value.code == "NOT_FOUND"


class TestBusinessRule10_ServerSideValidation:
    """Règle 10 : Toute opération sensible contrôlée côté serveur."""

    async def test_out_movement_requires_reason(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Sortie sans motif → rejetée (REASON_REQUIRED)."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test Reason", sku="REAS-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        with pytest.raises(Exception) as exc_info:
            await movement_service.create(
                test_account.id, str(test_user.id),
                str(product["id"]), MovementType.OUT, 10, ""
            )
        assert exc_info.value.code == "REASON_REQUIRED"

    async def test_in_movement_reason_optional(
        self, movement_service, product_service, test_account, test_category, test_user
    ):
        """Entrée sans motif → autorisée."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Test In", sku="IN-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=100, minimum_quantity=10)
        )

        movement = await movement_service.create(
            test_account.id, str(test_user.id),
            str(product["id"]), MovementType.IN, 10, ""
        )
        assert movement["reason"] == ""
        assert movement["type"] == MovementType.IN

    async def test_unauthorized_access_rejected(
        self, async_client, test_account, test_account_2, product_service, test_category
    ):
        """Accès sans token → 401."""
        from app.models.product import ProductCreate

        product = await product_service.create(
            test_account.id,
            ProductCreate(name="Protected", sku="AUTH-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=10, minimum_quantity=1)
        )

        response = await async_client.get(f"/api/products/{product['id']}")
        assert response.status_code == 401

    async def test_forbidden_role_for_admin_endpoints(
        self,
        async_client,
        test_account,
        test_category,
        test_user_regular,
        auth_headers_user,
        auth_headers,
    ):
        """Seuls les admins peuvent créer un produit ; l'isolation inter-comptes reste garantie.

        Depuis le commit « add admin permissions to product routes », la création de
        produit est restreinte aux admins (require_admin). Un non-admin reçoit donc
        une 403 sur les routes admin, quel que soit son compte.
        """
        payload = {
            "name": "Tentative",
            "sku": "FORB-01",
            "category_id": str(test_category.id),
            "purchase_price": 10,
            "selling_price": 20,
            "quantity": 10,
            "minimum_quantity": 1,
        }

        # Non-admin (role=user) : refusé, même s'il est bien authentifié dans son compte.
        response = await async_client.post(
            "/api/products",
            headers=auth_headers_user,
            json=payload,
        )
        assert response.status_code == 403

        # Admin : la création aboutit, dans son propre compte (isolation inter-comptes).
        admin_response = await async_client.post(
            "/api/products",
            headers=auth_headers,
            json=payload,
        )
        assert admin_response.status_code == 201
        assert admin_response.json()["account_id"] == str(test_account.id)


class TestAdditionalRules:
    """Règles additionnelles importantes."""

    async def test_category_name_unique_per_account_case_insensitive(
        self, category_service, test_account
    ):
        """Nom catégorie unique par compte (insensible à la casse)."""

        await category_service.create(test_account.id, "Epicerie")

        with pytest.raises(Exception) as exc_info:
            await category_service.create(test_account.id, "epicerie")
        assert exc_info.value.code == "CATEGORY_EXISTS"

    async def test_email_unique_global(
        self, auth_service
    ):
        """Email unique globalement (index unique sur users.email)."""

        await auth_service.register(
            account_name="Compte 1",
            full_name="Admin 1",
            email="unique@test.fr",
            password="MotDePasse123!"
        )

        with pytest.raises(Exception) as exc_info:
            await auth_service.register(
                account_name="Compte 2",
                full_name="Admin 2",
                email="unique@test.fr",
                password="MotDePasse123!"
            )
        assert exc_info.value.code == "EMAIL_TAKEN"

    async def test_dashboard_summary_calculations(
        self, dashboard_service, product_service, movement_service, test_account, test_category, test_user
    ):
        """Dashboard : calculs corrects (valeur stock, alertes, etc.)."""
        from app.models.product import ProductCreate
        from app.models.movement import MovementType

        # Produit 1 : stock normal
        p1 = await product_service.create(
            test_account.id,
            ProductCreate(name="Normal", sku="DASH-01", category_id=str(test_category.id),
                         purchase_price=100, selling_price=200, quantity=50, minimum_quantity=10)
        )

        # Produit 2 : stock faible
        p2 = await product_service.create(
            test_account.id,
            ProductCreate(name="Faible", sku="DASH-02", category_id=str(test_category.id),
                         purchase_price=50, selling_price=100, quantity=5, minimum_quantity=10)
        )

        # Produit 3 : rupture
        p3 = await product_service.create(
            test_account.id,
            ProductCreate(name="Rupture", sku="DASH-03", category_id=str(test_category.id),
                         purchase_price=200, selling_price=400, quantity=0, minimum_quantity=5)
        )

        # Mouvement aujourd'hui : IN de 10 sur p1 -> quantity passe de 50 à 60
        await movement_service.create(
            test_account.id, str(test_user.id),
            str(p1["id"]), MovementType.IN, 10, "Réception"
        )

        summary = await dashboard_service.summary(test_account.id)

        assert summary["total_products"] == 3
        # p1: 60*100 = 6000, p2: 5*50 = 250, p3: 0*200 = 0
        assert summary["inventory_value"] == 60*100 + 5*50 + 0*200
        # low_stock_count inclut les ruptures : p2 (faible) + p3 (rupture)
        assert summary["low_stock_count"] == 2
        assert summary["out_of_stock_count"] == 1  # p3 (0)

    async def test_dashboard_low_stock_sorted_by_margin(
        self, dashboard_service, product_service, test_account, test_category, test_user
    ):
        """Low-stock triés par marge avant rupture la plus courte."""
        from app.models.product import ProductCreate

        # Produit A : quantity=5, min=10 (marge -5, ratio 0.5)
        await product_service.create(
            test_account.id,
            ProductCreate(name="A", sku="LOW-A", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=5, minimum_quantity=10)
        )

        # Produit B : quantity=2, min=10 (marge -8, ratio 0.2)
        await product_service.create(
            test_account.id,
            ProductCreate(name="B", sku="LOW-B", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=2, minimum_quantity=10)
        )

        # Produit C : quantity=8, min=10 (marge -2, ratio 0.8)
        await product_service.create(
            test_account.id,
            ProductCreate(name="C", sku="LOW-C", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=8, minimum_quantity=10)
        )

        low_stock = await dashboard_service.alerts(test_account.id)

        # Triés par quantity/minimum_quantity ratio croissant (plus critique d'abord)
        # B (0.2) < A (0.5) < C (0.8)
        assert len(low_stock) == 3
        assert low_stock[0]["sku"] == "LOW-B"
        assert low_stock[1]["sku"] == "LOW-A"
        assert low_stock[2]["sku"] == "LOW-C"

    async def test_product_status_computed(
        self, product_service, test_account, test_category, test_user
    ):
        """ProductPublic.status calculé correctement (normal/low/out)."""
        from app.models.product import ProductCreate

        # Normal
        p1 = await product_service.create(
            test_account.id,
            ProductCreate(name="Normal", sku="STATUS-01", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=20, minimum_quantity=10)
        )
        assert p1["status"] == "ok"

        # Low
        p2 = await product_service.create(
            test_account.id,
            ProductCreate(name="Low", sku="STATUS-02", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=5, minimum_quantity=10)
        )
        assert p2["status"] == "low"

        # Out
        p3 = await product_service.create(
            test_account.id,
            ProductCreate(name="Out", sku="STATUS-03", category_id=str(test_category.id),
                         purchase_price=10, selling_price=20, quantity=0, minimum_quantity=10)
        )
        assert p3["status"] == "out"