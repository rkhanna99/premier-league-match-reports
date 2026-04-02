from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = PROJECT_ROOT / "data"
RAW_DATA_ROOT = DATA_ROOT / "raw"
PROCESSED_DATA_ROOT = DATA_ROOT / "processed"
DEFAULT_SQLITE_PATH = PROCESSED_DATA_ROOT / "premier_league.db"


class Settings(BaseSettings):
    app_name: str = "Premier League Match Reports API"
    environment: str = "development"
    debug: bool = False
    database_url: str = f"sqlite:///{DEFAULT_SQLITE_PATH.resolve()}"
    raw_data_dir: Path = RAW_DATA_ROOT
    processed_data_dir: Path = PROCESSED_DATA_ROOT

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="PLMR_",
        extra="ignore",
    )


settings = Settings()
