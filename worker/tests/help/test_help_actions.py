import pytest

from help.help_actions import HelpActions
from tests.help.fake_document_files import FakeDocumentFiles
from tests.help.fake_embedding_client import FakeEmbeddingClient
from tests.help.fake_help_db import FakeHelpDB

DOCUMENTS = {"returns.md": "Returns within 30 days.", "shipping.md": "Ships in 2 days."}


async def test_sync_documents_when_run_twice_embeds_once():
    db, embedder = FakeHelpDB(), FakeEmbeddingClient()
    actions = HelpActions(db, embedder, FakeDocumentFiles(DOCUMENTS))
    assert await actions.sync_documents() == 2
    assert await actions.sync_documents() == 0
    assert len(embedder.calls) == 1


async def test_sync_documents_when_one_document_changed_or_was_removed():
    db, embedder = FakeHelpDB(), FakeEmbeddingClient()
    await HelpActions(db, embedder, FakeDocumentFiles(DOCUMENTS)).sync_documents()
    changed = FakeDocumentFiles({"returns.md": "Returns within 60 days."})
    assert await HelpActions(db, embedder, changed).sync_documents() == 1
    assert embedder.calls[-1] == ["Returns within 60 days."]
    assert [chunk.document_name for chunk in db.chunks] == ["returns.md"]


async def test_sync_documents_when_replacement_fails_keeps_previous_chunks():
    db, embedder = FakeHelpDB(), FakeEmbeddingClient()
    await HelpActions(db, embedder, FakeDocumentFiles(DOCUMENTS)).sync_documents()
    before = list(db.chunks)
    db.replace_error = RuntimeError("database went away")
    with pytest.raises(RuntimeError):
        await HelpActions(db, embedder, FakeDocumentFiles({"returns.md": "New"})).sync_documents()
    assert db.chunks == before


async def test_sync_documents_when_provider_returns_the_wrong_vector_size():
    actions = HelpActions(
        FakeHelpDB(), FakeEmbeddingClient(dimensions=3), FakeDocumentFiles(DOCUMENTS)
    )
    with pytest.raises(ValueError, match="1536-value vectors"):
        await actions.sync_documents()
