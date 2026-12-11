import os
import math

import requests
from dotenv import load_dotenv

from backend.config import PROJECT_ROOT
from backend.vector_store.qdrant_store import SearchResult
from backend.reranking.reranking_models import RerankedResult


class RerankerServiceError(RuntimeError):
    pass


class RerankerService:

    MODEL = "@cf/baai/bge-reranker-base"

    def __init__(
        self,
        timeout: float = 30.0,
    ):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be positive and finite")

        load_dotenv(PROJECT_ROOT / ".env")

        account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
        api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()

        if not account_id or not api_token:
            raise RuntimeError("Missing Cloudflare credentials")

        self.timeout = timeout

        self.url = (
            f"https://api.cloudflare.com/client/v4/"
            f"accounts/{account_id}/ai/run/{self.MODEL}"
        )

        self._headers = {
            "Authorization": f"Bearer {api_token}",
        }

    def rerank(
        self,
        query: str,
        candidates: list[SearchResult],
        top_k: int = 5,
    ) -> list[RerankedResult]:

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must not be empty")

        if type(top_k) is not int or top_k < 1:
            raise ValueError("Top k must be a positive integer")

        if not candidates:
            return []

        effective_top_k = min(top_k, len(candidates))

        result = self._request_reranking(
            query=query,
            contexts=[
                {"text": candidate.chunk.embedding_text}
                for candidate in candidates
            ],
            top_k=effective_top_k,
        )

        return self._parse_results(
            result=result,
            candidates=candidates,
            expected_count=effective_top_k,
        )

    def _request_reranking(
        self,
        query: str,
        contexts: list[dict[str, str]],
        top_k: int,
    ) -> dict:

        try:
            response = requests.post(
                self.url,
                headers=self._headers,
                json={
                    "query": query,
                    "contexts": contexts,
                    "top_k": top_k,
                },
                timeout=self.timeout,
            )

            response.raise_for_status()

        except requests.HTTPError as exc:
            raise RerankerServiceError(
                f"Cloudflare HTTP error: {exc.response.status_code}"
            ) from exc

        except requests.RequestException as exc:
            raise RerankerServiceError(
                "Reranking API request failed"
            ) from exc

        try:
            payload = response.json()

        except ValueError as exc:
            raise RerankerServiceError(
                "Invalid JSON response from Cloudflare"
            ) from exc

        if not isinstance(payload, dict):
            raise RerankerServiceError(
                "Invalid Cloudflare response"
            )

        if payload.get("success") is not True:
            raise RerankerServiceError(
                "Cloudflare reranking request was unsuccessful"
            )

        result = payload.get("result")

        if not isinstance(result, dict):
            raise RerankerServiceError(
                "Missing or invalid reranking result"
            )

        return result

    @staticmethod
    def _parse_results(
        result: dict,
        candidates: list[SearchResult],
        expected_count: int,
    ) -> list[RerankedResult]:

        ranked_items = result.get("response")

        if not isinstance(ranked_items, list):
            raise RerankerServiceError(
                "Invalid reranking response"
            )

        if len(ranked_items) != expected_count:
            raise RerankerServiceError(
                f"Expected {expected_count} results, "
                f"received {len(ranked_items)}"
            )

        seen_ids: set[int] = set()
        reranked_results: list[RerankedResult] = []

        for item in ranked_items:

            if not isinstance(item, dict):
                raise RerankerServiceError(
                    "Invalid reranking item"
                )

            index = item.get("id")
            score = item.get("score")

            if (
                type(index) is not int
                or not 0 <= index < len(candidates)
            ):
                raise RerankerServiceError(
                    f"Invalid candidate index: {index}"
                )

            if index in seen_ids:
                raise RerankerServiceError(
                    f"Duplicate candidate index: {index}"
                )

            if (
                type(score) not in (int, float)
                or not math.isfinite(score)
            ):
                raise RerankerServiceError(
                    f"Invalid reranker score at index {index}"
                )

            seen_ids.add(index)

            candidate = candidates[index]

            reranked_results.append(
                RerankedResult(
                    chunk=candidate.chunk,
                    retrieval_score=candidate.score,
                    reranker_score=float(score),
                )
            )

        return sorted(
            reranked_results,
            key=lambda result: result.reranker_score,
            reverse=True,
        )