"""
Multi-step AI workflow:
  Step 1 - Analyze query  : classify intent, extract keywords
  Step 2 - Retrieve context: semantic search over chunks
  Step 3 - Generate response: call Gemini with retrieved context
  Step 4 - Structure output : wrap with citations, confidence, metadata
"""

import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from services.gemini import generate_text, generate_stream
from services.retrieval import retrieve_relevant_chunks, compute_confidence
from config import settings


_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "for", "with",
    "is", "are", "was", "were", "be", "been", "this", "that", "these", "those",
    "what", "which", "who", "whom", "how", "why", "when", "where", "does", "do",
    "did", "can", "could", "should", "would", "about", "from", "it", "its", "as",
    "me", "my", "you", "your", "i", "please", "tell", "give",
}

# Ordered: the more specific readings win over a bare question mark.
_INTENT_PATTERNS = [
    ("comparison", r"\b(compare|comparison|contrast|difference|differences|differ|versus|vs\.?)\b"),
    ("summary_request", r"\b(summar\w*|overview|tl;?dr|gist|recap|brief\w*|"
                        r"(key|main|major) (points|findings|takeaways|conclusions))\b"),
    # Deliberately narrow. "What is/are the ..." also opens plenty of
    # non-definition questions ("what are the key findings"), and reading
    # those as definitions is worse than reading them as plain questions.
    ("definition", r"(\bdefine\b|\bdefinition\b|\bmeaning of\b|\bwhat does .+ mean\b)"),
]


def analyze_query(query: str) -> dict:
    """Classify intent and pull keywords without calling the model.

    The result only ever selects one of four instruction sentences for the
    RAG prompt, which does not justify a whole generation call — especially
    on a free tier, where it doubled the per-question cost and added a round
    trip to every answer.
    """
    import re

    lowered = query.lower()

    intent = "other"
    for name, pattern in _INTENT_PATTERNS:
        if re.search(pattern, lowered):
            intent = name
            break
    else:
        if "?" in query or re.match(r"^\s*(what|which|who|how|why|when|where|is|are|does|do|did|can)\b", lowered):
            intent = "question"

    words = re.findall(r"[a-z0-9][a-z0-9'-]+", lowered)
    seen, keywords = set(), []
    for w in words:
        if w in _STOPWORDS or len(w) < 3 or w in seen:
            continue
        seen.add(w)
        keywords.append(w)
        if len(keywords) == 5:
            break

    return {"intent": intent, "keywords": keywords, "is_document_specific": False}


async def step_analyze_query(query: str) -> dict:
    if not settings.llm_query_analysis:
        return analyze_query(query)

    prompt = (
        "Analyze the following user query and return a JSON object with exactly these fields:\n"
        '  "intent": one of ["question", "summary_request", "comparison", "definition", "other"]\n'
        '  "keywords": list of 3-5 key terms from the query\n'
        '  "is_document_specific": true if the query refers to a specific document, else false\n\n'
        f"Query: {query}\n\n"
        "Return ONLY valid JSON, no markdown, no explanation."
    )
    raw = await generate_text(prompt)
    import json, re

    # Strip markdown code fences if present
    raw = re.sub(r"```json?\s*|\s*```", "", raw).strip()
    try:
        return json.loads(raw)
    except Exception:
        return analyze_query(query)


def build_rag_prompt(query: str, chunks: list[dict], intent: str) -> str:
    context_parts = []
    for i, c in enumerate(chunks, 1):
        context_parts.append(
            f"[Source {i}: {c['document_title']} (chunk {c['chunk_index']})]:\n{c['content']}"
        )
    context = "\n\n".join(context_parts)

    instruction = {
        "summary_request": "Provide a comprehensive summary based on the context.",
        "comparison": "Compare and contrast the relevant information from the context.",
        "definition": "Define the term clearly using the context provided.",
    }.get(intent, "Answer the question accurately and concisely based on the context.")

    return (
        f"You are a helpful document assistant. {instruction}\n\n"
        f"Context from documents:\n{context}\n\n"
        f"User query: {query}\n\n"
        "If the context doesn't contain enough information, say so clearly. "
        "Reference source numbers (e.g., [Source 1]) when citing specific information."
    )


async def run_workflow(
    query: str, db: AsyncSession, session_id: str, document_id: str | None = None
) -> dict:
    steps = []

    # Step 1: Analyze query
    steps.append({"step": 1, "name": "Analyze Query", "status": "running"})
    # Independent of each other, so overlap the two round trips.
    analysis, chunks = await asyncio.gather(
        step_analyze_query(query),
        retrieve_relevant_chunks(query, db, session_id, document_id=document_id),
    )
    steps[-1]["status"] = "done"
    steps[-1]["output"] = analysis

    # Step 2: Retrieve context
    steps.append({"step": 2, "name": "Retrieve Context", "status": "running"})
    confidence = compute_confidence(chunks)
    steps[-1]["status"] = "done"
    steps[-1]["output"] = {"chunks_retrieved": len(chunks), "confidence": confidence}

    # Step 3: Generate response
    steps.append({"step": 3, "name": "Generate Response", "status": "running"})
    prompt = build_rag_prompt(query, chunks, analysis.get("intent", "question"))
    response_text = await generate_text(prompt)
    steps[-1]["status"] = "done"

    # Step 4: Structure output
    steps.append({"step": 4, "name": "Structure Output", "status": "done"})

    sources = [
        {
            "document_id": c["document_id"],
            "document_title": c["document_title"],
            "chunk_index": c["chunk_index"],
            "relevance_score": c["score"],
            "excerpt": c["content"][:200] + ("..." if len(c["content"]) > 200 else ""),
        }
        for c in chunks
    ]

    return {
        "query": query,
        "intent": analysis.get("intent", "question"),
        "keywords": analysis.get("keywords", []),
        "response": response_text,
        "confidence": confidence,
        "sources": sources,
        "workflow_steps": steps,
    }


async def run_workflow_stream(
    query: str, db: AsyncSession, session_id: str, document_id: str | None = None
):
    """Yields SSE-compatible dicts for streaming."""
    import json

    # Intent analysis and retrieval are independent, and each costs a Gemini
    # round trip. Run them together rather than paying for them back to back.
    analysis, chunks = await asyncio.gather(
        step_analyze_query(query),
        retrieve_relevant_chunks(query, db, session_id, document_id=document_id),
    )
    yield {"event": "step", "data": json.dumps({"step": 1, "name": "Analyze Query", "output": analysis})}

    confidence = compute_confidence(chunks)
    yield {"event": "step", "data": json.dumps({"step": 2, "name": "Retrieve Context", "output": {"chunks_retrieved": len(chunks), "confidence": confidence}})}

    # Step 3: stream tokens
    prompt = build_rag_prompt(query, chunks, analysis.get("intent", "question"))
    yield {"event": "step", "data": json.dumps({"step": 3, "name": "Generate Response", "output": {}})}

    full_response = []
    async for token in generate_stream(prompt):
        full_response.append(token)
        yield {"event": "token", "data": token}

    response_text = "".join(full_response)

    # Step 4
    sources = [
        {
            "document_id": c["document_id"],
            "document_title": c["document_title"],
            "chunk_index": c["chunk_index"],
            "relevance_score": c["score"],
            "excerpt": c["content"][:200] + ("..." if len(c["content"]) > 200 else ""),
        }
        for c in chunks
    ]

    yield {
        "event": "done",
        "data": json.dumps({
            "step": 4,
            "name": "Structure Output",
            "query": query,
            "intent": analysis.get("intent", "question"),
            "keywords": analysis.get("keywords", []),
            "response": response_text,
            "confidence": confidence,
            "sources": sources,
        }),
    }
