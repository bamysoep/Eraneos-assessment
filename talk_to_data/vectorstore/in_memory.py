from talk_to_data.models import Hit
from talk_to_data.vectorstore.base import VectorStore


class InMemoryVectorStore(VectorStore):
    """Numpy cosine-similarity store; fine for a prototype (D21)."""

    def add(self, ids: list[str], vectors: list[list[float]]) -> None:
        raise NotImplementedError

    def search(self, vector: list[float], k: int) -> list[Hit]:
        raise NotImplementedError
