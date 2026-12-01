from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from help.models import RetrievedHelpChunk, StoredHelpChunk

# Matches vector(1536) in db/migrations. A different size needs a new migration.
EMBEDDING_DIMENSIONS = 1536
# One lock id for every worker, so only one replaces help documents at a time.
INGEST_LOCK_ID = 7_310_250_401


# infrastructure: the help_document_embeddings table
class HelpDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def search(self, embedding: list[float], limit: int) -> list[RetrievedHelpChunk]:
        vector = vector_literal(embedding)
        async with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(
                """
                SELECT document_name, chunk_index, content,
                       1 - (embedding <=> %(vector)s::vector) AS similarity
                FROM help_document_embeddings
                ORDER BY embedding <=> %(vector)s::vector
                LIMIT %(limit)s
                """,
                {"vector": vector, "limit": limit},
            )
            rows = await cur.fetchall()
        return [RetrievedHelpChunk.model_validate(row) for row in rows]

    async def stored_fingerprints(self) -> dict[str, set[str]]:
        async with self.pool.connection() as conn:
            result = await conn.execute(
                "SELECT document_name, array_agg(DISTINCT document_fingerprint) "
                "FROM help_document_embeddings GROUP BY document_name"
            )
            rows = await result.fetchall()
        return {name: set(values) for name, values in rows}

    async def replace_documents(
        self, keep_names: list[str], replaced_names: list[str], chunks: list[StoredHelpChunk]
    ) -> None:
        """Delete documents not in keep_names, swap in new chunks, all in one transaction."""
        async with self.pool.connection() as conn, conn.transaction():
            await conn.execute(
                "DELETE FROM help_document_embeddings WHERE NOT (document_name = ANY(%s))",
                (keep_names,),
            )
            await conn.execute(
                "DELETE FROM help_document_embeddings WHERE document_name = ANY(%s)",
                (replaced_names,),
            )
            async with conn.cursor() as cur:
                await cur.executemany(
                    """
                    INSERT INTO help_document_embeddings
                        (document_name, chunk_index, content, metadata, embedding,
                         document_fingerprint)
                    VALUES (%s, %s, %s, %s, %s::vector, %s)
                    """,
                    [
                        (
                            chunk.document_name,
                            chunk.chunk_index,
                            chunk.content,
                            Jsonb({"source": chunk.document_name}),
                            vector_literal(chunk.embedding),
                            chunk.document_fingerprint,
                        )
                        for chunk in chunks
                    ],
                )

    @asynccontextmanager
    async def ingest_lock(self) -> AsyncIterator[None]:
        """Hold a session lock so only one worker embeds and replaces documents at a time."""
        async with self.pool.connection() as conn:
            await conn.execute("SELECT pg_advisory_lock(%s)", (INGEST_LOCK_ID,))
            try:
                yield
            finally:
                await conn.execute("SELECT pg_advisory_unlock(%s)", (INGEST_LOCK_ID,))


def vector_literal(values: Sequence[float]) -> str:
    return "[" + ",".join(str(value) for value in values) + "]"
