import math
from qdrant_client import QdrantClient, models
from backend.embeddings.embedding_service import EmbeddingService
from backend.ingestion.chunk_models import Chunk
from dataclasses import dataclass
from backend.vector_store.payload_serializer import (
    chunk_to_payload,
    payload_to_chunk,
)


@dataclass(frozen=True, slots=True)
class SearchResult:
    chunk: Chunk
    score: float


class QdrantStore:

    VECTOR_NAME = "dense"
    DIMENSIONS = EmbeddingService.DIMENSIONS
    DISTANCE = models.Distance.COSINE
    DOCUMENT_ID_FIELD = "document_id"
    BATCH_SIZE=64

    def __init__(
        self,
        client: QdrantClient,
        collection_name: str = "document_chunks",
    ):
        if not collection_name.strip():
            raise ValueError("Collection name must not be empty")

        self.client = client
        self.collection_name = collection_name
    
    def ensure_collection(self) -> None:
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config={
                    self.VECTOR_NAME: models.VectorParams(
                        size=self.DIMENSIONS,
                        distance=self.DISTANCE,
                    )
                },
            )
        
        collection_info = self.client.get_collection(collection_name=self.collection_name)
        vectors = collection_info.config.params.vectors
        if not isinstance(vectors, dict):
            raise RuntimeError(f"Unexpected vectors config: {vectors}")
        
        vector_params = vectors.get(self.VECTOR_NAME)

        if vector_params is None:
            raise RuntimeError(
                f"Missing named vector '{self.VECTOR_NAME}'"
            )

        if vector_params.size != self.DIMENSIONS:
            raise RuntimeError(
                f"Expected {self.DIMENSIONS} dimensions, "
                f"got {vector_params.size}"
            )

        if vector_params.distance != self.DISTANCE:
            raise RuntimeError(
                f"Expected distance {self.DISTANCE}, "
                f"got {vector_params.distance}"
        )

        self.ensure_payload_indexes()

    def ensure_payload_indexes(self) -> None:
        collection_info = self.client.get_collection(
        collection_name=self.collection_name
    )
        payload_schema = collection_info.payload_schema

        if self.DOCUMENT_ID_FIELD not in payload_schema:
            self.client.create_payload_index(
            collection_name=self.collection_name,
            field_name=self.DOCUMENT_ID_FIELD,
            field_schema=models.PayloadSchemaType.KEYWORD,
            wait=True,
            )
        elif payload_schema[self.DOCUMENT_ID_FIELD].data_type != models.PayloadSchemaType.KEYWORD:
            raise RuntimeError(
                f"Expected KEYWORD index for '{self.DOCUMENT_ID_FIELD}', "
                f"got {payload_schema[self.DOCUMENT_ID_FIELD].data_type}"
            )
    
    def upsert_chunks(
        self,
        chunks: list[Chunk],
        embeddings: list[list[float]],
        batch_size: int = BATCH_SIZE,
    ) -> None:
        
        if type(batch_size) is not int or batch_size<1:
            raise ValueError("Batch size must be positive integer")
        
        if len(chunks) != len(embeddings):
            raise ValueError(
                "Number of chunks not equal to number of embeddings:"
                f"chunks {len(chunks)} embeddings {len(embeddings)}"
            )

        if not chunks:
            return



        seen_ids: set[str] = set()
        points: list[models.PointStruct] = []
        
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            if len(embedding) != self.DIMENSIONS:
                raise ValueError(
                    f"Expected {self.DIMENSIONS} dimensions, "
                    f"got {len(embedding)}"
                )
            if not all(math.isfinite(value) for value in embedding):
                raise ValueError("Embedding contains NaN or Inf values")
            if not any(value != 0.0 for value in embedding):
                raise ValueError("Embedding is a zero vector")

            if chunk.chunk_id in seen_ids:
                raise ValueError(
                    f"Duplicate chunk ID: {chunk.chunk_id}"
                )
            
            seen_ids.add(chunk.chunk_id)

            point = models.PointStruct(
            id=chunk.chunk_id,
            vector={
                self.VECTOR_NAME: embedding,
            },
            payload=chunk_to_payload(chunk),
            )
            points.append(point)

        for start in range(0, len(points), batch_size):
            batch = points[start:start + batch_size]

            self.client.upsert(
                collection_name=self.collection_name,
                points=batch,
                wait=True,
            )

    def get_chunk(self, chunk_id: str) -> Chunk | None:
        records = self.client.retrieve(
        collection_name=self.collection_name,
        ids=[chunk_id],
        with_payload=True,
        with_vectors=False,
        )

        if not records:
            return None

        record = records[0]

        if record.payload is None:
            raise RuntimeError(f"Missing payload for chunk {chunk_id}")

        return payload_to_chunk(str(record.id), record.payload)

    def _document_filter(self, document_id: str) -> models.Filter:
        if not document_id.strip():
            raise ValueError("Document ID must not be empty")

        return models.Filter(
            must=[
                models.FieldCondition(
                    key=self.DOCUMENT_ID_FIELD,
                    match=models.MatchValue(value=document_id),
                )
            ]
        )

    def count_chunks(self, document_id: str | None = None) -> int:
        count_filter = (
            self._document_filter(document_id)
            if document_id is not None
            else None
        )

        result = self.client.count(
            collection_name=self.collection_name,
            count_filter=count_filter,
            exact=True,
        )

        return result.count

    def delete_document(self, document_id: str) -> None:
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(
                filter=self._document_filter(document_id)
            ),
            wait=True,
        )

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        document_ids: list[str] | None = None,
        score_threshold: float | None = None,
    ) -> list[SearchResult]:
        if len(query_embedding) != self.DIMENSIONS:
            raise ValueError(f"Dimensions of query don't match dimensions of embeddings {len(query_embedding)}") 
        if not all(math.isfinite(value) for value in query_embedding):
            raise ValueError("Query embedding contains NaN or Inf values")
        if not any(value != 0.0 for value in query_embedding):
            raise ValueError("Query embedding is a zero vector")
        if type(top_k) is not int or top_k<1:
            raise ValueError("Top k must be positive integer")

        query_filter = None
        if document_ids is not None:
            if not document_ids:
                return []

            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key=self.DOCUMENT_ID_FIELD,
                        match=models.MatchAny(any=document_ids),
                    )
                ]
            )

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_embedding,
            using=self.VECTOR_NAME,
            query_filter=query_filter,
            limit=top_k,
            score_threshold=score_threshold,
            with_payload=True,
            with_vectors=False,
        )

        points=response.points
        results: list[SearchResult] = []
        for point in points:
            if point.payload is None:
                raise RuntimeError("Payload doesnt exist")
            chunk = payload_to_chunk(str(point.id), point.payload)
            score = point.score
            results.append(
                SearchResult (
                    chunk = chunk,
                    score = score
                )
            )
        return results