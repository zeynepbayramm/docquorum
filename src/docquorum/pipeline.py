"""The whole path of one document: extract, verify, combine, check, summarise."""

from pydantic import BaseModel

from docquorum.agents.evidence import DocumentEvidence
from docquorum.agents.extractor import ExtractionResult, build_extractors, run_extractors
from docquorum.agents.summarizer import summarize
from docquorum.agents.verifier import Verification, find_inconsistencies, verify
from docquorum.aggregation import Aggregate, Strategy, aggregate
from docquorum.config import Settings
from docquorum.ingestion import Document
from docquorum.llm import LLMClient, LLMError
from docquorum.normalize import same_value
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
    # Numbers and dates in the summary that the document does not contain.
    summary_doubts: list[str] = []
    method: str  # "single" or the name of the aggregation strategy

    @property
    def model_failures(self) -> list[str]:
        """Steps that had to do without their model. The result is still usable."""
        steps = (("verifier", self.verification.error), ("judge", self.final.error))
        return [name for name, error in steps if error]

    @property
    def fields_to_review(self) -> list[str]:
        unclear = {
            name
            for name, options in self.verification.candidates.items()
            for option in options
            if option.unclear and same_value(option.value, self.final.values[name])
        }
        return [
            name
            for name, score in self.final.confidence.items()
            if score < REVIEW_BELOW or name in unclear
        ]


def process(
    client: LLMClient,
    settings: Settings,
    document: Document,
    document_type: DocumentType,
    strategy: Strategy = Strategy.WEIGHTED,
    summary_language: str = "English",
    single_agent: bool = False,
) -> ProcessedDocument:
    """With `single_agent`, only agent A reads the document and code checks its answers.

    In the evaluation this was as accurate as the team. It also stays with one model, so
    nothing has to be swapped in graphics memory.
    """
    extractors = build_extractors(settings)
    if single_agent:
        extractors, strategy = extractors[:1], Strategy.WEIGHTED
    verifier_model = None if single_agent else settings.verifier_model
    [extractions] = run_extractors(client, extractors, [(document, document_type)])
    if all(result.error for result in extractions):
        raise PipelineError(extractions[0].error)
    verification = verify(client, verifier_model, document, document_type, extractions)
    final = aggregate(strategy, client, settings.judge_model, document, document_type, verification)
    issues = find_inconsistencies(final.values)
    found = sum(value is not None for value in final.values.values())
    if found < len(final.values) / 3:
        kind = document_type.value.replace("_", " ")
        issues.append(f"Few of the expected fields were found. Is this really an {kind}?")
    try:
        summary = summarize(
            client, settings.summarizer_model, document, final.values, issues, summary_language
        )
    except LLMError:
        summary = None  # the extracted data is still worth keeping
    doubts = DocumentEvidence(document.text).missing_from(summary) if summary else []
    return ProcessedDocument(
        document=document,
        document_type=document_type,
        extractions=extractions,
        verification=verification,
        final=final,
        issues=issues,
        summary=summary,
        summary_doubts=doubts,
        method="single" if single_agent else strategy.value,
    )
