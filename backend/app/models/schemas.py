from typing import Literal, List

from pydantic import BaseModel, Field, field_validator

from app.config import get_settings


settings = get_settings()


class AntibodyInput(BaseModel):
    antibody_id: str = Field(..., min_length=1)
    heavy_chain: str = Field(..., min_length=1)
    light_chain: str = Field(..., min_length=1)

    @field_validator("antibody_id", "heavy_chain", "light_chain")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field must be non-empty")
        return v.strip()

    @field_validator("heavy_chain", "light_chain")
    @classmethod
    def validate_amino_acids(cls, v: str) -> str:
        allowed = set(settings.allowed_aa_chars)
        upper_seq = v.strip().upper()
        invalid = {ch for ch in upper_seq if ch not in allowed}
        if invalid:
            raise ValueError(
                f"Sequence contains invalid amino acid characters: {''.join(sorted(invalid))}"
            )
        return upper_seq


class PredictionMetadata(BaseModel):
    latency_ms: float
    model_version: str
    model_name: str


class ViscosityPrediction(BaseModel):
    antibody_id: str
    predicted_class: Literal["LOW", "HIGH"]
    score: float | None = None
    metadata: PredictionMetadata


class StabilityPrediction(BaseModel):
    antibody_id: str
    stability_score: float
    metadata: PredictionMetadata


class BatchPredictionItem(BaseModel):
    antibody_id: str
    heavy_chain: str
    light_chain: str
    result: dict


class BatchPredictionResponse(BaseModel):
    model_name: str
    model_version: str
    total_items: int
    processed_items: int
    latency_ms: float
    results: List[BatchPredictionItem]


class HealthModelStatus(BaseModel):
    name: str
    loaded: bool
    version: str


class HealthResponse(BaseModel):
    status: Literal["running", "degraded", "down"]
    uptime_seconds: float
    models: List[HealthModelStatus]

