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
    # Chunks per embedding request. Batching made indexing dramatically
    # faster, but batched vectors could not be confirmed to come back in
    # request order, and a misaligned vector produces confident nonsense
    # rather than an error. Back to one per request until that is verified
    # against the live API; raise it only after checking retrieval quality.
    embedding_batch_size: int = 1
    # Retry budget for rate-limited Gemini calls. Someone is waiting on the
    # other end, so this is deliberately short: better a clear error in
    # seconds than a spinner that pays out a minute later.
    gemini_max_retries: int = 3
    gemini_retry_base_delay: float = 2.0
    # Model-based query analysis, as originally written. The local classifier
    # halves the generation calls per question, but it also changes which
    # instruction the RAG prompt carries, so it is off by default while
    # answer quality is the concern. Set false to halve quota use again.
    llm_query_analysis: bool = True
    generation_model: str = "gemini-3-flash-preview"

    class Config:
        env_file = ".env"


settings = Settings()
