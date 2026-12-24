import uuid

from pydantic import BaseModel, Field


class MyCommissionOut(BaseModel):
    free_jobs: int = Field(description="How many first jobs have no commission")
    free_jobs_left: int
    rate_percent: int
    owed_paisa: int = Field(description="Commission from cash jobs, still to be paid")


class WorkerCommissionOut(BaseModel):
    provider_id: uuid.UUID
    provider_name: str
    finished_jobs: int
    total_paisa: int
    owed_paisa: int


class WorkerCommissionPage(BaseModel):
    items: list[WorkerCommissionOut]
    total: int


class CommissionPaid(BaseModel):
    amount_paisa: int = Field(ge=1, description="The amount owed that the admin saw")
