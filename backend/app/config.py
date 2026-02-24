from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    api_title: str = "Antibody Inference API"
    api_version: str = "0.1.0"

    max_batch_size: int = 128

    allowed_aa_chars: str = "ACDEFGHIKLMNPQRSTVWY"

    deepviscosity_model_version: str = "DeepViscosity-v1"
    deepstabp_model_version: str = "DeepStabP-v1"

    class Config:
        env_prefix = "APP_"
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    return Settings()

