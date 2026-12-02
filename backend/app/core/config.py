from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", "../.env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SONIQ AI"
    ENVIRONMENT: str = "development"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    CORS_ORIGIN_REGEX: str = r"https://.*\.vercel\.app"

    DATABASE_URL: str = ""
    DATA_DIR: str = "./data"
    MAX_UPLOAD_MB: int = 100
    RETENTION_HOURS: int = 168
    RATE_LIMIT_PER_MINUTE: int = 120
    MAX_WORKERS: int = 1

    AI_DEVICE: str = "auto"
    DEMUCS_MODEL: str = "htdemucs"
    WHISPER_ENABLED: bool = True
    WHISPER_MODEL_SIZE: str = "base"

    FRONTEND_URL: str = "http://localhost:3000"

    @property
    def postgres_enabled(self) -> bool:
        return self.DATABASE_URL.strip().startswith(("postgres://", "postgresql://"))

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        if "neon.tech" in url and "sslmode=" not in url:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}sslmode=require"
        return url

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        frontend = self.FRONTEND_URL.strip().rstrip("/")
        if frontend and frontend not in origins:
            origins.append(frontend)
        return origins

    @property
    def data_path(self) -> Path:
        path = Path(self.DATA_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def uploads_path(self) -> Path:
        path = self.data_path / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def stems_path(self) -> Path:
        path = self.data_path / "stems"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def db_path(self) -> Path:
        return self.data_path / "soniq.db"


settings = Settings()
