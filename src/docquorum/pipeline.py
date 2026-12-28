"""The whole path of one document: extract, verify, combine, check, summarise."""

from pydantic import BaseModel

from docquorum.agents.extractor import ExtractionResult, build_extractors, run_extractors
from docquorum.agents.summarizer import summarize
from docquorum.agents.verifier import Verification, find_inconsistencies, verify
from docquorum.aggregation import Aggregate, Strategy, aggregate
from docquorum.config import Settings
from docquorum.ingestion import Document
from docquorum.llm import LLMClient, LLMError
from docquorum.schemas import DocumentType

REVIEW_BELOW = 0.6


class PipelineError(RuntimeError):
    """No extractor produced a usable answer."""


class ProcessedDocument(BaseModel):
    document: Document
    document_type: DocumentType
    extractions: list[ExtractionResult]
    verification: Verification
    final: Aggregate
    issues: list[str]
    summary: str | None

    @property
    def fields_to_review(self) -> list[str]:
        return [name for name, score in self.final.confidence.items() if score < REVIEW_BELOW]


def process(
    client: LLMClient,
    settings: Settings,
    document: Document,
    document_type: DocumentType,
    strategy: Strategy = Strategy.WEIGHTED,
    summary_language: str = "English",
) -> ProcessedDocument:
    [extractions] = run_extractors(client, build_extractors(settings), [(document, document_type)])
    if all(result.error for result in extractions):
        raise PipelineError(extractions[0].error)
    verification = verify(client, settings.verifier_model, document, document_type, extractions)
    final = aggregate(strategy, client, settings.judge_model, document, document_type, verification)
    issues = find_inconsistencies(final.values)
    try:
        summary = summarize(
            client, settings.summarizer_model, document, final.values, issues, summary_language
        )
    except LLMError:
        summary = None  # the extracted data is still worth keeping
    return ProcessedDocument(
        document=document,
        document_type=document_type,
        extractions=extractions,
        verification=verification,
        final=final,
        issues=issues,
        summary=summary,
    )
