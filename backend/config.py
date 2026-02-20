from pydantic_settings import BaseSettings, SettingsConfigDict
import os

# Resolve .env path relative to this file so it works from any CWD
_ENV_FILE = os.path.join(os.path.dirname(__file__), ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,   # empty OS env vars don't override .env values
    )

    tally_host: str = "localhost"
    tally_port: int = 9000
    tally_company_name: str = ""
    anthropic_api_key: str = ""
    database_url: str = "sqlite:///./tally_insights.db"

    @property
    def tally_url(self) -> str:
        return f"http://{self.tally_host}:{self.tally_port}"


settings = Settings()
