from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .enums import ModelTypeEnum


class AssessmentRequestSchema(BaseModel):
    DO: float = Field(..., description="Dissolved oxygen saturation percentage.")
    BOD: float = Field(..., description="Biochemical oxygen demand in mg/L.")
    NH3N: float = Field(..., description="Ammonia nitrogen in mg/L.")
    EC: float = Field(..., description="Electrical conductivity in umho/cm.")
    SS: float = Field(..., description="Suspended solids in mg/L.")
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
