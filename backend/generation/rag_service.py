
from backend.generation.context_builder import ContextBuilder
from backend.generation.generation_models import RAGAnswer
from backend.generation.prompt_builder import build_prompts
from backend.generation.response_parser import (
    RESPONSE_FORMAT,
    parse_response,
)
from backend.llm.llm_service import LLMService
from backend.retrieval.retrieval_service import RetrievalService, validate_question


class RAGService:

    def __init__(
        self,
        retrieval_service: RetrievalService,
        context_builder: ContextBuilder,
        llm_service: LLMService,
    ) -> None:
        self.retrieval_service = retrieval_service
        self.context_builder = context_builder
        self.llm_service = llm_service

    def answer(
        self,
        question: str,
        document_ids: list[str] | None = None,
    ) -> RAGAnswer:

        question = validate_question(question)

        results = self.retrieval_service.retrieve(
            query=question,
            document_ids=document_ids,
        )

        context = self.context_builder.build(results)

        if context.is_empty:
            return RAGAnswer(
                status="insufficient_evidence",
                claims=(),
                unanswered_parts=(question,),
            )

        system_prompt, user_prompt = build_prompts(
            question=question,
            context=context,
        )

        response = self.llm_service.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_format=RESPONSE_FORMAT,
        )

        return parse_response(
            content=response.content,
            context=context,
        )
