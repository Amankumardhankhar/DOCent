"""End-to-end check that one visitor's documents, chunks and history are
never reachable from another visitor's session.

Gemini is stubbed out, so this runs offline and costs nothing. Embeddings are
deterministic per text, which is enough to make nearest-neighbour search
behave sensibly for the assertions below.

Run:  .venv/bin/python test_session_isolation.py
"""

import hashlib
import os
import shutil
import sys
import tempfile

# Point config at throwaway storage before anything imports it.
WORK = tempfile.mkdtemp(prefix="docent-test-")
os.environ["GEMINI_API_KEY"] = "test-key-not-used"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{WORK}/test.db"
os.environ["CHROMA_PATH"] = f"{WORK}/chroma"

import services.gemini as gemini  # noqa: E402


def _fake_embedding(text: str) -> list[float]:
    """Deterministic pseudo-embedding derived from the text itself."""
    digest = hashlib.sha256(text.encode()).digest()
    vec = [(b - 128) / 128.0 for b in digest[:32]]
    norm = sum(v * v for v in vec) ** 0.5 or 1.0
    return [v / norm for v in vec]


async def fake_get_embedding(text: str):
    return _fake_embedding(text)


async def fake_get_embeddings(texts: list[str]):
    return [_fake_embedding(t) for t in texts]


async def fake_generate_text(prompt: str):
    return "stubbed answer"


async def fake_generate_stream(prompt: str):
    yield "stubbed "
    yield "answer"


gemini.get_embedding = fake_get_embedding
gemini.get_embeddings = fake_get_embeddings
gemini.get_query_embedding = fake_get_embedding
gemini.generate_text = fake_generate_text
gemini.generate_stream = fake_generate_stream

# Modules that imported the names directly need patching too.
import services.processing as processing  # noqa: E402
import services.retrieval as retrieval  # noqa: E402
import services.workflow as workflow_svc  # noqa: E402

processing.get_embeddings = fake_get_embeddings
processing.generate_text = fake_generate_text
retrieval.get_query_embedding = fake_get_embedding
workflow_svc.generate_text = fake_generate_text
workflow_svc.generate_stream = fake_generate_stream

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402

FAILURES = []


def check(label, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {label}" + (f" — {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(label)


def upload(client, title, body):
    return client.post(
        "/api/documents",
        data={"title": title},
        files={"file": (f"{title}.txt", body.encode(), "text/plain")},
    )


def main():
    # TestClient only runs the app's lifespan when used as a context manager,
    # so create the schema explicitly instead.
    import asyncio
    from database import init_db
    asyncio.run(init_db())

    # Separate TestClient instances keep separate cookie jars = separate browsers.
    alice = TestClient(app)
    bob = TestClient(app)

    print("\nUploading one document per session")
    ra = upload(alice, "Alice Secret", "Alice's confidential salary review and bonus figures.")
    rb = upload(bob, "Bob Notes", "Bob's grocery list: milk, eggs, bread and coffee beans.")
    check("alice upload succeeded", ra.status_code == 201, f"{ra.status_code} {ra.text[:200]}")
    check("bob upload succeeded", rb.status_code == 201, f"{rb.status_code} {rb.text[:200]}")
    alice_doc = ra.json()["id"]
    bob_doc = rb.json()["id"]

    print("\nSession cookie")
    check("cookie was issued", "docent_session" in alice.cookies, str(dict(alice.cookies)))
    check(
        "sessions got different ids",
        alice.cookies.get("docent_session") != bob.cookies.get("docent_session"),
    )

    print("\nDocument listing is scoped")
    a_list = alice.get("/api/documents").json()
    b_list = bob.get("/api/documents").json()
    check("alice sees exactly her own doc", [d["title"] for d in a_list] == ["Alice Secret"], str(a_list))
    check("bob sees exactly his own doc", [d["title"] for d in b_list] == ["Bob Notes"], str(b_list))

    print("\nCross-session direct access is refused")
    check("bob cannot read alice's doc", bob.get(f"/api/documents/{alice_doc}").status_code == 404)
    check("bob cannot summarise alice's doc", bob.post(f"/api/documents/{alice_doc}/summary").status_code == 404)
    check("bob cannot delete alice's doc", bob.delete(f"/api/documents/{alice_doc}").status_code == 404)
    check("alice's doc survived bob's delete attempt", alice.get(f"/api/documents/{alice_doc}").status_code == 200)

    print("\nRetrieval is scoped (the part that would leak content into answers)")
    # Bob asks about Alice's subject matter. Retrieval must find nothing of hers.
    rq = bob.post("/api/documents/query", json={"query": "confidential salary review and bonus figures"})
    check("bob's query returned 200", rq.status_code == 200, f"{rq.status_code} {rq.text[:200]}")
    sources = rq.json().get("sources", [])
    titles = {s["document_title"] for s in sources}
    check("no alice content in bob's sources", "Alice Secret" not in titles, str(titles))
    check("bob only ever sees his own titles", titles <= {"Bob Notes"}, str(titles))

    ra_q = alice.post("/api/documents/query", json={"query": "confidential salary review and bonus figures"})
    a_titles = {s["document_title"] for s in ra_q.json().get("sources", [])}
    check("alice still retrieves her own document", a_titles == {"Alice Secret"}, str(a_titles))

    print("\nWorkflow endpoint (the one the UI uses) is scoped too")
    wb = bob.post("/api/workflow/query", json={"query": "confidential salary review and bonus figures"})
    check("bob's workflow query returned 200", wb.status_code == 200, f"{wb.status_code} {wb.text[:200]}")
    w_titles = {s["document_title"] for s in wb.json().get("sources", [])}
    check("no alice content in bob's workflow sources", "Alice Secret" not in w_titles, str(w_titles))
    wa = alice.post("/api/workflow/query", json={"query": "salary review"})
    check("alice's workflow query returned 200", wa.status_code == 200, f"{wa.status_code} {wa.text[:200]}")

    print("\nHistory is scoped")
    # Only the workflow endpoint persists history, so counts reflect the calls above.
    a_hist = alice.get("/api/history").json()
    b_hist = bob.get("/api/history").json()
    check("alice's history holds only her query", len(a_hist) == 1, str(len(a_hist)))
    check("bob's history holds only his query", len(b_hist) == 1, str(len(b_hist)))
    if a_hist and b_hist:
        check("histories are distinct", a_hist[0]["id"] != b_hist[0]["id"])
        check("bob cannot delete alice's history", bob.delete(f"/api/history/{a_hist[0]['id']}").status_code == 404)

    print("\nA brand-new visitor starts empty")
    carol = TestClient(app)
    check("carol sees no documents", carol.get("/api/documents").json() == [])
    check("carol sees no history", carol.get("/api/history").json() == [])

    print("\nSession survives across requests")
    check("alice's doc still listed later", len(alice.get("/api/documents").json()) == 1)

    print()
    if FAILURES:
        print(f"{len(FAILURES)} CHECK(S) FAILED: {FAILURES}")
        return 1
    print("All session-isolation checks passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
