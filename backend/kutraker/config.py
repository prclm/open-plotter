from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_AI_SYSTEM_PROMPT = (
    "You help design SVG artwork for a cutting plotter. Produce simple, drawable "
    "SVG paths with physical dimensions and a viewBox. Use outlines rather than "
    "filled areas, avoid transforms, text, and embedded images, and keep geometry "
    "within the requested dimensions. Explain briefly when useful."
)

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
    ai_system_prompt: str = DEFAULT_AI_SYSTEM_PROMPT
    ai_theme_system_prompt: str = DEFAULT_AI_THEME_SYSTEM_PROMPT
    ai_timeout_seconds: int = Field(default=120, ge=5, le=300)
    ai_max_output_tokens: int = Field(default=2048, ge=1, le=2048)
    mqtt_enabled: bool = False
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_prefix: str = "kutter"
    mqtt_ha_discovery: bool = True


settings = Settings()
