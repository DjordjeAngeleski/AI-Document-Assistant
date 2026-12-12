
import json

from backend.generation.generation_models import (
    CitedClaim,
    PreparedContext,
    RAGAnswer,
)


class ResponseValidationError(ValueError):
    pass


ANSWER_STATUSES = (
    "answered",
    "partially_answered",
    "insufficient_evidence",
    "conflicting_evidence",
)


RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "rag_response",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": list(ANSWER_STATUSES),
                },
                "claims": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "source_ids": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                        },
                        "required": ["text", "source_ids"],
                        "additionalProperties": False,
                    },
                },
                "unanswered_parts": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": [
                "status",
                "claims",
                "unanswered_parts",
            ],
            "additionalProperties": False,
        },
    },
}


def parse_response(
    content: str,
    context: PreparedContext,
) -> RAGAnswer:

    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        raise ResponseValidationError(
            "Invalid response JSON"
        ) from None

    if not isinstance(data, dict) or set(data) != {
        "status", "claims", "unanswered_parts"
    }:
        raise ResponseValidationError(
            "Invalid response structure"
        )

    status = data["status"]
    raw_claims = data["claims"]
    unanswered_parts = data["unanswered_parts"]

    if status not in ANSWER_STATUSES:
        raise ResponseValidationError("Invalid answer status")

    if not isinstance(raw_claims, list):
        raise ResponseValidationError("Invalid claims")

    if not isinstance(unanswered_parts, list) or any(
        not isinstance(part, str) or not part.strip()
        for part in unanswered_parts
    ):
        raise ResponseValidationError(
            "Invalid unanswered parts"
        )

    if status == "insufficient_evidence":
        if raw_claims:
            raise ResponseValidationError(
                "Insufficient evidence cannot contain claims"
            )
    elif not raw_claims:
        raise ResponseValidationError(
            "Answer must contain claims"
        )

    if status == "answered" and unanswered_parts:
        raise ResponseValidationError(
            "Fully answered response has unanswered parts"
        )

    if status == "partially_answered" and not unanswered_parts:
        raise ResponseValidationError(
            "Partial answer must specify unanswered parts"
        )

    source_map = context.source_map
    claims: list[CitedClaim] = []

    for claim in raw_claims:
        if not isinstance(claim, dict) or set(claim) != {
            "text", "source_ids"
        }:
            raise ResponseValidationError(
                "Invalid claim structure"
            )

        text = claim["text"]
        source_ids = claim["source_ids"]

        if not isinstance(text, str) or not text.strip():
            raise ResponseValidationError("Empty claim text")

        if (
            not isinstance(source_ids, list)
            or not source_ids
            or any(
                not isinstance(source_id, str)
                for source_id in source_ids
            )
        ):
            raise ResponseValidationError(
                "Every claim must have source IDs"
            )

        unique_ids = tuple(dict.fromkeys(source_ids))

        for source_id in unique_ids:
            if source_id not in source_map:
                raise ResponseValidationError(
                    f"Unknown source ID: {source_id}"
                )

        claims.append(
            CitedClaim(
                text=text.strip(),
                sources=tuple(
                    source_map[source_id]
                    for source_id in unique_ids
                ),
            )
        )

    if status == "conflicting_evidence":
        statements = {" ".join(claim.text.split()).casefold() for claim in claims}
        if len(statements) < 2:
            raise ResponseValidationError(
                "Conflicting evidence requires at least two distinct claims"
            )

    return RAGAnswer(
        status=status,
        claims=tuple(claims),
        unanswered_parts=tuple(
            part.strip() for part in unanswered_parts
        ),
    )
