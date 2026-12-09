import os
import math

import requests
from dotenv import load_dotenv

from backend.config import PROJECT_ROOT


class EmbeddingServiceError(RuntimeError):
    pass


class EmbeddingService:

    MODEL = "@cf/baai/bge-m3"
    DIMENSIONS = 1024
    BATCH_SIZE = 64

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

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    def embed_texts(
        self,
        texts: list[str],
    ) -> list[list[float]]:

        if not texts:
            return []

        for index, text in enumerate(texts):
            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"Invalid text at index {index}"
                )

        embeddings: list[list[float]] = []
        for start in range(0, len(texts), self.BATCH_SIZE):
            batch = texts[start:start + self.BATCH_SIZE]

            result = self._request_embeddings(batch)

            batch_embeddings = self._validate_embeddings(
                result=result,
                expected_count=len(batch),
            )

            embeddings.extend(batch_embeddings)

        return embeddings

    def _request_embeddings(
        self,
        texts: list[str],
    ) -> dict:

        try:
            response = requests.post(
                self.url,
                headers=self._headers,
                json={"text": texts},
                timeout=self.timeout,
            )

            response.raise_for_status()

        except requests.HTTPError as exc:
            raise EmbeddingServiceError(
                f"Cloudflare HTTP error: {response.status_code}"
            ) from exc

        except requests.RequestException as exc:
            raise EmbeddingServiceError(
                "Embedding API request failed"
            ) from exc

        try:
            payload = response.json()

        except ValueError as exc:
            raise EmbeddingServiceError(
                "Invalid JSON response from Cloudflare"
            ) from exc

        if not isinstance(payload, dict):
            raise EmbeddingServiceError(
                "Invalid Cloudflare response"
            )

        if payload.get("success") is not True:
            raise EmbeddingServiceError(
                "Cloudflare embedding request was unsuccessful"
            )

        result = payload.get("result")

        if not isinstance(result, dict):
            raise EmbeddingServiceError(
                "Missing or invalid embedding result"
            )
        
        print(f"API metadata: {result.get('meta')}")
        return result

    @classmethod
    def _validate_embeddings(
        cls,
        result: dict,
        expected_count: int,
    ) -> list[list[float]]:

        embeddings = result.get("data")

        if not isinstance(embeddings, list):
            raise EmbeddingServiceError(
                "Invalid embedding data"
            )

        if len(embeddings) != expected_count:
            raise EmbeddingServiceError(
                f"Expected {expected_count} embeddings, "
                f"received {len(embeddings)}"
            )

        for index, vector in enumerate(embeddings):

            if not isinstance(vector, list):
                raise EmbeddingServiceError(
                    f"Invalid vector at index {index}"
                )

            if len(vector) != cls.DIMENSIONS:
                raise EmbeddingServiceError(
                    f"Invalid dimensions at index {index}: "
                    f"{len(vector)}"
                )

            if not all(
                type(value) in (int, float)
                and math.isfinite(value)
                for value in vector
            ):
                raise EmbeddingServiceError(
                    f"Invalid vector values at index {index}"
                )

            if not any(value != 0 for value in vector):
                raise EmbeddingServiceError(
                    f"Zero vector at index {index}"
                )

        return [
            [float(value) for value in vector]
            for vector in embeddings
        ]