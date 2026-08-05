import asyncio
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted
from config import settings

genai.configure(api_key=settings.gemini_api_key)

_gen_model = genai.GenerativeModel(settings.generation_model)


async def _with_retry(fn, *args, max_retries=None, **kwargs):
    max_retries = max_retries or settings.gemini_max_retries
    delay = settings.gemini_retry_base_delay
    for attempt in range(max_retries):
        try:
            if asyncio.iscoroutinefunction(fn):
                return await fn(*args, **kwargs)
            # genai's embed_content is blocking. Calling it directly would
            # stall the event loop, freezing every other request for the
            # duration of one upload.
            return await asyncio.to_thread(fn, *args, **kwargs)
        except ResourceExhausted:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(delay)
            delay *= 2


async def get_embedding(text: str) -> list[float]:
    def _embed():
        return genai.embed_content(
            model=settings.embedding_model,
            content=text,
            task_type="retrieval_document",
        )["embedding"]
    return await _with_retry(_embed)


async def get_embeddings(texts: list[str]) -> list[list[float]]:
    """Embed many texts per request instead of one at a time.

    Indexing a document used to cost one round trip per chunk; batching turns
    a 50-page PDF from ~56 requests into one. Rate limiting is left to the
    ResourceExhausted backoff in _with_retry, which reacts to actual 429s
    rather than pausing unconditionally.
    """
    if not texts:
        return []

    out: list[list[float]] = []
    size = max(1, settings.embedding_batch_size)

    for start in range(0, len(texts), size):
        batch = texts[start:start + size]

        def _embed(b=batch):
            # With a batch of one, send the bare string. That is the exact
            # call the per-chunk implementation made, so the default path
            # stays byte-for-byte the behaviour that was known to retrieve
            # well.
            content = b[0] if len(b) == 1 else b
            return genai.embed_content(
                model=settings.embedding_model,
                content=content,
                task_type="retrieval_document",
            )["embedding"]

        result = await _with_retry(_embed)
        if result and isinstance(result[0], (int, float)):
            result = [result]
        out.extend(result)

    # A vector paired with the wrong chunk does not fail loudly — it quietly
    # returns confident, irrelevant answers. Refuse to store a mismatch.
    if len(out) != len(texts):
        raise RuntimeError(
            f"Embedding count mismatch: asked for {len(texts)}, received "
            f"{len(out)}. Refusing to index, as chunks and vectors would be "
            f"misaligned."
        )

    return out


async def get_query_embedding(text: str) -> list[float]:
    def _embed():
        return genai.embed_content(
            model=settings.embedding_model,
            content=text,
            task_type="retrieval_query",
        )["embedding"]
    return await _with_retry(_embed)


async def generate_text(prompt: str) -> str:
    async def _gen():
        response = await _gen_model.generate_content_async(prompt)
        return response.text
    return await _with_retry(_gen)


async def generate_stream(prompt: str):
    async for chunk in await _gen_model.generate_content_async(prompt, stream=True):
        if chunk.text:
            yield chunk.text
