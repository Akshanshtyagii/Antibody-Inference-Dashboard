import csv
import io
import time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from loguru import logger

from app.config import get_settings
from app.core.model_loader import model_registry
from app.services.deepviscosity_service import run_deepviscosity_single
from app.services.deepstabp_service import call_deepstabp_http
from app.models.schemas import (
    AntibodyInput,
    BatchPredictionItem,
    BatchPredictionResponse,
    HealthModelStatus,
    HealthResponse,
    PredictionMetadata,
    StabilityPrediction,
    ViscosityPrediction,
)


router = APIRouter()


SettingsDep = Annotated[object, Depends(get_settings)]


@router.get("/health", response_model=HealthResponse)
def health_check(settings: SettingsDep):
    deepvisc = model_registry.deepviscosity or model_registry.load_deepviscosity()
    deepstabp = model_registry.deepstabp or model_registry.load_deepstabp()

    models = [
        HealthModelStatus(
            name=deepvisc.name,
            loaded=deepvisc.loaded,
            version=deepvisc.version,
        ),
        HealthModelStatus(
            name=deepstabp.name,
            loaded=deepstabp.loaded,
            version=deepstabp.version,
        ),
    ]

    status_value: Literal["running", "degraded", "down"]
    if all(m.loaded for m in models):
        status_value = "running"
    elif any(m.loaded for m in models):
        status_value = "degraded"
    else:
        status_value = "down"

    return HealthResponse(
        status=status_value,
        uptime_seconds=model_registry.uptime_seconds,
        models=models,
    )


@router.post("/predict/viscosity", response_model=ViscosityPrediction)
def predict_viscosity(payload: AntibodyInput, settings: SettingsDep):
    model = model_registry.deepviscosity or model_registry.load_deepviscosity()
    if not model.loaded or model.obj is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DeepViscosity model is not available",
        )

    start = time.perf_counter()

    logger.info(
        "Running DeepViscosity prediction",
        extra={
            "antibody_id": payload.antibody_id,
            "heavy_len": len(payload.heavy_chain),
            "light_len": len(payload.light_chain),
        },
    )

    try:
        predicted_class, score = run_deepviscosity_single(
            antibody_id=payload.antibody_id,
            heavy_chain=payload.heavy_chain,
            light_chain=payload.light_chain,
        )
    except Exception as exc:
        logger.exception("DeepViscosity prediction failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"DeepViscosity prediction failed: {exc}",
        ) from exc

    latency_ms = (time.perf_counter() - start) * 1000

    metadata = PredictionMetadata(
        latency_ms=latency_ms,
        model_version=model.version,
        model_name=model.name,
    )
    return ViscosityPrediction(
        antibody_id=payload.antibody_id,
        predicted_class=predicted_class,
        score=score,
        metadata=metadata,
    )


@router.post("/predict/stability", response_model=StabilityPrediction)
def predict_stability(payload: AntibodyInput, settings: SettingsDep):
    model = model_registry.deepstabp or model_registry.load_deepstabp()
    if not model.loaded or model.obj is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="deepStabP model is not available",
        )

    start = time.perf_counter()

    logger.info(
        "Running deepStabP prediction",
        extra={
            "antibody_id": payload.antibody_id,
            "heavy_len": len(payload.heavy_chain),
            "light_len": len(payload.light_chain),
        },
    )

    try:
        # For deepStabP, we currently call an external FastAPI service
        # (recommended, since the reference model is very large).
        stability_score = call_deepstabp_http(
            sequence=payload.heavy_chain + payload.light_chain,
            antibody_id=payload.antibody_id,
        )
    except Exception as exc:
        logger.exception("deepStabP prediction failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"deepStabP prediction failed: {exc}",
        ) from exc

    latency_ms = (time.perf_counter() - start) * 1000

    metadata = PredictionMetadata(
        latency_ms=latency_ms,
        model_version=model.version,
        model_name=model.name,
    )
    return StabilityPrediction(
        antibody_id=payload.antibody_id,
        stability_score=stability_score,
        metadata=metadata,
    )


@router.post("/predict/batch", response_model=BatchPredictionResponse)
async def predict_batch(
    model_name: Literal["viscosity", "stability"],
    settings: SettingsDep,
    file: UploadFile = File(...),
):
    if file.content_type not in ("text/csv", "application/vnd.ms-excel"):
        raise HTTPException(status_code=400, detail="Only CSV files are supported")

    raw_bytes = await file.read()
    text = raw_bytes.decode("utf-8")
    reader = csv.DictReader(io.StringIO(text))

    expected_fields = ["antibody_id", "heavy_chain", "light_chain"]
    if reader.fieldnames != expected_fields:
        raise HTTPException(
            status_code=400,
            detail=f"CSV header must be exactly: {','.join(expected_fields)}",
        )

    rows = list(reader)
    total_items = len(rows)

    if total_items == 0:
        raise HTTPException(status_code=400, detail="CSV contains no rows")

    if total_items > settings.max_batch_size:
        raise HTTPException(
            status_code=400,
            detail=f"Batch size {total_items} exceeds limit of {settings.max_batch_size}",
        )

    logger.info(
        "Batch prediction requested",
        extra={"model_name": model_name, "items": total_items},
    )

    start = time.perf_counter()
    results: list[BatchPredictionItem] = []

    for row in rows:
        try:
            item = AntibodyInput(
                antibody_id=row["antibody_id"],
                heavy_chain=row["heavy_chain"],
                light_chain=row["light_chain"],
            )
        except Exception as exc:
            logger.warning(
                "Skipping invalid row in batch",
                extra={"error": str(exc), "antibody_id": row.get("antibody_id")},
            )
            continue

        if model_name == "viscosity":
            single = predict_viscosity(item, settings)  # type: ignore[arg-type]
            result_payload = {
                "predicted_class": single.predicted_class,
                "score": single.score,
            }
        else:
            single = predict_stability(item, settings)  # type: ignore[arg-type]
            result_payload = {
                "stability_score": single.stability_score,
            }

        results.append(
            BatchPredictionItem(
                antibody_id=item.antibody_id,
                heavy_chain=item.heavy_chain,
                light_chain=item.light_chain,
                result=result_payload,
            )
        )

    latency_ms = (time.perf_counter() - start) * 1000

    model_version = (
        (model_registry.deepviscosity or model_registry.load_deepviscosity()).version
        if model_name == "viscosity"
        else (model_registry.deepstabp or model_registry.load_deepstabp()).version
    )

    return BatchPredictionResponse(
        model_name="DeepViscosity" if model_name == "viscosity" else "deepStabP",
        model_version=model_version,
        total_items=total_items,
        processed_items=len(results),
        latency_ms=latency_ms,
        results=results,
    )

