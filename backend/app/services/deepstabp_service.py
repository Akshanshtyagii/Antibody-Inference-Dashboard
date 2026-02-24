import os
from typing import Optional

import httpx
from loguru import logger

from app.config import get_settings


settings = get_settings()


def call_deepstabp_http(
    sequence: str,
    *,
    antibody_id: str,
    api_url: Optional[str] = None,
    growth_temp: int = 37,
    mt_mode: str = "Lysate",
) -> float:
    """
    Call an existing deepStabP FastAPI service via HTTP.

    This is the recommended integration in production, since the original
    deepStabP model is very large (~7GB). You can run the reference API
    from the official repository / Docker image and point this function to it.

    Environment variable:
      DEEPSTABP_URL (or APP_DEEPSTABP_URL via Settings)
    """
    # For quick local testing we provide a deterministic stub if no external
    # deepStabP service is configured. If DEEPSTABP_URL is set it will be
    # used; otherwise use stub implementation.
    base_url = api_url or os.getenv("DEEPSTABP_URL")
    if not base_url:
        # Simple deterministic stub: compute stability score from sequence
        # (mean ASCII value normalized) so callers get a reproducible float.
        seq = sequence or ""
        if not seq:
            return 0.0
        val = sum(ord(c) for c in seq) / (len(seq) * 127.0)
        score = float(max(0.0, min(1.0, val)))
        logger.info("deepStabP stub used", extra={"antibody_id": antibody_id, "score": score})
        return score
    endpoint = f"{base_url.rstrip('/')}/api/v1/predict"

    payload = {
        "growth_temp": growth_temp,
        "mt_mode": mt_mode,
        "fasta": [
            {
                "header": antibody_id,
                "sequence": sequence,
            }
        ],
    }

    logger.info(
        "Calling deepStabP HTTP API",
        extra={
            "url": endpoint,
            "antibody_id": antibody_id,
        },
    )

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(endpoint, json=payload)
    except Exception as exc:
        logger.exception("deepStabP HTTP call failed")
        raise RuntimeError(f"deepStabP HTTP call failed: {exc}") from exc

    if resp.status_code != 200:
        logger.error(
            "deepStabP HTTP call returned error",
            extra={
                "status_code": resp.status_code,
                "body": resp.text[-1000:],
            },
        )
        raise RuntimeError(
            f"deepStabP HTTP call failed with status {resp.status_code}"
        )

    data = resp.json()
    pred = data.get("Prediction")
    if isinstance(pred, (int, float)):
        return float(pred)
    if isinstance(pred, dict):
        for key in ("Tm", "tm", "value"):
            if key in pred:
                return float(pred[key])
    raise RuntimeError("Unsupported deepStabP response format")

