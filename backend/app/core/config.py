from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Run uvicorn / pytest from backend/ so ".env" is found.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    cors_origins: str = "http://localhost:3000"  # comma-separated
    supabase_url: str
    supabase_anon_key: str
    database_url: str  # the RLS-bound `app_api` login role, via the transaction pooler (port 6543)
    supabase_jwt_secret: str = ""  # only for legacy HS256 projects; empty = JWKS (asymmetric) only
    supabase_service_role_key: str = ""  # read ONLY by app/core/service_role.py
    ml_timeout_seconds: float = 3

    @property
    def issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.issuer}/.well-known/jwks.json"

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
