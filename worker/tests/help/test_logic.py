import pytest

from help.logic import changed_documents, chunk_text, document_fingerprint
from help.models import HelpDocument


def test_chunk_text_when_short_collapses_whitespace():
    assert chunk_text("  Returns\n\n  are free. ") == ["Returns are free."]


def test_chunk_text_ends_chunks_on_spaces_with_overlap():
    words = " ".join(f"word{index}" for index in range(300))
    chunks = chunk_text(words, chunk_size=100, overlap=20)
    assert all(len(chunk) <= 100 for chunk in chunks)
    assert all(not chunk.startswith(" ") and not chunk.endswith(" ") for chunk in chunks[:-1])
    assert chunks[0].split()[-1] in chunks[1]
    assert chunks[-1].endswith("word299")


def test_chunk_text_when_a_run_has_no_spaces():
    chunks = chunk_text("x" * 250, chunk_size=100, overlap=20)
    assert [len(chunk) for chunk in chunks] == [100, 100, 90]


@pytest.mark.parametrize(
    "stored, expected",
    [
        ({}, ["a.md"]),
        ({"a.md": {"same"}}, []),
        ({"a.md": {"old"}}, ["a.md"]),
        ({"a.md": {"same", "old"}}, ["a.md"]),
    ],
    ids=["new document", "unchanged", "changed", "half replaced"],
)
def test_changed_documents(stored, expected):
    documents = [HelpDocument(name="a.md", text="text")]
    assert [d.name for d in changed_documents(documents, {"a.md": "same"}, stored)] == expected


def test_document_fingerprint_changes_with_the_embedding_model():
    assert document_fingerprint("t", "model-a", 1536) != document_fingerprint("t", "model-b", 1536)
