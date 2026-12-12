from uuid import uuid5, NAMESPACE_URL
import json
from transformers import AutoTokenizer
from docling.chunking import HybridChunker
from docling_core.types.doc import DoclingDocument, DocItemLabel
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from docling_core.transforms.serializer.markdown import MarkdownTableSerializer
from docling_core.transforms.chunker.hierarchical_chunker import (
    ChunkingDocSerializer,
    ChunkingSerializerProvider,
)
from backend.ingestion.chunk_models import (
    Chunk,
    SourceSpan,
    BoundingBox,
)

class MDTableSerializerProvider(ChunkingSerializerProvider):
    def get_serializer(self, doc):
        return ChunkingDocSerializer(
            doc=doc,
            table_serializer=MarkdownTableSerializer(),
        )

class DocumentChunker:

    def __init__(
        self,
        max_tokens: int = 512,
        merge_peers: bool = False,
    ):
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")

        self.max_tokens = max_tokens

        self.tokenizer = HuggingFaceTokenizer(
            tokenizer=AutoTokenizer.from_pretrained("BAAI/bge-m3"),
            max_tokens=max_tokens,
        )

        self.chunker = HybridChunker(
            tokenizer=self.tokenizer,
            merge_peers=merge_peers,
            always_emit_headings=True,
            repeat_table_header=True,
            omit_header_on_overflow=False,
            serializer_provider=MDTableSerializerProvider(),
        )

    @staticmethod
    def _extract_sources(docling_chunk) -> tuple[SourceSpan, ...]:
        sources = []

        for item in docling_chunk.meta.doc_items:
            for prov in item.prov:
                bbox = BoundingBox(
                    left=prov.bbox.l,
                    top=prov.bbox.t,
                    right=prov.bbox.r,
                    bottom=prov.bbox.b,
                    coord_origin=prov.bbox.coord_origin.value,
                )

                source = SourceSpan(
                    item_ref=item.self_ref,
                    item_label=item.label.value,
                    page_number=prov.page_no,
                    bbox=bbox,
                    charspan=tuple(prov.charspan),
                )

                sources.append(source)

        return tuple(sources)
    
    @staticmethod
    def _generate_chunk_id(
        document_id: str,
        chunk_index: int,
        embedding_text: str,
    ) -> str:
        key = json.dumps(
            [document_id, chunk_index, embedding_text],
            ensure_ascii=False,
        )

        return str(uuid5(NAMESPACE_URL, key))

    def chunk(
        self,
        document: DoclingDocument,
        document_id: str,
    ) -> list[Chunk]:

        if not document_id.strip():
            raise ValueError("document_id must not be empty")

        chunks: list[Chunk] = []

        for docling_chunk in self.chunker.chunk(dl_doc=document):

            text = docling_chunk.text

            embedding_text = self.chunker.contextualize(
                chunk=docling_chunk
            )
            if not text.strip():
                # Docling emits standalone headings as metadata with no body.
                meta = docling_chunk.meta
                if not meta.headings or meta.doc_items[-1].label not in (
                    DocItemLabel.TITLE, DocItemLabel.SECTION_HEADER
                ):
                    continue
                text = meta.headings[-1].strip()
                embedding_text = embedding_text.strip()
                if not text or not embedding_text:
                    continue

            token_count = self.tokenizer.count_tokens(
                embedding_text
            )

            chunk_index = len(chunks)

            if token_count > self.max_tokens:
                raise ValueError(
                    f"Chunk {chunk_index} exceeds token limit: "
                    f"{token_count}/{self.max_tokens}"
                )

            sources = self._extract_sources(docling_chunk)

            if not sources:
                raise ValueError(
                    f"Chunk {chunk_index} has no source metadata"
                )

            chunk = Chunk(
                chunk_id=self._generate_chunk_id(
                    document_id,
                    chunk_index,
                    embedding_text,
                ),
                document_id=document_id,
                chunk_index=chunk_index,
                text=text,
                embedding_text=embedding_text,
                token_count=token_count,
                headings=tuple(docling_chunk.meta.headings or ()),
                captions=tuple(docling_chunk.meta.captions or ()),
                sources=sources,
            )

            chunks.append(chunk)

        return chunks