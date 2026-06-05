from app.services.ingest_service import IngestService


class DummyLLM:
    async def embeddings(self, texts: list[str]) -> list[list[float]]:
        return [[0.0, 0.0] for _ in texts]


def test_split_text_produces_chunks():
    service = IngestService(llm_client=DummyLLM())
    text = "\n".join([f"段落{i} " + ("x" * 120) for i in range(1, 8)])
    chunks = service._split_text(text, max_chars=200, overlap=40)
    assert len(chunks) >= 3
    assert all(len(chunk) <= 200 for chunk in chunks)
