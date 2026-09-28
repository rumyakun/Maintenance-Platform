"""Shared contract primitives independent from the API framework."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


NonEmptyStr = Annotated[
    str,
    Field(strict=True),
    StringConstraints(strip_whitespace=True, min_length=1),
]
OpaqueId = NonEmptyStr
VersionRef = NonEmptyStr
PositiveVersion = Annotated[int, Field(strict=True, ge=1)]
PositiveOrder = Annotated[int, Field(strict=True, ge=1)]


class ContractModel(BaseModel):
    """Strict base for wire-safe domain and transport contracts."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        use_enum_values=True,
        allow_inf_nan=False,
    )

    @field_validator("*", mode="after")
    @classmethod
    def reject_naive_datetimes(cls, value: Any) -> Any:
        if isinstance(value, datetime) and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError("system timestamps must include a timezone")
        return value
