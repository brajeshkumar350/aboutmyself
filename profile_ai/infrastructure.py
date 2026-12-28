from __future__ import annotations

import uuid

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.http import models

from profile_ai.config import Settings


class VectorStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
            timeout=30,
            check_compatibility=False,
        )
        self.embedder = TextEmbedding(model_name=settings.embed_model)
        self.dimension = len(next(self.embedder.embed(["dimension probe"])))
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        if not self.client.collection_exists(self.settings.qdrant_collection):
            self.client.create_collection(
                collection_name=self.settings.qdrant_collection,
                vectors_config=models.VectorParams(
                    size=self.dimension,
                    distance=models.Distance.COSINE,
                ),
            )
        self._ensure_profile_id_index()

    def _ensure_profile_id_index(self) -> None:
        collection = self.client.get_collection(self.settings.qdrant_collection)
        payload_schema = getattr(collection, "payload_schema", {}) or {}
        if "profile_id" in payload_schema:
            return

        try:
            self.client.create_payload_index(
                collection_name=self.settings.qdrant_collection,
                field_name="profile_id",
                field_schema=models.PayloadSchemaType.KEYWORD,
                wait=True,
            )
        except Exception as exc:
            message = str(exc).lower()
            if "already exists" not in message and "exists" not in message:
                raise

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.embedder.embed(texts)]

    def replace_profile(
        self,
        profile_id: str,
        name: str,
        email: str,
        chunks: list[str],
    ) -> int:
        self.client.delete(
            collection_name=self.settings.qdrant_collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="profile_id",
                            match=models.MatchValue(value=profile_id),
                        )
                    ]
                )
            ),
        )
        vectors = self.embed(chunks)
        points = [
            models.PointStruct(
                id=str(uuid.uuid4()),
                vector=vector,
                payload={
                    "profile_id": profile_id,
                    "name": name,
                    "email": email,
                    "text": chunk,
                },
            )
            for chunk, vector in zip(chunks, vectors)
        ]
        if points:
            self.client.upsert(
                collection_name=self.settings.qdrant_collection,
                points=points,
                wait=True,
            )
        return len(points)

    def retrieve(self, profile_id: str, question: str, limit: int = 6) -> list[str]:
        vector = self.embed([question])[0]
        hits = self.client.query_points(
            collection_name=self.settings.qdrant_collection,
            query=vector,
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="profile_id",
                        match=models.MatchValue(value=profile_id),
                    )
                ]
            ),
            limit=limit,
            with_payload=True,
        ).points
        return [hit.payload["text"] for hit in hits if hit.payload and hit.payload.get("text")]

    def get_profile_metadata(self, profile_id: str) -> dict:
        records, _ = self.client.scroll(
            collection_name=self.settings.qdrant_collection,
            scroll_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="profile_id",
                        match=models.MatchValue(value=profile_id),
                    )
                ]
            ),
            limit=100,
            with_payload=True,
        )
        if not records:
            return {}
        payloads = [record.payload or {} for record in records]
        payload = payloads[0]
        chunks = [
            str(item.get("text", ""))
            for item in payloads
            if item.get("text")
        ]
        return {
            "name": payload.get("name", ""),
            "email": payload.get("email", ""),
            "resume_text": "\n\n".join(chunks),
        }
