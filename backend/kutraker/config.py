from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KUTTER_", env_file=".env")

    driver: str = "hpgl"
    cors_origins: list[str] = ["*"]
    db_path: str = "/data/kutter.db"
    upload_dir: str = "/data/uploads"
    max_upload_bytes: int = 10 * 1024 * 1024
    api_key: str | None = None  # if set, required as X-API-Key header (or ?api_key= for WebSocket)
    mqtt_enabled: bool = False
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_prefix: str = "kutter"
    mqtt_ha_discovery: bool = True


settings = Settings()
