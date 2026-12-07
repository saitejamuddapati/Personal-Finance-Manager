"""
AI Personal Finance Manager - Spending Forecasting Model

Uses Prophet when CmdStan is available, and seamlessly falls back to a
scikit-learn Ridge Regression + Seasonal Decomposition (day-of-week + payday cycle
+ trend) forecaster so predictions are always realistic, dynamic, and fast.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Any, Optional
from datetime import timedelta
from sklearn.linear_model import Ridge

from utils.logger import get_logger

logger = get_logger(__name__)


class ForecastingModel:
    """Spending forecasting using Prophet or sklearn Ridge seasonal time-series model."""

    def __init__(self, periods: int = 30, confidence_interval: float = 0.95, cache_dir: str = "data/models"):
        self.periods = periods
        self.confidence_interval = confidence_interval
        self.cache_dir = cache_dir
        self.model = None
        self.model_type = "seasonal_ml"
        self._is_fitted = False
        self.history_df: Optional[pd.DataFrame] = None
        self._ridge: Optional[Ridge] = None
        self._residual_std: float = 0.0
        self._dow_multipliers: Dict[int, float] = {}
        self._dom_multipliers: Dict[int, float] = {}

    def _create_prophet_model(self, **kwargs):
        try:
            from prophet import Prophet
            m = Prophet(
                interval_width=self.confidence_interval,
                daily_seasonality=False,
                yearly_seasonality=True,
                **kwargs,
            )
            if not getattr(m, 'stan_backend', None):
                return None
            m.add_seasonality(name='monthly', period=30.5, fourier_order=5)
            m.add_seasonality(name='payday', period=15, fourier_order=3)
            return m
        except Exception:
            return None

    def _prepare_data(self, transactions: List[Dict[str, Any]]) -> pd.DataFrame:
        if not transactions:
            return pd.DataFrame()
        df = pd.DataFrame(transactions)
        if 'date' not in df.columns or 'amount' not in df.columns:
            return pd.DataFrame()
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df = df.dropna(subset=['date'])
        if 'transaction_type' in df.columns:
            df = df[df['transaction_type'] == 'debit']
        if df.empty:
            return pd.DataFrame()

        daily_spending = df.groupby('date')['amount'].sum().reset_index()
        daily_spending.columns = ['ds', 'y']
        date_range = pd.date_range(start=daily_spending['ds'].min(), end=daily_spending['ds'].max(), freq='D')
        daily_spending = daily_spending.set_index('ds').reindex(date_range, fill_value=0.0).reset_index()
        daily_spending.columns = ['ds', 'y']
        return daily_spending

    @staticmethod
    def _build_time_features(dates: pd.Series, t_offset: int = 0) -> np.ndarray:
        t = np.arange(len(dates), dtype=float) + t_offset
        dow = dates.dt.weekday.to_numpy()
        dom = dates.dt.day.to_numpy()
        # Cyclical day-of-week + payday/rent cycle (day of month) + linear trend
        feats = [
            t / 30.0,
            np.sin(2 * np.pi * dow / 7.0),
            np.cos(2 * np.pi * dow / 7.0),
            np.sin(2 * np.pi * dom / 30.5),
            np.cos(2 * np.pi * dom / 30.5),
            np.sin(4 * np.pi * dom / 30.5),
            np.cos(4 * np.pi * dom / 30.5),
            (dom <= 5).astype(float),
            ((dom >= 10) & (dom <= 18)).astype(float),
        ]
        return np.column_stack(feats)

    def fit(self, transactions: List[Dict[str, Any]], **kwargs) -> 'ForecastingModel':
        self.model = None
        self._ridge = None
        self._is_fitted = False
        df = self._prepare_data(transactions)
        self.history_df = df
        if df.empty or len(df) < 3:
            return self

        if len(df) >= 30:
            model = self._create_prophet_model(**kwargs)
            if model is not None:
                try:
                    model.fit(df)
                    self.model = model
                    self.model_type = "prophet"
                    self._is_fitted = True
                    return self
                except Exception as e:
                    logger.info(f"Using seasonal ML forecaster (Prophet backend skipped: {e})")

        # Fit Ridge seasonal time-series model on smoothed + raw daily spend
        X = self._build_time_features(df['ds'], t_offset=0)
        y = df['y'].to_numpy(dtype=float)

        # Clip extreme one-off outlier days (> 3x IQR/median non-zero) for stable baseline trend,
        # while scaling predictions so expected monthly total matches historical monthly average.
        non_zero = y[y > 0]
        if len(non_zero) >= 4:
            cap = float(np.percentile(non_zero, 85)) * 1.5
            y_fit = np.minimum(y, cap)
        else:
            y_fit = y

        ridge = Ridge(alpha=5.0)
        ridge.fit(X, y_fit)
        preds_hist = np.clip(ridge.predict(X), 0.0, None)
        # Preserve overall mean daily spending level
        mean_raw = float(np.mean(y))
        mean_fit = float(np.mean(preds_hist))
        self._scale_factor = min(2.0, max(0.5, mean_raw / mean_fit)) if mean_fit > 0 else 1.0

        residuals = y_fit - preds_hist
        self._residual_std = float(np.std(residuals)) if len(residuals) > 1 else mean_raw * 0.25
        self._ridge = ridge
        self.model_type = "seasonal_ml_ridge"
        self._is_fitted = True
        return self

    def predict(self, periods: Optional[int] = None, include_history: bool = False) -> pd.DataFrame:
        if not self._is_fitted or self.history_df is None or self.history_df.empty:
            return pd.DataFrame()
        periods = periods or self.periods

        if self.model is not None:
            future = self.model.make_future_dataframe(periods=periods)
            forecast = self.model.predict(future)
            if not include_history:
                forecast = forecast[forecast['ds'] > self.history_df['ds'].max()]
            forecast = forecast.copy()
            for col in ('yhat', 'yhat_lower', 'yhat_upper'):
                forecast[col] = forecast[col].clip(lower=0.0)
            return forecast[['ds', 'yhat', 'yhat_lower', 'yhat_upper']]

        return self._seasonal_ml_forecast(periods, include_history=include_history)

    def _seasonal_ml_forecast(self, periods: int, include_history: bool = False) -> pd.DataFrame:
        assert self.history_df is not None
        last_date = self.history_df['ds'].max()
        future_dates = pd.date_range(start=last_date + timedelta(days=1), periods=periods, freq='D')

        if include_history:
            all_dates = pd.concat([self.history_df['ds'], pd.Series(future_dates)], ignore_index=True)
            t_offset = 0
        else:
            all_dates = pd.Series(future_dates)
            t_offset = len(self.history_df)

        if self._ridge is not None:
            X_fut = self._build_time_features(all_dates, t_offset=t_offset)
            yhat = np.clip(self._ridge.predict(X_fut) * getattr(self, '_scale_factor', 1.0), 0.0, None)
            band = max(self._residual_std * 0.85, float(np.mean(yhat)) * 0.20)
        else:
            ma = float(self.history_df['y'].mean())
            yhat = np.full(len(all_dates), ma)
            band = ma * 0.25

        return pd.DataFrame({
            'ds': all_dates,
            'yhat': np.round(yhat, 2),
            'yhat_lower': np.round(np.clip(yhat - band, 0.0, None), 2),
            'yhat_upper': np.round(yhat + band, 2),
        })

    def get_forecast_summary(self, periods: Optional[int] = None) -> Dict[str, Any]:
        forecast = self.predict(periods)
        if forecast.empty:
            return {'forecast_available': False, 'message': 'Add at least 3 days of debit transactions to generate a forecast.'}

        total_predicted = float(forecast['yhat'].sum())
        avg_daily = float(forecast['yhat'].mean())
        max_daily = float(forecast['yhat'].max())
        min_daily = float(forecast['yhat'].min())

        first_week = float(forecast['yhat'].head(7).mean())
        last_week = float(forecast['yhat'].tail(7).mean())
        trend_pct = ((last_week - first_week) / first_week * 100) if first_week > 0 else 0.0

        if trend_pct > 5:
            trend = 'increasing'
        elif trend_pct < -5:
            trend = 'decreasing'
        else:
            trend = 'stable'

        daily_series = [
            {
                'date': row['ds'].strftime('%Y-%m-%d'),
                'predicted': round(float(row['yhat']), 2),
                'lower': round(float(row['yhat_lower']), 2),
                'upper': round(float(row['yhat_upper']), 2),
            }
            for _, row in forecast.iterrows()
        ]

        return {
            'forecast_available': True,
            'model_type': self.model_type,
            'period_days': len(forecast),
            'total_predicted': round(total_predicted, 2),
            'average_daily': round(avg_daily, 2),
            'max_daily': round(max_daily, 2),
            'min_daily': round(min_daily, 2),
            'trend': trend,
            'trend_pct': round(trend_pct, 2),
            'confidence_interval': self.confidence_interval,
            'daily_series': daily_series,
        }

    def get_monthly_forecast(self, months: int = 3) -> List[Dict[str, Any]]:
        days = months * 31
        forecast = self.predict(periods=days)
        if forecast.empty:
            return []
        f = forecast.copy()
        f['month'] = f['ds'].dt.to_period('M')
        monthly = f.groupby('month').agg({'yhat': 'sum', 'yhat_lower': 'sum', 'yhat_upper': 'sum'}).reset_index()
        return [
            {
                'month': str(row['month']),
                'predicted_spending': round(float(row['yhat']), 2),
                'lower_bound': round(float(row['yhat_lower']), 2),
                'upper_bound': round(float(row['yhat_upper']), 2),
            }
            for _, row in monthly.iterrows()
        ]


def get_forecasting_model(periods: int = 30) -> ForecastingModel:
    return ForecastingModel(periods=periods)
