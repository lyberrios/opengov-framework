from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class BudgetPayload(BaseModel):
    """Domain-specific schema for public budget records."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    fiscal_year: int = Field(
        ge=1900,
        le=2100,
    )

    category: str = Field(min_length=1)
    subcategory: str | None = None

    # Decimal avoids floating-point precision errors
    # when working with financial data.
    amount_allocated: Decimal = Field(
        ge=0,
        allow_inf_nan=False,
    )

    amount_executed: Decimal | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )

    currency: str = Field(pattern=r"^[A-Z]{3}$")
