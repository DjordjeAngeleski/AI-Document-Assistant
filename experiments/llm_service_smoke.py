
import json

from backend.llm.llm_service import LLMService
from experiments.llm_api_experiment import (
    SYSTEM_PROMPT,
    RESPONSE_FORMAT,
    TEST_CASES,
)


def main() -> None:
    service = LLMService()

    question, sources = TEST_CASES["multi_hop"]

    user_prompt = (
        f"Question: {question}\n\n"
        "Sources:\n" + "\n\n".join(sources)
    )

    result = service.generate(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        response_format=RESPONSE_FORMAT,
    )

    print(f"Model: {result.model}")
    print(f"Latency: {result.latency_seconds:.2f}s")
    print(f"Finish reason: {result.finish_reason}")
    print(f"Usage: {result.usage}")

    print("\nParsed content:")
    print(
        json.dumps(
            json.loads(result.content),
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
