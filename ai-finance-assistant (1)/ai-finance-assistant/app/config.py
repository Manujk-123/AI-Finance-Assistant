from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./finance.db"
    # Below this confidence the categorizer says "Other" instead of guessing.
    min_confidence: float = 0.45
    artifacts_dir: Path = BASE_DIR / "ml" / "artifacts"


settings = Settings()
