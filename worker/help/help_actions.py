import logging

from help.help_db import EMBEDDING_DIMENSIONS
from help.logic import changed_documents, document_chunks, document_fingerprint
from help.models import RetrievedHelpChunk, StoredHelpChunk

logger = logging.getLogger(__name__)


# application: keeping help-document embeddings current, and searching them
class HelpActions:
    def __init__(self, db, embedder, files):
        self.db = db
        self.embedder = embedder
        self.files = files

    async def search(self, question: str, limit: int = 4) -> list[RetrievedHelpChunk]:
        vector = (await self.embedder.embed([question]))[0]
        return await self.db.search(vector, limit)

    async def sync_documents(self) -> int:
        """Embed added or changed documents, drop removed ones, and return the chunks written."""
        documents = self.files.read_all()
        fingerprints = {
            document.name: document_fingerprint(
                document.text, self.embedder.model, EMBEDDING_DIMENSIONS
            )
            for document in documents
        }
        async with self.db.ingest_lock():
            changed = changed_documents(
                documents, fingerprints, await self.db.stored_fingerprints()
            )
            chunks = [chunk for document in changed for chunk in document_chunks(document)]
            vectors = (
                await self.embedder.embed([chunk.content for chunk in chunks]) if chunks else []
            )
            if len(vectors) != len(chunks):
                raise ValueError("Embedding provider returned an unexpected number of vectors")
            if any(len(vector) != EMBEDDING_DIMENSIONS for vector in vectors):
                raise ValueError(
                    f"Embedding provider did not return {EMBEDDING_DIMENSIONS}-value vectors"
                )
            await self.db.replace_documents(
                keep_names=list(fingerprints),
                replaced_names=[document.name for document in changed],
                chunks=[
                    StoredHelpChunk(
                        **chunk.model_dump(),
                        embedding=vector,
                        document_fingerprint=fingerprints[chunk.document_name],
                    )
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ],
            )
        logger.info("Help documents synced: %d chunks embedded", len(chunks))
        return len(chunks)
