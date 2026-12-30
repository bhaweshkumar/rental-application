"""Shared request-field types: trimmed non-blank strings and numbers that reject bool."""
from typing import Annotated

from pydantic import AfterValidator, Field


def _non_blank(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("must not be blank")
    return v


def non_blank_str(max_length: int):
    # Trim first (BeforeValidator would not see max_length); length is checked on the raw value.
    return Annotated[str, Field(min_length=1, max_length=max_length), AfterValidator(_non_blank)]


# strict float still accepts int (0, 5) but rejects True/False.
StrictFloat = Annotated[float, Field(strict=True, allow_inf_nan=False)]
