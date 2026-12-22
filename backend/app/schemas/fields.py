"""Validated field types shared by several request models."""

from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, StringConstraints

from app.utils.phone import normalize_nepal_mobile


def _no_control_characters(value: str) -> str:
    if any(ord(char) < 32 and char not in "\n\r\t" for char in value):
        raise ValueError("Contains characters that are not allowed")
    return value


def _single_line(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Contains characters that are not allowed")
    return value


Email = Annotated[EmailStr, AfterValidator(str.lower)]
Phone = Annotated[str, Field(max_length=30), AfterValidator(normalize_nepal_mobile)]
NewPassword = Annotated[str, Field(min_length=8, max_length=128)]
FullName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=100),
    AfterValidator(_single_line),
]
Bio = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=1000),
    AfterValidator(_no_control_characters),
]
YearsExperience = Annotated[int, Field(ge=0, le=60)]
