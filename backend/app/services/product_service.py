"""Service produits : CRUD + règles métier (cahier §5).

Règles applicables ici :
- SKU unique par compte (règle 4) -> 409 CONFLICT si déjà utilisé.
- Prix >= 0, quantités entières (validées par Pydantic dans les modèles).
- La quantité ne bouge PAS ici : c'est le rôle des mouvements (règle 1).
- Suppression : si le produit a un historique de mouvement, suppression
  logique (`active=false`) ; sinon suppression physique (règle 9).
"""

from typing import Optional

from pymongo.errors import DuplicateKeyError

from app.core.errors import conflict, not_found
from app.models.product import Product, ProductPublic
from app.repositories import CategoryRepository, Database, ProductRepository

# Champs modifiables via ProductUpdate (jamais `quantity` ni `sku`).
_MUTABLE = ("name", "description", "category_id", "purchase_price", "selling_price", "minimum_quantity")


class ProductService:
    def __init__(self, db: Database):
        self.db = db
        self.products = ProductRepository(db)

    async def create(self, account_id: str, data) -> dict:
        existing = await self.products.find_by_sku(account_id, data.sku)
        if existing:
            raise conflict("Ce code article (SKU) est déjà utilisé dans ce compte.", code="SKU_TAKEN")

        # Une catégorie fournie doit exister dans le compte.
        if data.category_id:
            cat = await CategoryRepository(self.db).get(data.category_id, account_id)
            if cat is None:
                raise not_found("Catégorie introuvable.")

        try:
            doc = await self.products.create(
                account_id,
                name=data.name,
                sku=data.sku,
                description=data.description,
                category_id=data.category_id,
                purchase_price=data.purchase_price,
                selling_price=data.selling_price,
                quantity=data.quantity,
                minimum_quantity=data.minimum_quantity,
                weight_kg=getattr(data, "weight_kg", None),
                volume_m3=getattr(data, "volume_m3", None),
            )
        except DuplicateKeyError:
            # Garde-fou final (index unique `{ account_id, sku }`) : une course
            # check-then-insert peut laisser deux créations passer le contrôle
            # ci-dessus ; l'index tranche et renvoie le même 409.
            raise conflict("Ce code article (SKU) est déjà utilisé dans ce compte.", code="SKU_TAKEN")
        return self._public(doc)

    async def get(self, product_id: str, account_id: str, active_only: bool = False) -> dict:
        doc = await self.products.get(product_id, account_id, active_only=active_only)
        if doc is None:
            raise not_found("Produit introuvable.")
        return self._public(doc)

    async def list(
        self,
        account_id: str,
        *,
        search: Optional[str] = None,
        category_id: Optional[str] = None,
        active_only: bool = True,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[dict], int]:
        docs, total = await self.products.list(
            account_id,
            search=search,
            category_id=category_id,
            active_only=active_only,
            status=status,
            page=page,
            page_size=page_size,
        )
        return [self._public(d) for d in docs], total

    async def update(self, product_id: str, account_id: str, data) -> dict:
        current = await self.products.get(product_id, account_id, active_only=False)
        if current is None:
            raise not_found("Produit introuvable.")

        fields = {k: getattr(data, k) for k in _MUTABLE if getattr(data, k, None) is not None}
        # Champs physiques (allocation poids/volume) : transmissibles, y compris
        # à None (permet de les retirer). Toujours présents dans le payload.
        for k in ("weight_kg", "volume_m3"):
            if hasattr(data, k):
                fields[k] = getattr(data, k)
        doc = await self.products.update(product_id, account_id, **fields)
        if doc is None:
            raise not_found("Produit introuvable.")
        return self._public(doc)

    async def delete(self, product_id: str, account_id: str) -> None:
        current = await self.products.get(product_id, account_id, active_only=False)
        if current is None:
            raise not_found("Produit introuvable.")

        if await self.products.has_movements(product_id, account_id):
            # Historique présent : on ne supprime plus physiquement (cahier §5 règle 9).
            await self.products.set_active(product_id, account_id, False)
        else:
            await self.products.delete(product_id, account_id)

    @staticmethod
    def _public(doc: dict) -> dict:
        """Document Mongo -> dict API. Le statut est calculé, jamais stocké."""
        payload = dict(doc)
        payload["id"] = str(payload.pop("_id", payload.get("id")))
        payload["account_id"] = str(payload["account_id"])
        if payload.get("category_id"):
            payload["category_id"] = str(payload["category_id"])
        product = Product.model_validate(payload)
        return ProductPublic.from_product(product).model_dump(mode="json")
