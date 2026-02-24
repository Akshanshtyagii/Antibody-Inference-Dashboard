import os
from pathlib import Path
from typing import Tuple, Optional

import httpx
from loguru import logger

from app.config import get_settings


settings = get_settings()

DEEPVISCOSITY_ROOT = Path(__file__).resolve().parents[3] / "models" / "DeepViscosity"


def _ensure_workdir() -> Path:
    if not DEEPVISCOSITY_ROOT.exists():
        raise RuntimeError(
            f"DeepViscosity repository not found at {DEEPVISCOSITY_ROOT}. "
            "Clone it under models/DeepViscosity."
        )
    return DEEPVISCOSITY_ROOT


def _stub_score_from_sequence(heavy_chain: str, light_chain: str) -> Tuple[str, float]:
    seq_combined = (heavy_chain or "") + (light_chain or "")
    if not seq_combined:
        return "LOW", 0.0
    score = ((sum(ord(c) for c in seq_combined) % 100) / 100.0)
    clazz = "HIGH" if score >= 0.5 else "LOW"
    return clazz, float(score)


def run_deepviscosity_single(
    antibody_id: str, heavy_chain: str, light_chain: str, *, api_url: Optional[str] = None
) -> Tuple[str, float]:
    """Run DeepViscosity: either call external service (if `DEEPVISCOSITY_URL`
    or `api_url` provided) or fall back to a deterministic local stub.
    """
    base_url = api_url or os.getenv("DEEPVISCOSITY_URL")
    if base_url:
        endpoint = f"{base_url.rstrip('/')}/api/v1/predict"
        payload = {
            "antibody_id": antibody_id,
            "heavy_chain": heavy_chain,
            "light_chain": light_chain,
        }
        try:
            with httpx.Client(timeout=120.0) as client:
                resp = client.post(endpoint, json=payload)
        except Exception as exc:
            logger.exception("DeepViscosity HTTP call failed")
            raise RuntimeError(f"DeepViscosity HTTP call failed: {exc}") from exc

        if resp.status_code != 200:
            logger.error("DeepViscosity HTTP call returned error", extra={"status_code": resp.status_code, "body": resp.text[:500]})
            raise RuntimeError(f"DeepViscosity HTTP call failed with status {resp.status_code}")

        data = resp.json()
        # Expecting {'predicted_class': 'HIGH'|'LOW', 'score': float}
        predicted_class = data.get("predicted_class") or data.get("DeepViscosity_class")
        score = data.get("score") or data.get("Prob_Mean")
        if predicted_class is None or score is None:
            raise RuntimeError("Unsupported DeepViscosity response format")
        return str(predicted_class), float(score)

    # Fallback: deterministic local stub
    clazz, score = _stub_score_from_sequence(heavy_chain, light_chain)
    logger.info("DeepViscosity stub used", extra={"antibody_id": antibody_id, "score": score, "class": clazz})
    return clazz, score

