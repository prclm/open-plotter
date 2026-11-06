from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KUTTER_", env_file=".env")

    driver: str = "hpgl"
    cors_origins: list[str] = ["*"]


settings = Settings()
