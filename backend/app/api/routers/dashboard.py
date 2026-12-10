"""Routes tableau de bord (résumé + alertes)."""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.deps import get_current_user, get_dashboard_service
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class DashboardSummary(BaseModel):
    total_products: int
    inventory_value: float
    low_stock_count: int
    out_of_stock_count: int


class Alert(BaseModel):
    product_id: str
    name: str
    sku: str
    quantity: int
    minimum_quantity: int
    message: str
    level: str  # "warning" | "critical"


@router.get("/summary", response_model=DashboardSummary)
async def dashboard_summary(
    service: DashboardService = Depends(get_dashboard_service),
    current_user: dict = Depends(get_current_user),
):
    return await service.summary(current_user["account_id"])


@router.get("/daily-movements", response_model=dict)
async def dashboard_daily_movements(
    service: DashboardService = Depends(get_dashboard_service),
    current_user: dict = Depends(get_current_user),
):
    return await service.daily_movements(current_user["account_id"])


@router.get("/alerts", response_model=list[Alert])
async def dashboard_alerts(
    limit: int = Query(5, ge=1, le=50, description="Nombre maximal d'alertes"),
    service: DashboardService = Depends(get_dashboard_service),
    current_user: dict = Depends(get_current_user),
):
    return await service.alerts(current_user["account_id"], limit=limit)
