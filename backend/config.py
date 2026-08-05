from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    gemini_api_key: str
    database_url: str = "sqlite+aiosqlite:///./documents.db"
    chroma_path: str = "./chroma_db"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    # Set true when served over HTTPS (HF Spaces); false for plain-http local dev.
    session_cookie_secure: bool = False
    # "lax" is right when the app is its own top-level page. Use "none" when it
    # is embedded in a cross-site iframe (a Hugging Face Space page), or the
    # browser withholds the cookie and every request looks like a new visitor.
    session_cookie_samesite: str = "lax"
    chunk_size: int = 500
    chunk_overlap: int = 50
    top_k_chunks: int = 5
    embedding_model: str = "models/gemini-embedding-001"
    # Chunks embedded per API request. Gemini caps a batch at 100.
    embedding_batch_size: int = 64
    # Retry budget for rate-limited Gemini calls. Someone is waiting on the
    # other end, so this is deliberately short: better a clear error in
    # seconds than a spinner that pays out a minute later.
    gemini_max_retries: int = 3
    gemini_retry_base_delay: float = 2.0
    # Intent classification runs locally by default. It only picks one of four
    # prompt instructions, and spending a generation call on it doubled the
    # per-question quota cost. Set true to restore the model-based version.
    llm_query_analysis: bool = False
    generation_model: str = "gemini-3-flash-preview"

    class Config:
        env_file = ".env"


settings = Settings()
