"""Optional extra: semantic search over review text (D21)."""

from abc import ABC, abstractmethod

from talk_to_data.models import Hit


class Embedder(ABC):
    """Embedding models differ in language support, size and hosting. This interface
    keeps the choice (e.g. local multilingual vs hosted) out of the search code.
    Implementations must return one vector per input text, in order, all of the
    same dimension."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class VectorStore(ABC):
    """Vector stores (in-memory numpy, Pinecone, Qdrant) differ in APIs and scale.
    This interface lets review search start in memory and move to a hosted store
    through config. Implementations must return hits ordered by descending
    similarity and at most k of them."""

    @abstractmethod
    def add(self, ids: list[str], vectors: list[list[float]]) -> None: ...

    @abstractmethod
    def search(self, vector: list[float], k: int) -> list[Hit]: ...
