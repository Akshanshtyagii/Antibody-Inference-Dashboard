from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.config import get_settings
from app.core.logging_config import log_request_middleware, setup_logging
from app.core.model_loader import model_registry


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    # Warm-load models at startup (can be adjusted to lazy-load if desired)
    model_registry.load_deepviscosity()
    model_registry.load_deepstabp()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.api_title,
        version=settings.api_version,
        lifespan=lifespan,
    )
    # Allow cross-origin requests from frontend during local development.
    # In production, restrict `allow_origins` to trusted domains.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.middleware("http")(log_request_middleware)
    application.include_router(api_router)
    return application


app = create_app()

