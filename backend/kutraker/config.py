from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_AI_THEME_SYSTEM_PROMPT = (
    "Create a color theme for an application. Return only a non-empty JSON object "
    "mapping these CSS variables to hex colors (#RGB, #RGBA, #RRGGBB, or #RRGGBBAA): "
    "--app-bg, --app-surface, --app-surface-raised, --app-border, --app-text, "
    "--app-muted, --app-accent, --app-accent-hover. Do not include any other keys, "
    "CSS rules, markdown, or explanations."
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KUTTER_", env_file=".env")

    driver: str = "hpgl"
    cors_origins: list[str] = ["*"]
    db_path: str = "/data/kutter.db"
    upload_dir: str = "/data/uploads"
    themes_dir: str = "/data/themes"
    max_upload_bytes: int = 10 * 1024 * 1024
    api_key: str | None = None  # if set, required as X-API-Key header (or ?api_key= for WebSocket)
    ai_base_url: str | None = None
    ai_api_key: str | None = None
    ai_model: str | None = None
    ai_system_prompt: str | None = None  # Deprecated and ignored; retained for existing .env files.
    ai_theme_system_prompt: str = DEFAULT_AI_THEME_SYSTEM_PROMPT
    motif_provider: str | None = None
    shape_journey_url: str | None = None
    mqtt_enabled: bool = False
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_prefix: str = "kutter"
    mqtt_ha_discovery: bool = True


settings = Settings()
