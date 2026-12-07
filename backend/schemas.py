"""
AI Personal Finance Manager - Pydantic Request/Response Schemas
"""

from datetime import date
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field, field_validator

from backend.security import validate_username, validate_password_strength


# ==================== Auth Schemas ====================

class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=128)
    email: Optional[str] = Field(None, max_length=255)
    full_name: Optional[str] = Field(None, max_length=120)
    preferred_currency: str = Field("INR", min_length=3, max_length=3)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        return validate_username(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_strength(v)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(None, max_length=120)
    email: Optional[str] = Field(None, max_length=255)
    preferred_currency: Optional[str] = Field(None, min_length=3, max_length=3)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_pw(cls, v: str) -> str:
        return validate_password_strength(v)


# ==================== Transaction Schemas ====================

class TransactionCreateRequest(BaseModel):
    date: date
    description: str = Field(..., min_length=1, max_length=300)
    amount: float = Field(..., gt=0, le=1_000_000_000)
    transaction_type: Literal["debit", "credit", "transfer"] = "debit"
    category: Optional[str] = Field(None, max_length=50)
    merchant: Optional[str] = Field(None, max_length=100)
    currency: str = Field("INR", min_length=3, max_length=3)
    payment_rail: Literal["UPI", "CARD", "NEFT", "IMPS", "RTGS", "CASH", "NETBANKING", "OTHER"] = "OTHER"
    upi_vpa: Optional[str] = Field(None, max_length=120)
    account_id: Optional[str] = Field(None, max_length=36)
    notes: Optional[str] = Field(None, max_length=500)


class NLTransactionRequest(BaseModel):
    text: str = Field(..., min_length=2, max_length=300)
    account_id: Optional[str] = Field(None, max_length=36)
    save: bool = True


class TransactionUpdateRequest(BaseModel):
    category: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = Field(None, min_length=1, max_length=300)
    amount: Optional[float] = Field(None, gt=0, le=1_000_000_000)
    merchant: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = Field(None, max_length=500)
    reason: str = Field("Manual User Override", max_length=120)


# ==================== Budget Schemas ====================

class BudgetCreateRequest(BaseModel):
    category: str = Field(..., min_length=1, max_length=50)
    amount: float = Field(..., gt=0, le=1_000_000_000)
    period: Literal["weekly", "monthly", "yearly"] = "monthly"
    alert_threshold: float = Field(0.8, gt=0.0, le=1.0)
    currency: str = Field("INR", min_length=3, max_length=3)
    notes: Optional[str] = Field(None, max_length=250)


class BudgetUpdateRequest(BaseModel):
    amount: Optional[float] = Field(None, gt=0, le=1_000_000_000)
    period: Optional[Literal["weekly", "monthly", "yearly"]] = None
    alert_threshold: Optional[float] = Field(None, gt=0.0, le=1.0)
    is_active: Optional[bool] = None
    notes: Optional[str] = Field(None, max_length=250)


# ==================== Subscription Schemas ====================

class SubscriptionCreateRequest(BaseModel):
    merchant: str = Field(..., min_length=1, max_length=100)
    amount: float = Field(..., gt=0, le=10_000_000)
    frequency: Literal["weekly", "bi_weekly", "monthly", "bi_monthly", "quarterly", "yearly"] = "monthly"
    last_charged: Optional[date] = None
    currency: str = Field("INR", min_length=3, max_length=3)
    category: str = Field("Subscriptions", max_length=50)


class SubscriptionStatusRequest(BaseModel):
    status: Literal["active", "paused", "cancelled"]


# ==================== Goals Schemas ====================

class GoalCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    target_amount: float = Field(..., gt=0, le=1_000_000_000)
    current_amount: float = Field(0.0, ge=0, le=1_000_000_000)
    monthly_contribution: float = Field(0.0, ge=0, le=1_000_000_000)
    category: str = Field("Savings", max_length=50)
    currency: str = Field("INR", min_length=3, max_length=3)
    target_date: Optional[date] = None
    priority: Literal["high", "medium", "low"] = "medium"


class GoalContributeRequest(BaseModel):
    amount: float = Field(..., gt=0, le=1_000_000_000)


# ==================== Accounts & Bank/UPI Webhook Schemas ====================

class LinkedAccountCreateRequest(BaseModel):
    account_name: str = Field(..., min_length=2, max_length=120)
    account_type: Literal["bank", "upi", "credit_card", "wallet", "investment", "loan", "cash"]
    institution: Optional[str] = Field(None, max_length=120)
    masked_number: Optional[str] = Field(None, max_length=32)
    upi_vpa: Optional[str] = Field(None, max_length=120)
    balance: float = Field(0.0, ge=-1_000_000_000, le=1_000_000_000)
    currency: str = Field("INR", min_length=3, max_length=3)


class AccountBalanceUpdateRequest(BaseModel):
    balance: float = Field(..., ge=-1_000_000_000, le=1_000_000_000)


class UPIWebhookPayload(BaseModel):
    event_id: str = Field(..., min_length=4, max_length=128)
    utr_rrn: Optional[str] = Field(None, max_length=128)
    amount: float = Field(..., gt=0, le=100_000_000)
    transaction_type: Literal["debit", "credit"] = "debit"
    merchant: Optional[str] = Field(None, max_length=120)
    description: str = Field(..., min_length=1, max_length=300)
    payer_vpa: Optional[str] = Field(None, max_length=120)
    payee_vpa: Optional[str] = Field(None, max_length=120)
    payment_rail: Literal["UPI", "IMPS", "NEFT", "RTGS", "CARD", "NETBANKING"] = "UPI"
    currency: str = Field("INR", min_length=3, max_length=3)
    tx_date: Optional[date] = None
    provider: str = Field("upi_gateway", max_length=50)


class SimulateUPIRequest(BaseModel):
    amount: float = Field(..., gt=0, le=10_000_000)
    merchant: str = Field(..., min_length=1, max_length=100)
    transaction_type: Literal["debit", "credit"] = "debit"
    payee_vpa: Optional[str] = Field("merchant@okicici", max_length=120)


# ==================== AI Assistant Schemas ====================

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = Field(None, max_length=64)


class WipeDataRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)
    confirmation: Literal["DELETE ALL MY DATA"]
