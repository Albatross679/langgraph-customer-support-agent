from pydantic import BaseModel, Field


class HelpDocument(BaseModel):
    name: str = Field(description="File name, such as returns.md")
    text: str = Field(description="Full Markdown text")


class HelpChunk(BaseModel):
    document_name: str = Field(description="File the chunk came from")
    chunk_index: int = Field(description="Position of the chunk in its document, from 0")
    content: str = Field(description="Chunk text, whitespace collapsed")


class StoredHelpChunk(HelpChunk):
    embedding: list[float] = Field(description="Embedding vector of the content")
    document_fingerprint: str = Field(
        description="Hash of the document text and embedding model the vector was made with"
    )


class RetrievedHelpChunk(HelpChunk):
    similarity: float = Field(description="Cosine similarity to the question, 1 is identical")
