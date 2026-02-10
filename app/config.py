from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_env: str = "development"
    app_debug: bool = False
    app_base_url: str = "https://your-domain.com"

    # Twilio
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_whatsapp_number: str = "whatsapp:+14155238886"

    # Supabase
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_storage_bucket: str = "voice-notes"

    # Transcription
    transcription_provider: str = "deepgram"  # "deepgram" or "whisper"
    deepgram_api_key: str = ""
    openai_api_key: str = ""

    # AI Analysis
    ai_analysis_provider: str = "openai"  # "openai" or "anthropic"
    anthropic_api_key: str = ""

    # Conversation
    idle_timeout_minutes: int = 30
    max_voice_note_size_mb: int = 16

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
