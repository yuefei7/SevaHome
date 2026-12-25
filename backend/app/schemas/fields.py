"""Validated field types shared by several request models."""

from datetime import time
from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field, StringConstraints

from app.core.security import is_common_password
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


def _not_common(value: str) -> str:
    if is_common_password(value):
        raise ValueError("Too many people use this password. Choose one that is harder to guess")
    return value


NewPassword = Annotated[str, Field(min_length=8, max_length=128), AfterValidator(_not_common)]
FullName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=100),
    AfterValidator(_single_line),
]


def _bounded_text(min_length: int, max_length: int):
    return StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)


CategoryName = Annotated[str, _bounded_text(2, 60), AfterValidator(_single_line)]
CategoryDescription = Annotated[str, _bounded_text(0, 300), AfterValidator(_single_line)]
Municipality = Annotated[str, _bounded_text(2, 60), AfterValidator(_single_line)]
WardNo = Annotated[int, Field(ge=1, le=32)]
Tole = Annotated[str, _bounded_text(2, 100), AfterValidator(_single_line)]
Landmark = Annotated[str, _bounded_text(0, 200), AfterValidator(_single_line)]
CareNotes = Annotated[str, _bounded_text(0, 1000), AfterValidator(_no_control_characters)]
OptionalReason = Annotated[str, _bounded_text(0, 500), AfterValidator(_no_control_characters)]
MessageBody = Annotated[str, _bounded_text(1, 1000), AfterValidator(_no_control_characters)]
ReviewComment = Annotated[str, _bounded_text(0, 1000), AfterValidator(_no_control_characters)]
Rating = Annotated[int, Field(ge=1, le=5)]
ComplaintText = Annotated[str, _bounded_text(10, 1000), AfterValidator(_no_control_characters)]
ComplaintAnswer = Annotated[str, _bounded_text(5, 1000), AfterValidator(_no_control_characters)]
RejectionReason = Annotated[str, _bounded_text(5, 500), AfterValidator(_no_control_characters)]
# Money is always whole paisa. The top rate, Rs 10,000 an hour, catches typing mistakes.
HourlyRatePaisa = Annotated[int, Field(ge=100, le=1_000_000)]
Bio = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=1000),
    AfterValidator(_no_control_characters),
]


def _whole_hour(value: time) -> time:
    if value.tzinfo or value != time(value.hour):
        raise ValueError("Choose a whole hour")
    return value


WholeHour = Annotated[time, AfterValidator(_whole_hour)]
YearsExperience = Annotated[int, Field(ge=0, le=60)]
