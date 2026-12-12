
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LLMUsage:
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    neurons: float | None = None


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    model: str
    finish_reason: str
    usage: LLMUsage
    latency_seconds: float
