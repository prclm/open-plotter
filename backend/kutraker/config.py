from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KUTTER_", env_file=".env")

    driver: str = "hpgl"
    cors_origins: list[str] = ["*"]
    db_path: str = "/data/kutter.db"
    upload_dir: str = "/data/uploads"
    max_upload_bytes: int = 10 * 1024 * 1024


settings = Settings()
