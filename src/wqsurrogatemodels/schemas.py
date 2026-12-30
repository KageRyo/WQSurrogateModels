from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .enums import ModelTypeEnum
from .settings import MAX_MEASUREMENT

Measurement = Annotated[float, Field(ge=-MAX_MEASUREMENT, le=MAX_MEASUREMENT, allow_inf_nan=False)]


class AssessmentRequestSchema(BaseModel):
    DO: Measurement = Field(..., description="Dissolved oxygen saturation percentage.")
    BOD: Measurement = Field(..., description="Biochemical oxygen demand in mg/L.")
    NH3N: Measurement = Field(..., description="Ammonia nitrogen in mg/L.")
    EC: Measurement = Field(..., description="Electrical conductivity in umho/cm.")
    SS: Measurement = Field(..., description="Suspended solids in mg/L.")
    model_type: ModelTypeEnum = ModelTypeEnum.DIRECT_WQI5


class AssessmentResponseSchema(BaseModel):
    score: float
    category: str
    rating_range: str
    model_type: ModelTypeEnum
    latency_ms: float
    assessment: dict[str, str]
    warnings: list[str]


class AssessmentRowsResponseSchema(BaseModel):
    scores: list[float]
    model_type: ModelTypeEnum
    latency_ms: float


class PercentileResponseSchema(BaseModel):
    percentile: float


class CategoryCountSchema(BaseModel):
    category: str
    rating: int = Field(..., description="Number of dataset rows in this category.")


class CategoriesResponseSchema(BaseModel):
    data: list[CategoryCountSchema]


class HealthResponseSchema(BaseModel):
    status: str
    message: str
    default_model: ModelTypeEnum
    version: str


class ModelAvailabilitySchema(BaseModel):
    model_type: ModelTypeEnum
    available: bool


class ModelSummarySchema(ModelAvailabilitySchema):
    version: str | None


class ModelsResponseSchema(BaseModel):
    models: list[ModelSummarySchema]
    default_model: ModelTypeEnum


class ReadinessResponseSchema(BaseModel):
    status: Literal["ready", "not_ready"]
    message: str
    default_model: ModelTypeEnum
    dataset_available: bool
    dataset_required: bool
    models: list[ModelAvailabilitySchema]


class ErrorDetailSchema(BaseModel):
    code: str
    message: str


class ErrorResponseSchema(BaseModel):
    error: ErrorDetailSchema
