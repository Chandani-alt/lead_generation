from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # MongoDB
    mongodb_url: str = "mongodb://localhost:27017/"
    db_name: str = "data-scrapping"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # API Keys
    google_maps_api_key: Optional[str] = None
    yelp_api_key: Optional[str] = None
    hunter_api_key: Optional[str] = None
    clearbit_api_key: Optional[str] = None

    # Scraping
    max_concurrent_tasks: int = 100
    website_timeout: int = 15
    max_pages_per_website: int = 10
    request_delay_min: float = 0.5
    request_delay_max: float = 1.5

    # Browser Pool
    browser_pool_size: int = 5
    browser_headless: bool = True

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_reload: bool = False

    # Cache
    cache_ttl: int = 3600
    cache_enabled: bool = True

    # Celery
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # Logging
    log_level: str = "INFO"
    log_file: str = "logs/app.log"

    # Export
    export_dir: str = "exports/"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()
