"""Configuration for BellosData US Contractor Safety, Environmental & Federal Risk MCP."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Optional free official US Government API keys (EPA ECHO & USAspending require ZERO keys!)
    sam_api_key: str = ""
    dol_api_key: str = ""

    # Official Base URLs
    epa_echo_base_url: str = "https://echodata.epa.gov/echo"
    usaspending_base_url: str = "https://api.usaspending.gov/api/v2"
    sam_exclusions_base_url: str = "https://api.sam.gov/entity-information/v4"
    dol_osha_base_url: str = "https://apiprod.dol.gov/v4/get/OSHA"

    # HTTP & Caching
    http_timeout_seconds: float = 20.0
    cache_ttl_seconds: int = 3600

    # Freemium SaaS & Hosting
    public_base_url: str = "https://us-mcp.bellosdata.co.uk"
    upgrade_checkout_url: str = "https://buy.stripe.com/aFaeVd1necFY9wu4Mt0Ny01"
    enforce_freemium_gates: bool = True
    free_monthly_vet_limit: int = 10
    storage_backend: str = "sqlite"
    firestore_project_id: str = "bellosdata-mcp"
    telemetry_db_path: str = "data/telemetry.db"
    stripe_webhook_secret: str = ""
    admin_analytics_key: str = ""

    host: str = "0.0.0.0"
    port: int = 8000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
