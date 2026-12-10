"""Service tableau de bord : statistiques et alertes.

Ce service agrège des données pour l'affichage principal.
"""

from app.repositories import Database, ProductRepository, MovementRepository


class DashboardService:
    def __init__(self, db: Database):
        self.db = db
        self.products = ProductRepository(db)
        self.movements = MovementRepository(db)

    async def summary(self, account_id: str) -> dict:
        total = await self.products.count(account_id, active_only=True)
        inventory_value = await self.products.inventory_value(account_id)
        low_count = await self.products.low_stock_count(account_id)
        out_count = await self.products.out_of_stock_count(account_id)
        # Nombre de catégories uniques actives
        category_counts = await self.products.category_counts(account_id)
        total_categories = len(category_counts)
        return {
            "total_products": total,
            "inventory_value": round(inventory_value, 2),
            "low_stock_count": low_count,
            "out_of_stock_count": out_count,
            "total_categories": total_categories,
        }

    async def alerts(self, account_id: str, limit: int = 5) -> list[dict]:
        docs = await self.products.low_stock(account_id, limit=limit)
        alerts = []
        for p in docs:
            if p["quantity"] == 0:
                msg = f"Rupture : {p['name']} ({p['sku']})"
                level = "critical"
            else:
                msg = f"Stock faible : {p['name']} ({p['sku']}) — {p['quantity']} restants (seuil {p['minimum_quantity']})"
                level = "warning"
            alerts.append(
                {
                    "product_id": p["_id"],
                    "name": p["name"],
                    "sku": p["sku"],
                    "quantity": p["quantity"],
                    "minimum_quantity": p["minimum_quantity"],
                    "message": msg,
                    "level": level,
                }
            )
        return alerts

    async def daily_movements(self, account_id: str) -> dict:
        """Retourne le nombre de mouvements aujourd'hui et les derniers mouvements."""
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_iso = today_start.isoformat()

        # Compter les mouvements d'aujourd'hui
        today_count = await self.db.stock_movements.count_documents({
            "account_id": account_id,
            "created_at": {"$gte": today_iso},
        })

        # Derniers mouvements (limité à 5)
        recent = await self.movements.list_recent(account_id, limit=5)

        return {
            "today_count": today_count,
            "recent_movements": recent,
        }
