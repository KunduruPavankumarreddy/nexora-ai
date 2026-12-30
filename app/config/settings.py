
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # LLM Configuration
    LLM_PROVIDER: str = "ollama"

    API_KEY: SecretStr = SecretStr("")
    MAX_INFLIGHT: int = Field(default=2, ge=1, le=32)
    REQUESTS_PER_MINUTE: int = Field(default=60, ge=1, le=100000)
    ALLOW_DATABASE: bool = False
    ENABLE_DOCS: bool = False
    ALLOW_WEB: bool = False
    TRACE_ENABLED: bool = True
    TRACE_FILE: str = ".observability/traces.jsonl"
    TRACE_MAX_BYTES: int = Field(default=20_000_000, ge=10000)
    # API Keys
    GROQ_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    TAVILY_API_KEY: str = ""

    # Provider Models
    GROQ_MODEL: str = ""
    GEMINI_MODEL: str = ""

    # Ollama Configuration
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    LLM_MODEL: str = "qwen3:1.7b"

    # Database
    DATABASE_URL: str = "sqlite:///./enterprise.db"

    # Generation Settings
    TEMPERATURE: float = 0.0
    MAX_RETRIES: int = 3
    REQUEST_TIMEOUT: int = 120
    PYTHON_EXECUTION_TIMEOUT: int = 5
    PYTHON_MAX_OUTPUT_LENGTH: int = 10_000

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
