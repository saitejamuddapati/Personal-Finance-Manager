"""
Anomaly Detection Router
"""

from fastapi import APIRouter, Depends

from backend.security import get_current_user, get_db
from database.db_manager import DatabaseManager
from database.models import User
from finance_engine.anomaly_detector import AnomalyDetector

router = APIRouter(prefix="/api/v1/anomalies", tags=["Anomalies"])


@router.get("")
def get_anomalies(current_user: User = Depends(get_current_user), db: DatabaseManager = Depends(get_db)):
    detector = AnomalyDetector(db)
    results = detector.detect_all_anomalies(current_user.user_id)
    return results
