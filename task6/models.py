"""
Pydantic request / response models for the validation API.
"""

from typing import Any, Optional
from pydantic import BaseModel, Field


class FieldRule(BaseModel):
    """Rules for a single schema field."""

    type: str = Field(
        default="string",
        description="Data type: 'string' | 'number' | 'email' | 'url' | 'date'",
    )
    required: bool = Field(default=False, description="Whether the field is required")

    # string / number range constraints
    min: Optional[float] = Field(
        default=None,
        description="Min length (string) or min value (number)",
    )
    max: Optional[float] = Field(
        default=None,
        description="Max length (string) or max value (number)",
    )

    # date format override
    format: Optional[str] = Field(
        default=None,
        description="strptime format string for date fields (default: %Y-%m-%d)",
    )

    # custom error messages keyed by rule name
    messages: Optional[dict[str, str]] = Field(
        default=None,
        description="Custom error messages: { required, type, min, max, format }",
    )

    model_config = {"extra": "allow"}


class ValidateRequest(BaseModel):
    """Payload for POST /validate."""

    data: dict[str, Any] = Field(..., description="Object to validate")
    schema_: dict[str, FieldRule] = Field(
        ...,
        alias="schema",
        description="Validation schema mapping field names to rules",
    )

    model_config = {"populate_by_name": True}


class ValidateResponse(BaseModel):
    """Response from POST /validate."""

    valid: bool
    errors: list[str]