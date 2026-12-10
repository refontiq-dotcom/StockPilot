"""Service catégories : CRUD + comptage produits.

Règles :
- Nom unique par compte (insensible à la casse) -> 409.
- Suppression : si au moins un produit actif est rattaché, 409.
"""

from pymongo.errors import DuplicateKeyError

from app.core.errors import conflict, not_found
from app.repositories import CategoryRepository, Database


class CategoryService:
    def __init__(self, db: Database):
        self.db = db
        self.categories = CategoryRepository(db)

    async def create(self, account_id: str, name: str) -> dict:
        existing = await self.categories.find_by_name(account_id, name)
        if existing:
            raise conflict("Une catégorie porte déjà ce nom dans ce compte.", code="CATEGORY_EXISTS")
        try:
            doc = await self.categories.create(account_id, name.strip())
        except DuplicateKeyError:
            # Garde-fou final (index unique) : deux créations concurrentes du
            # même nom peuvent toutes deux passer le contrôle ci-dessus ;
            # l'index tranche et renvoie le même 409.
            raise conflict("Une catégorie porte déjà ce nom dans ce compte.", code="CATEGORY_EXISTS")
        return self._public(doc)

    async def get(self, category_id: str, account_id: str) -> dict:
        doc = await self.categories.get(category_id, account_id)
        if doc is None:
            raise not_found("Catégorie introuvable.")
        return self._public(doc)

    async def list(self, account_id: str, with_count: bool = True) -> list[dict]:
        docs = await self.categories.list(account_id, with_count=with_count)
        return [self._public(d) for d in docs]

    async def update(self, category_id: str, account_id: str, name: str) -> dict:
        existing = await self.categories.find_by_name(account_id, name.strip(), exclude_id=category_id)
        if existing:
            raise conflict("Une catégorie porte déjà ce nom dans ce compte.", code="CATEGORY_EXISTS")
        try:
            doc = await self.categories.update(category_id, account_id, name.strip())
        except DuplicateKeyError:
            raise conflict("Une catégorie porte déjà ce nom dans ce compte.", code="CATEGORY_EXISTS")
        if doc is None:
            raise not_found("Catégorie introuvable.")
        return self._public(doc)

    async def delete(self, category_id: str, account_id: str) -> None:
        doc = await self.categories.get(category_id, account_id)
        if doc is None:
            raise not_found("Catégorie introuvable.")
        # Refuser si des produits actifs y sont rattachés.
        count = await self.categories.product_count(category_id, account_id)
        if count > 0:
            raise conflict(f"Impossible : {count} produit(s) actif(s) appartiennent à cette catégorie.", code="CATEGORY_NOT_EMPTY")
        await self.categories.delete(category_id, account_id)

    @staticmethod
    def _public(doc: dict) -> dict:
        out = dict(doc)
        out["id"] = out.pop("_id")
        return out
