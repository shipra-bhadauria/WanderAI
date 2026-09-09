# config.py
"""
Central configuration for WanderAI.

Every external API key is OPTIONAL. If a key is missing or invalid, the
relevant tool (see tools/*.py) falls back to realistic mock/offline data
instead of raising — the app is designed to run start-to-finish even with
an empty .env file. `settings.demo_mode` tells the rest of the app whether
a live OpenAI key is configured, so the UI can show a friendly "Demo mode"
badge instead of silently degrading.
"""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    openai_api_key: str = ""
    model_name: str = "gpt-4o-mini"
    temperature: float = 0.3
    max_tokens: int = 4096

    # Tools — all optional. Empty string disables the live call and the
    # tool automatically uses its mock/offline fallback instead.
    tavily_api_key: str = ""
    openweather_api_key: str = ""
    geoapify_api_key: str = ""
    aviationstack_api_key: str = ""
    exchange_rate_base_url: str = "https://open.er-api.com/v6/latest"

    # RAG
    chroma_persist_dir: str = str(BASE_DIR / "chroma_db")

    # App
    max_revisions: int = 3
    app_name: str = "WanderAI"
    debug: bool = True

    @property
    def has_openai_key(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.strip())

    @property
    def demo_mode(self) -> bool:
        """True when there is no usable OpenAI key. In demo mode the planner,
        optimiser and writer agents use deterministic offline logic instead
        of calling the LLM, so the full pipeline still produces a real
        itinerary — nothing crashes, nothing hangs waiting on a 401."""
        return not self.has_openai_key


settings = Settings()

if __name__ == "__main__":
    print("✅ Config loaded successfully")
    print(f"   Model: {settings.model_name}")
    print(f"   App: {settings.app_name}")
    print(f"   Debug: {settings.debug}")
    print(f"   Demo mode (no OpenAI key configured): {settings.demo_mode}")
