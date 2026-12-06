from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Currency = Literal["ARS", "USD", "USDT"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Dated(Model):
    at: datetime

    @field_validator("at")
    @classmethod
    def utc(cls, v):
        if v.tzinfo is None or v > datetime.now(timezone.utc):
            raise ValueError("Fecha con zona horaria, no futura")
        return v.astimezone(timezone.utc)


class Movement(Dated):
    type: Literal[
        "income",
        "expense",
        "contribution",
        "withdrawal",
        "buy",
        "sell",
        "transfer",
        "dividend",
        "interest",
        "amortization",
        "subscription",
        "redemption",
        "fee",
        "tax",
        "split",
    ]
    account: str = Field(min_length=1, max_length=80)
    destination: str = Field(default="", max_length=80)
    instrument: str = Field(default="", max_length=120)
    currency: Currency
    amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=24, decimal_places=8)
    quantity: Decimal = Field(default=Decimal("0"), ge=0, max_digits=24, decimal_places=10)
    price: Decimal = Field(default=Decimal("0"), ge=0, max_digits=24, decimal_places=8)
    fees: Decimal = Field(default=Decimal("0"), ge=0, max_digits=24, decimal_places=8)
    taxes: Decimal = Field(default=Decimal("0"), ge=0, max_digits=24, decimal_places=8)
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def consistent(self):
        if self.type in ("buy", "sell", "subscription", "redemption", "split") and (not self.instrument or self.quantity <= 0):
            raise ValueError("Instrumento y cantidad positiva requeridos")
        if self.type in ("buy", "sell", "subscription", "redemption") and self.price <= 0:
            raise ValueError("Precio positivo requerido")
        if self.type == "transfer" and (not self.destination or self.destination == self.account):
            raise ValueError("Cuenta de destino distinta requerida")
        asset_transfer = self.type == "transfer" and bool(self.instrument) and self.quantity > 0
        if self.type not in ("buy", "sell", "subscription", "redemption", "split") and not asset_transfer and self.amount <= 0:
            raise ValueError("Importe positivo requerido")
        if self.type == "amortization" and (not self.instrument or self.quantity <= 0):
            raise ValueError("Amortización requiere instrumento y nominales cancelados")
        return self


class Instrument(Model):
    name: str = Field(min_length=1, max_length=100)
    ticker: str = Field(min_length=1, max_length=30)
    market: str = Field(min_length=1, max_length=50)
    currency: Currency
    type: Literal["stock", "cedear", "etf", "bond", "on", "fund"]
    quote_basis: Literal["unit", "per_100_nominal", "manual_only"] = "unit"
    underlying: str = Field(default="", max_length=80)
    issuer: str = Field(default="", max_length=80)
    sector: str = Field(default="", max_length=80)
    country: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def convention(self):
        if self.type in ("bond", "on") and self.quote_basis == "unit":
            raise ValueError("Bonos/ON: elegir por 100 nominales o valuación manual")
        return self


class Price(Dated):
    instrument: str
    value: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    currency: Currency
    source: str = Field(min_length=3, max_length=160)
    manual_total: bool = False
    account: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def total_account(self):
        if self.manual_total and not self.account:
            raise ValueError("Valuación total requiere cuenta específica para evitar duplicarla")
        return self


class Ratio(Dated):
    instrument: str
    certificates_per_underlying: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    source: str = Field(min_length=3, max_length=160)


class FX(Dated):
    base: Currency
    quote: Currency
    rate: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    source: str = Field(min_length=3, max_length=160)
    method: str = Field(min_length=3, max_length=160)


class Goal(Model):
    name: str = Field(min_length=1, max_length=100)
    currency: Currency
    target: Decimal = Field(gt=0)
    monthly: Decimal = Field(ge=0)
    horizon_months: int = Field(gt=0, le=600)
    priority: Literal["alta", "media", "baja"]


class Profile(Model):
    country: str = ""
    tax_residence: str = ""
    income_currency: str = ""
    expense_currency: str = ""
    goal_currency: str = ""
    debt_details: str = ""
    emergency_details: str = ""
    liquidity_needs: str = ""
    horizon_priority: str = ""
    loss_tolerance: str = ""
    loss_capacity: str = ""
    current_portfolio: str = ""
    restrictions: str = ""


class Scenario(Model):
    currency: Currency
    income: Decimal = Field(ge=0)
    expenses: Decimal = Field(ge=0)
    commitments: Decimal = Field(ge=0)
    reserve: Decimal = Field(ge=0)
    contribution: Decimal = Field(ge=0)
    months: int = Field(ge=1, le=600)
    annual_return: Decimal = Field(ge=Decimal("-0.95"), le=1)
    allocations: dict[str, Decimal] = Field(default_factory=dict)


class Trade(Dated):
    mode: Literal["simulation", "manual"]
    symbol: Literal["BTCUSDT", "ETHUSDT"]
    side: Literal["buy", "sell"]
    quantity: Decimal = Field(gt=0, max_digits=24, decimal_places=10)
    price: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    fees: Decimal = Field(default=Decimal("0"), ge=0)
    stop: Decimal = Field(default=Decimal("0"), ge=0)
    target: Decimal = Field(default=Decimal("0"), ge=0)
    note: str = Field(default="", max_length=500)


class Risk(Model):
    capital: Decimal = Field(default=Decimal("1000"), gt=0)
    risk_pct: Decimal = Field(default=Decimal("1"), gt=0, le=2)
    max_exposure_pct: Decimal = Field(default=Decimal("25"), gt=0, le=100)
    fee_bps: Decimal = Field(default=Decimal("10"), ge=0, le=100)
    slippage_bps: Decimal = Field(default=Decimal("5"), ge=0, le=100)
    paused: bool = True


class Signal(Model):
    symbol: Literal["BTCUSDT", "ETHUSDT"]
    action: Literal["ENTER_LONG", "WAIT", "HOLD", "EXIT"]
    as_of: datetime
    valid_until: datetime
    timeframe: Literal["15m"]
    entry_low: Decimal | None
    entry_high: Decimal | None
    stop_loss: Decimal | None
    take_profit: Decimal | None
    rationale: str = Field(max_length=700)
    invalidation: str = Field(max_length=400)
    risk_flags: list[str]


class SignalBatch(Model):
    signals: list[Signal]


class PlanReview(Model):
    explanation: str
    alternatives: list[str]
    limitations: list[str]


class Correction(Model):
    reason: str = Field(min_length=5, max_length=500)


class CSVInput(Model):
    content: str = Field(max_length=100000)


class AIRequest(Model):
    module: Literal["trading", "planning"]
    mode: Literal["simulation", "manual"] = "simulation"
