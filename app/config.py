from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    telegram_bot_token: str
    admin_user_id: int

    quota_per_day: int = 5
    max_html_bytes: int = 10 * 1024 * 1024
    max_image_bytes: int = 5 * 1024 * 1024
    max_images_per_page: int = 20
    max_zip_bytes: int = 40 * 1024 * 1024
    fetch_timeout_seconds: int = 15

    db_path: str = "/data/bot.db"
    temp_dir: str = "/tmp/any-to-any"

    log_level: str = "INFO"
