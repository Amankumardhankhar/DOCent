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
    generation_model: str = "gemini-3-flash-preview"

    class Config:
        env_file = ".env"


settings = Settings()
