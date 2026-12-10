"""Service tableau de bord : statistiques et alertes.

Ce service agrège des données pour l'affichage principal (sans modifications).
"""

from app.repositories import Database, ProductRepository


class DashboardService:
    def __init__(self, db: Database):
        self.db = db
        self.products = ProductRepository(db)

    async def summary(self, account_id: str) -> dict:
        total = await self.products.count(account_id, active_only=True)
        inventory_value = await self.products.inventory_value(account_id)
        low_count = await self.products.low_stock_count(account_id)
        out_count = await self.products.out_of_stock_count(account_id)
        return {
            "total_products": total,
            "inventory_value": round(inventory_value, 2),
            "low_stock_count": low_count,
            "out_of_stock_count": out_count,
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
