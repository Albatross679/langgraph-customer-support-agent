class FakeEmbeddingClient:
    """The same methods as EmbeddingClient. Every text gets the same 1536-value vector."""

    model = "openai/text-embedding-3-small"

    def __init__(self, dimensions: int = 1536):
        self.dimensions = dimensions
        self.calls: list[list[str]] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        return [[0.1] * self.dimensions for _ in texts]
