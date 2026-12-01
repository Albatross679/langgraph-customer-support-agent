import httpx


# infrastructure: OpenRouter's embeddings endpoint. langchain_openrouter has no embeddings class.
class EmbeddingClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str, api_key: str, model: str):
        self.http = http
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not self.api_key:
            raise RuntimeError("OPENROUTER_API_KEY is required for embeddings")
        response = await self.http.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": texts},
        )
        response.raise_for_status()
        return [item["embedding"] for item in response.json()["data"]]
