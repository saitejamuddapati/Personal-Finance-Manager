"""
Analytics, Cashflow Sankey, ML Forecasting, Behavior Profile, Health Score & PDF Report Router
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from backend.security import get_current_user, get_db
from database.db_manager import DatabaseManager
from database.models import User
from finance_engine.analytics_engine import AnalyticsEngine
from finance_engine.health_score_engine import HealthScoreEngine
from ml_models.forecasting import ForecastingModel
from ml_models.behavior_clustering import get_behavior_model
from utils.pdf_generator import get_pdf_generator

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/overview")
def get_overview(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    analytics = AnalyticsEngine(db)
    health_engine = HealthScoreEngine(db)
    return {
        "summary": analytics.get_spending_summary(current_user.user_id, start_date, end_date),
        "health_score": health_engine.calculate_health_score(current_user.user_id),
        "categories": analytics.get_category_breakdown(current_user.user_id, start_date, end_date),
        "monthly_trends": analytics.get_monthly_trends(current_user.user_id, 12),
        "payment_rails": analytics.get_payment_rail_breakdown(current_user.user_id, start_date, end_date),
        "period_comparison": analytics.compare_periods(current_user.user_id),
    }


@router.get("/categories")
def get_categories_breakdown(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return {"categories": AnalyticsEngine(db).get_category_breakdown(current_user.user_id, start_date, end_date)}


@router.get("/trends")
def get_trends(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    months: int = Query(12, ge=1, le=36),
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return AnalyticsEngine(db).get_spending_trends(
        current_user.user_id, start_date=start_date, end_date=end_date, months=months
    )


@router.get("/top-expenses")
def get_top_expenses(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return {"top_expenses": AnalyticsEngine(db).get_top_expenses(current_user.user_id, start_date, end_date, limit)}


@router.get("/merchants")
def get_merchants(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return {"merchants": AnalyticsEngine(db).get_merchant_summary(current_user.user_id, start_date, end_date)}


@router.get("/cashflow-sankey")
def get_cashflow_sankey(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    return AnalyticsEngine(db).get_cashflow_sankey(current_user.user_id, start_date, end_date)


@router.get("/daily-pattern")
def get_daily_pattern(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    return AnalyticsEngine(db).get_daily_spending_pattern(current_user.user_id)


@router.get("/income")
def get_income_analysis(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    return AnalyticsEngine(db).get_income_analysis(current_user.user_id)


@router.get("/forecast")
def get_spending_forecast(
    days: int = Query(30, ge=7, le=90),
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    txs = db.get_transactions(user_id=current_user.user_id, include_duplicates=False)
    tx_dicts = [t.to_dict() for t in txs]
    model = ForecastingModel(periods=days)
    model.fit(tx_dicts)
    return {
        "summary": model.get_forecast_summary(days),
        "monthly": model.get_monthly_forecast(3),
    }


@router.get("/behavior-profile")
def get_behavior_profile(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    txs = db.get_transactions(user_id=current_user.user_id, include_duplicates=False)
    if not txs:
        return {"available": False, "message": "Upload or add transactions to compute your behavioral spending profile."}
    profile = get_behavior_model().get_profile([t.to_dict() for t in txs])
    profile["available"] = True
    return profile


@router.get("/health-score")
def get_health_score(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    return HealthScoreEngine(db).calculate_health_score(current_user.user_id)


@router.get("/report")
def get_full_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    report = AnalyticsEngine(db).generate_financial_report(current_user.user_id, start_date, end_date)
    report["health_score"] = HealthScoreEngine(db).calculate_health_score(current_user.user_id)
    return report


@router.get("/report/pdf")
def download_pdf_report(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: DatabaseManager = Depends(get_db),
):
    report = AnalyticsEngine(db).generate_financial_report(current_user.user_id, start_date, end_date)
    report["health_score"] = HealthScoreEngine(db).calculate_health_score(current_user.user_id)
    pdf_bytes = get_pdf_generator().generate_pdf(report, currency_label=current_user.preferred_currency or "INR")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="financial_report.pdf"'},
    )
