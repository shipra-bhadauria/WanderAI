# config.py
from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env")

    # LLM
    openai_api_key: str
    model_name: str = "gpt-4o-mini"
    temperature: float = 0.3
    max_tokens: int = 4096

    # Tools
    tavily_api_key: str
    openweather_api_key: str
    geoapify_api_key: str
    aviationstack_api_key: str
    exchange_rate_base_url: str = "https://open.er-api.com/v6/latest"

    # RAG
    chroma_persist_dir: str = "./chroma_db"

    # App
    max_revisions: int = 3
    app_name: str = "WanderAI"
    debug: bool = True

settings = Settings()

if __name__ == "__main__":
    print(f"✅ Config loaded successfully")
    print(f"   Model: {settings.model_name}")
    print(f"   App: {settings.app_name}")
    print(f"   Debug: {settings.debug}")