import time
from dataclasses import dataclass
from typing import Any

from loguru import logger

from app.config import get_settings
from app.services.deepviscosity_service import _ensure_workdir as ensure_deepviscosity_repo


settings = get_settings()


@dataclass
class LoadedModel:
    name: str
    version: str
    obj: Any | None
    loaded: bool
    load_latency_ms: float


class ModelRegistry:
    def __init__(self) -> None:
        self.deepviscosity: LoadedModel | None = None
        self.deepstabp: LoadedModel | None = None
        self._startup_time = time.time()

    @property
    def uptime_seconds(self) -> float:
        return time.time() - self._startup_time

    def load_deepviscosity(self) -> LoadedModel:
        start = time.perf_counter()
        try:
            logger.info("Loading DeepViscosity model...")
            ensure_deepviscosity_repo()
            obj = object()
            latency_ms = (time.perf_counter() - start) * 1000
            self.deepviscosity = LoadedModel(
                name="DeepViscosity",
                version=settings.deepviscosity_model_version,
                obj=obj,
                loaded=True,
                load_latency_ms=latency_ms,
            )
            logger.info(
                "DeepViscosity model loaded",
                extra={"latency_ms": latency_ms, "version": settings.deepviscosity_model_version},
            )
        except Exception:
            latency_ms = (time.perf_counter() - start) * 1000
            logger.exception("Failed to load DeepViscosity model")
            self.deepviscosity = LoadedModel(
                name="DeepViscosity",
                version=settings.deepviscosity_model_version,
                obj=None,
                loaded=False,
                load_latency_ms=latency_ms,
            )
        return self.deepviscosity

    def load_deepstabp(self) -> LoadedModel:
        start = time.perf_counter()
        try:
            logger.info("Loading deepStabP model...")
            # TODO: integrate real deepStabP model loading from models/deepStabP
            obj = object()
            latency_ms = (time.perf_counter() - start) * 1000
            self.deepstabp = LoadedModel(
                name="deepStabP",
                version=settings.deepstabp_model_version,
                obj=obj,
                loaded=True,
                load_latency_ms=latency_ms,
            )
            logger.info(
                "deepStabP model loaded",
                extra={"latency_ms": latency_ms, "version": settings.deepstabp_model_version},
            )
        except Exception:
            latency_ms = (time.perf_counter() - start) * 1000
            logger.exception("Failed to load deepStabP model")
            self.deepstabp = LoadedModel(
                name="deepStabP",
                version=settings.deepstabp_model_version,
                obj=None,
                loaded=False,
                load_latency_ms=latency_ms,
            )
        return self.deepstabp


model_registry = ModelRegistry()

