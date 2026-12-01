import hashlib

from help.models import HelpChunk, HelpDocument

CHUNK_SIZE = 700
CHUNK_OVERLAP = 100


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into chunks of at most chunk_size characters that overlap by about overlap.

    Chunks end before a space and start at a word when the text allows it.
    """
    normalized = " ".join(text.split())
    if len(normalized) <= chunk_size:
        return [normalized]
    chunks: list[str] = []
    start = 0
    while True:
        end = min(len(normalized), start + chunk_size)
        if end < len(normalized):
            space = normalized.rfind(" ", start + 1, end + 1)
            if space > start:
                end = space
        chunks.append(normalized[start:end])
        if end >= len(normalized):
            return chunks
        next_start = max(end - overlap, start + 1)
        if normalized[next_start - 1] != " ":
            space = normalized.find(" ", next_start, end)
            if space != -1:
                next_start = space + 1
        start = next_start


def document_chunks(document: HelpDocument) -> list[HelpChunk]:
    return [
        HelpChunk(document_name=document.name, chunk_index=index, content=content)
        for index, content in enumerate(chunk_text(document.text))
    ]


def document_fingerprint(text: str, embedding_model: str, dimensions: int) -> str:
    value = f"{text}\0{embedding_model}\0{dimensions}".encode()
    return hashlib.sha256(value).hexdigest()


def changed_documents(
    documents: list[HelpDocument],
    fingerprints: dict[str, str],
    stored_fingerprints: dict[str, set[str]],
) -> list[HelpDocument]:
    """Documents whose stored chunks were made from other text or another embedding model."""
    return [
        document
        for document in documents
        if stored_fingerprints.get(document.name) != {fingerprints[document.name]}
    ]


def context_text(chunks: list[HelpChunk]) -> str:
    return "\n\n".join(f"[{chunk.document_name}] {chunk.content}" for chunk in chunks)
