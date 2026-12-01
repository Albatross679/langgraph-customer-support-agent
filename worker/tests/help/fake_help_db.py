from contextlib import asynccontextmanager

from help.models import RetrievedHelpChunk, StoredHelpChunk


class FakeHelpDB:
    """The same methods as HelpDB, on a list of stored chunks."""

    def __init__(self, chunks: list[StoredHelpChunk] | None = None):
        self.chunks = chunks or []
        self.replace_error: Exception | None = None
        self.searches: list[list[float]] = []

    async def search(self, embedding: list[float], limit: int) -> list[RetrievedHelpChunk]:
        self.searches.append(embedding)
        return [
            RetrievedHelpChunk(
                **chunk.model_dump(exclude={"embedding", "document_fingerprint"}), similarity=1.0
            )
            for chunk in self.chunks[:limit]
        ]

    async def stored_fingerprints(self) -> dict[str, set[str]]:
        stored: dict[str, set[str]] = {}
        for chunk in self.chunks:
            stored.setdefault(chunk.document_name, set()).add(chunk.document_fingerprint)
        return stored

    async def replace_documents(self, keep_names, replaced_names, chunks) -> None:
        if self.replace_error:
            raise self.replace_error
        self.chunks = [
            chunk
            for chunk in self.chunks
            if chunk.document_name in keep_names and chunk.document_name not in replaced_names
        ] + list(chunks)

    @asynccontextmanager
    async def ingest_lock(self):
        yield
