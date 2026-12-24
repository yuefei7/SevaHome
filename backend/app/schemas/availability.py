from datetime import datetime, time
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.fields import WholeHour


class WorkingDay(BaseModel):
    """Working hours on one weekday, by the clock in Nepal."""

    weekday: Annotated[int, Field(ge=0, le=6, description="0 is Monday, 6 is Sunday")]
    start_time: WholeHour
    end_time: WholeHour

    @model_validator(mode="after")
    def end_after_start(self) -> Self:
        if self.end_time <= self.start_time:
            raise ValueError("The end must be later than the start")
        return self


class Availability(BaseModel):
    """The whole week. Weekdays left out are days off."""

    days: list[WorkingDay] = Field(max_length=7)


class AvailabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: int
    start_time: time
    end_time: time


class SlotOut(BaseModel):
    start: datetime
    max_hours: int = Field(description="Longest booking that can start at this time")
