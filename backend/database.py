import chromadb
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from config import settings

engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# ChromaDB persistent client — path is configurable so prod can point at a mounted disk
chroma_client = chromadb.PersistentClient(path=settings.chroma_path)
chunks_collection = chroma_client.get_or_create_collection(
    name="document_chunks",
    metadata={"hnsw:space": "cosine"},
)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


async def init_db():
    from sqlalchemy import text, inspect
    from models import Document, QueryHistory  # noqa: F401
    async with engine.begin() as conn:
        # Drop legacy chunks table if it exists from the old SQLite-based design
        await conn.execute(text("DROP TABLE IF EXISTS chunks"))
        await conn.run_sync(Base.metadata.create_all)

        # create_all won't alter tables that already exist, so databases
        # predating session scoping need the column added by hand.
        def _existing_columns(sync_conn, table):
            return {c["name"] for c in inspect(sync_conn).get_columns(table)}

        for table in ("documents", "query_history"):
            columns = await conn.run_sync(_existing_columns, table)
            if "session_id" not in columns:
                await conn.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN session_id VARCHAR")
                )
                await conn.execute(
                    text(
                        f"CREATE INDEX IF NOT EXISTS ix_{table}_session_id "
                        f"ON {table} (session_id)"
                    )
                )
