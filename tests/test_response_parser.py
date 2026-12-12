
import json
from unittest.mock import Mock

import pytest

from backend.generation.generation_models import PreparedContext
from backend.generation.response_parser import (
    parse_response,
    ResponseValidationError,
)


@pytest.fixture
def context():
    source = Mock()
    source.source_id = "S1"

    return PreparedContext(
        text="[S1]\nHotel reimbursement is EUR 85.",
        sources=(source,),
        token_count=10,
    )


def test_valid_response(context):
    content = json.dumps({
        "status": "answered",
        "claims": [
            {
                "text": "Hotel reimbursement is EUR 85.",
                "source_ids": ["S1"],
            }
        ],
        "unanswered_parts": [],
    })

    answer = parse_response(content, context)

    assert answer.status == "answered"
    assert len(answer.claims) == 1
    assert answer.claims[0].sources[0] is context.sources[0]


def test_unknown_source_id(context):
    content = json.dumps({
        "status": "answered",
        "claims": [
            {
                "text": "Hotel reimbursement is EUR 85.",
                "source_ids": ["S99"],
            }
        ],
        "unanswered_parts": [],
    })

    with pytest.raises(ResponseValidationError, match="Unknown source"):
        parse_response(content, context)


def test_invalid_json(context):
    with pytest.raises(ResponseValidationError, match="Invalid response JSON"):
        parse_response("invalid json", context)


def test_partial_answer(context):
    content = json.dumps({
        "status": "partially_answered",
        "claims": [
            {
                "text": "Hotel reimbursement is EUR 85.",
                "source_ids": ["S1"],
            }
        ],
        "unanswered_parts": [
            "Maximum flight reimbursement"
        ],
    })

    answer = parse_response(content, context)

    assert answer.status == "partially_answered"
    assert len(answer.claims) == 1
    assert answer.unanswered_parts == (
        "Maximum flight reimbursement",
    )
