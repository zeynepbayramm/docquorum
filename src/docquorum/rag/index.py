"""The vector index, stored on disk with Chroma."""

import hashlib
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from docquorum.ingestion import Document
from docquorum.rag.chunking import Chunk, split
from docquorum.rag.embedding import Embedder


class DocumentIndex:
    def __init__(self, path: Path, embedder: Embedder) -> None:
        path.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )
        # Vectors of different models cannot be compared, so each model gets a collection.
        suffix = hashlib.sha256(embedder.name.encode()).hexdigest()[:12]
        self._collection = client.get_or_create_collection(
            f"documents-{suffix}", metadata={"hnsw:space": "cosine"}, embedding_function=None
        )
        self._embedder = embedder

    def add(self, document: Document) -> int:
        """Index a document once and return its number of passages."""
        chunks = split(document)
        ids = [f"{document.id}-{chunk.position}" for chunk in chunks]
        if len(self._collection.get(ids=ids, include=[])["ids"]) == len(ids):
            return len(ids)
        self._collection.upsert(
            ids=ids,
            embeddings=self._embedder.embed([chunk.text for chunk in chunks]),
            documents=[chunk.text for chunk in chunks],
            metadatas=[chunk.model_dump(exclude={"text"}) for chunk in chunks],
        )
        return len(ids)

    def documents(self) -> dict[str, str]:
        """Indexed documents as {id: name}."""
        metadatas = self._collection.get(include=["metadatas"])["metadatas"] or []
        return {str(item["document_id"]): str(item["document_name"]) for item in metadatas}

    def remove(self, document_id: str) -> None:
        self._collection.delete(where={"document_id": document_id})

    def search(self, query: str, count: int = 5, document_id: str | None = None) -> list[Chunk]:
        if self._collection.count() == 0:
            return []
        found = self._collection.query(
            query_embeddings=self._embedder.embed([query]),
            n_results=count,
            where={"document_id": document_id} if document_id else None,
            include=["documents", "metadatas"],
        )
        return [
            Chunk(text=text, **metadata)
            for text, metadata in zip(found["documents"][0], found["metadatas"][0], strict=True)
        ]
