from help.help_db import HelpDB
from help.models import StoredHelpChunk


def chunk(name: str, index: int, hot: int) -> StoredHelpChunk:
    vector = [0.0] * 1536
    vector[hot] = 1.0
    return StoredHelpChunk(
        document_name=name,
        chunk_index=index,
        content=f"{name} {index}",
        embedding=vector,
        document_fingerprint=f"{name}-print",
    )


async def test_replace_documents_then_search_nearest_first(test_pool):
    db = HelpDB(test_pool)
    await db.replace_documents(
        ["a.md", "b.md"], ["a.md", "b.md"], [chunk("a.md", 0, 0), chunk("b.md", 0, 1)]
    )
    question = [0.0] * 1536
    question[1] = 1.0
    found = await db.search(question, 2)
    assert [(item.document_name, round(item.similarity)) for item in found] == [
        ("b.md", 1),
        ("a.md", 0),
    ]
    assert await db.stored_fingerprints() == {"a.md": {"a.md-print"}, "b.md": {"b.md-print"}}


async def test_replace_documents_drops_documents_no_longer_shipped(test_pool):
    db = HelpDB(test_pool)
    await db.replace_documents(
        ["a.md", "b.md"], ["a.md", "b.md"], [chunk("a.md", 0, 0), chunk("b.md", 0, 1)]
    )
    await db.replace_documents(["a.md"], [], [])
    assert set(await db.stored_fingerprints()) == {"a.md"}


async def test_ingest_lock_can_be_taken_again_after_release(test_pool):
    db = HelpDB(test_pool)
    async with db.ingest_lock():
        pass
    async with db.ingest_lock():
        pass
