
import json
import os
from time import perf_counter

import requests
from dotenv import load_dotenv

from backend.config import PROJECT_ROOT
from backend.generation.prompt_builder import SYSTEM_PROMPT
from backend.generation.response_parser import (
    RESPONSE_FORMAT,
    parse_response,
)


load_dotenv(PROJECT_ROOT / ".env")

ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()

if not ACCOUNT_ID or not API_TOKEN:
    raise RuntimeError("Missing Cloudflare credentials")

URL = (
    f"https://api.cloudflare.com/client/v4/"
    f"accounts/{ACCOUNT_ID}/ai/v1/chat/completions"
)

HEADERS = {
    "Authorization": f"Bearer {API_TOKEN}",
}

MODELS = (
    "@cf/openai/gpt-oss-20b",
    "@cf/openai/gpt-oss-120b",
)



TEST_CASES = {
    "single_hop": (
        "What is the maximum nightly hotel reimbursement?",
        [
            "[S1] Hotel expenses are reimbursed up to EUR 85 per night.",
            "[S2] Taxi expenses require an original receipt.",
        ],
    ),

    "multi_hop": (
        "Can a newly hired employee approve a EUR 750 training expense?",
        [
            "[S1] Newly hired employees are classified as Level 1 employees.",
            "[S2] Level 1 employees may approve expenses up to EUR 500.",
            "[S3] Level 2 employees may approve expenses up to EUR 2000.",
        ],
    ),

    "numerical_reasoning": (
        "Does a training expense of exactly EUR 600 require "
        "Finance Director approval under this rule?",
        [
            "[S1] Training expenses exceeding EUR 600 require "
            "Finance Director approval.",
        ],
    ),

    "unanswerable": (
        "How many weeks of parental leave are employees entitled to?",
        [
            "[S1] Employees receive 20 days of annual leave.",
            "[S2] Employees must report sick leave to their manager.",
            "[S3] Unused annual leave expires on March 31.",
        ],
    ),

    "partially_answerable": (
        "What is the maximum hotel reimbursement per night "
        "and what is the maximum flight reimbursement?",
        [
            "[S1] Hotel expenses are reimbursed up to EUR 85 per night.",
            "[S2] All business flights require prior approval.",
        ],
    ),

    "conflicting_evidence": (
        "What is the maximum hotel reimbursement per night?",
        [
            "[S1] Travel Policy A: Hotel reimbursement is limited "
            "to EUR 85 per night.",
            "[S2] Travel Policy B: Hotel reimbursement is limited "
            "to EUR 110 per night.",
        ],
    ),

    "table_understanding": (
        "What is the total annual training allowance "
        "for two senior and three junior employees?",
        [
            "[S1] Annual training allowances:\n"
            "| Employee category | Annual allowance |\n"
            "|---|---:|\n"
            "| Junior | EUR 300 |\n"
            "| Senior | EUR 800 |\n"
            "| Manager | EUR 1200 |",
            "[S2] Equipment allowances are calculated separately.",
        ],
    ),

    "cross_language": (
        "U kom roku zaposleni mora da prijavi bezbednosni incident "
        "i kome ga prijavljuje?",
        [
            "[S1] Security incidents must be reported within "
            "24 hours of discovery.",
            "[S2] All security incident reports must be submitted "
            "to the Information Security Officer.",
            "[S3] Equipment failures must be reported to IT Support.",
        ],
    ),
    "conflicting_evidence_reversed": (
        "What is the maximum hotel reimbursement per night?",
        [
            "[S1] Travel Policy B: Hotel reimbursement is limited "
            "to EUR 110 per night.",
            "[S2] Travel Policy A: Hotel reimbursement is limited "
            "to EUR 85 per night.",
        ],
    ),

    "conflicting_dates": (
        "When must security incidents be reported?",
        [
            "[S1] Security Policy A: Incidents must be reported "
            "within 24 hours of discovery.",
            "[S2] Security Policy B: Incidents must be reported "
            "within 48 hours of discovery.",
        ],
    ),

    "resolved_conflict": (
        "What is the maximum hotel reimbursement per night?",
        [
            "[S1] Travel Policy A: Hotel reimbursement is limited "
            "to EUR 85 per night.",
            "[S2] Travel Policy B supersedes Travel Policy A "
            "and sets the hotel reimbursement limit "
            "to EUR 110 per night.",
        ],
    ),
}


def test_model(
    model: str,
    structured: bool,
    case_name: str,
    question: str,
    sources: list[str],
) -> None:

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": (
                f"Question: {question}\n\n"
                "Sources:\n" + "\n\n".join(sources)
            ),
        },
    ]


    
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 2048,
        "stream": False,
    }

    if structured:
        payload["response_format"] = RESPONSE_FORMAT

    print("\n" + "=" * 80)
    print(f"Model: {model}")
    print(f"Structured output: {structured}")
    print(f"Test case: {case_name}")
    start = perf_counter()

    try:
        response = requests.post(
            URL,
            headers=HEADERS,
            json=payload,
            timeout=120,
        )
    except requests.RequestException as exc:
        print(f"Request failed: {type(exc).__name__}")
        return

    elapsed = perf_counter() - start

    print(f"Latency: {elapsed:.2f}s")
    print(f"HTTP status: {response.status_code}")

    try:
        result = response.json()
    except ValueError:
        print("API returned invalid JSON")
        return

    print("API response:")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    if not response.ok:
        return

    if structured:
        try:
            content = result["choices"][0]["message"]["content"]

            parsed = (
                json.loads(content)
                if isinstance(content, str)
                else content
            )

            print("\nParsed structured output:")
            print(json.dumps(parsed, indent=2, ensure_ascii=False))

        except (KeyError, IndexError, TypeError, ValueError):
            print("Structured output parsing failed")


# if __name__ == "__main__":
#     for case_name, (question, sources) in TEST_CASES.items():
#         for model in MODELS:
#             test_model(
#                 model=model,
#                 structured=True,
#                 case_name=case_name,
#                 question=question,
#                 sources=sources,
#             )

if __name__ == "__main__":
    for case_name, (question, sources) in TEST_CASES.items():
        test_model(
            model="@cf/openai/gpt-oss-120b",
            structured=True,
            case_name=case_name,
            question=question,
            sources=sources,
        )