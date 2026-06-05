from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "customer-service-agent"
    app_env: str = "dev"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/customer_agent"

    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_chat_model: str = "qwen-plus"
    dashscope_embedding_model: str = "text-embedding-v3"

    embedding_dim: int = 1024
    rag_top_k: int = 4
    rag_max_history: int = 8  # deprecated: use memory_max_turns
    upload_dir: str = "backend/data/uploads"

    agent_enabled: bool = True
    agent_max_steps: int = 4
    agent_router_model: str = "qwen-plus"
    agent_answer_model: str = "qwen-plus"
    agent_enable_thinking_steps: bool = True
    rag_score_threshold: float = 0.35
    rag_score_min_gap: float = 0.003
    rag_score_floor: float = 0.01

    memory_max_turns: int = 8
    memory_max_prompt_tokens: int = 12000
    memory_summary_trigger_turns: int = 12
    memory_summary_max_chars: int = 500
    memory_max_user_chars: int = 8000

    log_llm_payload: bool = False

    rag_hybrid_enabled: bool = True
    rag_keyword_top_k: int = 8

    business_tools_enabled: bool = True

    auth_secret_key: str = "replace_this_for_production"
    access_token_expire_minutes: int = 720

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
