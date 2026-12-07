from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    platform_url: str = "http://127.0.0.1:8000"
    agent_public_id: str = "agt_kb_sdk"
    agent_token: str = "demo-sdk-token"
    # sdk / gateway
    integration_mode: str = "sdk"

    llm_provider: str = "mock"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    llm_timeout_seconds: float = 20.0

    heartbeat_seconds: int = 30
    platform_timeout: float = 10.0

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def real_llm_enabled(self) -> bool:
        return self.llm_provider == "deepseek" and bool(self.deepseek_api_key)


settings = Settings()
