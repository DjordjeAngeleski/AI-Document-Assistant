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
    BM25_FIELD = "embedding_text"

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

    @staticmethod
    def _require_completed(result: models.UpdateResult, operation: str) -> None:
        status = result.status
        if status != models.UpdateStatus.COMPLETED:
            raise RuntimeError(
                f"Qdrant {operation} completion unconfirmed: {status}"
            )

    def ensure_payload_indexes(self) -> None:
        collection_info = self.client.get_collection(
        collection_name=self.collection_name
    )
        payload_schema = collection_info.payload_schema

        if self.DOCUMENT_ID_FIELD not in payload_schema:
            result = self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name=self.DOCUMENT_ID_FIELD,
                field_schema=models.PayloadSchemaType.KEYWORD,
                wait=True,
            )
            self._require_completed(result, "document ID index creation")
        elif payload_schema[self.DOCUMENT_ID_FIELD].data_type != models.PayloadSchemaType.KEYWORD:
            raise RuntimeError(
                f"Expected KEYWORD index for '{self.DOCUMENT_ID_FIELD}', "
                f"got {payload_schema[self.DOCUMENT_ID_FIELD].data_type}"
            )
        
        bm25_params = models.TextIndexParams(
        type=models.TextIndexType.TEXT,
        tokenizer=models.TokenizerType.WORD,
        lowercase=True,
        min_token_len=1,
        max_token_len=256,
        scoring=models.TextScoringParams(
            type=models.TextScoringType.BM25,
            ),
        )

        bm25_index = payload_schema.get(self.BM25_FIELD)

        if bm25_index is None:
            result = self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name=self.BM25_FIELD,
                field_schema=bm25_params,
                wait=True,
            )
            self._require_completed(result, "BM25 index creation")
        else:
            if bm25_index.data_type != models.PayloadSchemaType.TEXT:
                raise RuntimeError(
                    f"Expected TEXT index for '{self.BM25_FIELD}', "
                    f"got {bm25_index.data_type}"
                )

            actual_params = bm25_index.params

            if not isinstance(actual_params, models.TextIndexParams):
                raise RuntimeError(
                    f"Missing or invalid text index parameters "
                    f"for '{self.BM25_FIELD}'"
                )

            expected_fields = (
                "tokenizer",
                "lowercase",
                "min_token_len",
                "max_token_len",
                "stemmer",
                "stopwords",
                "scoring",
            )

            for field in expected_fields:
                expected = getattr(bm25_params, field)
                actual = getattr(actual_params, field)

                if actual != expected:
                    raise RuntimeError(
                        f"Incompatible BM25 index parameter '{field}': "
                        f"expected {expected}, got {actual}"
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

            result = self.client.upsert(
                collection_name=self.collection_name,
                points=batch,
                wait=True,
            )
            self._require_completed(result, f"upsert at offset {start}")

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
        result = self.client.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(
                filter=self._document_filter(document_id)
            ),
            wait=True,
        )
        self._require_completed(result, "document deletion")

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

        if document_ids == []:
            return []

        query_filter = self._build_search_filter(document_ids)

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

        return self._parse_search_results(response.points)


    def search_bm25(
        self,
        query: str,
        top_k: int = 5,
        document_ids: list[str] | None = None,
    ) -> list[SearchResult]:

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must not be empty")

        if type(top_k) is not int or top_k < 1:
            raise ValueError("Top k must be positive integer")

        if document_ids == []:
            return []

        query_filter = self._build_search_filter(document_ids)

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=models.TextQuery(text=query),
            using=self.BM25_FIELD,
            query_filter=query_filter,
            limit=top_k,
            with_payload=True,
            with_vectors=False,
        )

        return self._parse_search_results(response.points)

    def scope_chunks(self, document_ids: list[str]) -> list[Chunk]:
        """Return a complete small scope or defer to ranked candidates."""
        if not document_ids:
            return []
        records, more = self.client.scroll(
            collection_name=self.collection_name,
            scroll_filter=self._build_search_filter(document_ids),
            limit=256, with_payload=True, with_vectors=False,
        )
        if more is not None:
            return []
        return [
            payload_to_chunk(str(point.id), point.payload)
            for point in records
            if point.payload and point.payload.get("document_id") in document_ids
        ]

    def search_hybrid(
        self,
        query: str,
        query_embedding: list[float],
        dense_top_k: int = 20,
        bm25_top_k: int = 20,
        top_k: int = 20,
        document_ids: list[str] | None = None,
    ) -> list[SearchResult]:

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must not be empty")

        if len(query_embedding) != self.DIMENSIONS:
            raise ValueError(
                f"Expected {self.DIMENSIONS} dimensions"
            )

        if not all(math.isfinite(v) for v in query_embedding):
            raise ValueError("Query embedding contains NaN or Inf")

        if not any(v != 0.0 for v in query_embedding):
            raise ValueError("Query embedding is a zero vector")

        for name, value in (
            ("dense_top_k", dense_top_k),
            ("bm25_top_k", bm25_top_k),
            ("top_k", top_k),
        ):
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")

        if document_ids == []:
            return []

        query_filter = self._build_search_filter(document_ids)

        response = self.client.query_points(
            collection_name=self.collection_name,
            prefetch=[
                models.Prefetch(
                    query=query_embedding,
                    using=self.VECTOR_NAME,
                    filter=query_filter,
                    limit=dense_top_k,
                ),
                models.Prefetch(
                    query=models.TextQuery(text=query),
                    using=self.BM25_FIELD,
                    filter=query_filter,
                    limit=bm25_top_k,
                ),
            ],
            query=models.RrfQuery(
                rrf=models.Rrf(k=2),
            ),
            limit=top_k,
            with_payload=True,
            with_vectors=False,
        )

        return self._parse_search_results(response.points)




    
    def _build_search_filter(
        self,
        document_ids: list[str] | None,
    ) -> models.Filter | None:
        if document_ids is None:
            return None

        return models.Filter(
            must=[
                models.FieldCondition(
                    key=self.DOCUMENT_ID_FIELD,
                    match=models.MatchAny(any=document_ids),
                )
            ]
        )


    @staticmethod
    def _parse_search_results(
        points: list[models.ScoredPoint],
    ) -> list[SearchResult]:

        results: list[SearchResult] = []

        for point in points:
            if point.payload is None:
                raise RuntimeError(
                    f"Missing payload for chunk {point.id}"
                )

            chunk = payload_to_chunk(
                str(point.id),
                point.payload,
            )

            results.append(
                SearchResult(
                    chunk=chunk,
                    score=point.score,
                )
            )

        return results