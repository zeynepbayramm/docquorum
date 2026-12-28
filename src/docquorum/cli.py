"""Command line entry point: `docquorum check`, `read` and `extract`."""

import argparse
import sys
from pathlib import Path

from pydantic import BaseModel

from docquorum.agents.extractor import build_extractors, run_extractors
from docquorum.config import Settings
from docquorum.ingestion import DocumentError, read_document
from docquorum.llm import LLMClient, LLMError, Message, build_client, generate_structured
from docquorum.llm.litellm_client import LiteLLMClient
from docquorum.rag import Embedder, LiteLLMEmbedder
from docquorum.schemas import SCHEMAS, DocumentType


class Probe(BaseModel):
    invoice_number: str
    total: float


_PROBE_MESSAGES = [
    Message(role="system", content="Extract the requested fields. Answer in JSON."),
    Message(role="user", content="Fatura No: TR-2041\nGenel Toplam: 1.250,50 TL"),
]
_EXPECTED = Probe(invoice_number="TR-2041", total=1250.50)


def check(settings: Settings, client: LLMClient, embedder: Embedder) -> bool:
    """Send one tiny Turkish invoice to each model and report the outcome."""
    roles: dict[str, list[str]] = {}
    for role, model in settings.models_by_role().items():
        roles.setdefault(model, []).append(role)

    all_reachable = True
    for model, used_by in roles.items():
        print(f"{model}  ({', '.join(used_by)})", flush=True)
        try:
            answer = generate_structured(client, model, _PROBE_MESSAGES, Probe).value
        except LLMError as error:
            all_reachable = False
            print(f"  FAILED: {error}")
            continue
        verdict = "OK" if answer == _EXPECTED else "RUNS, BUT MISREAD THE SAMPLE"
        print(f"  {verdict}: {answer.model_dump_json()}")
    print(f"{embedder.name}  (document search)", flush=True)
    try:
        print(f"  OK: {len(embedder.embed(['Merhaba'])[0])} dimensions")
    except LLMError as error:
        all_reachable = False
        print(f"  FAILED: {error}")
    return all_reachable


def show_text(path: Path) -> bool:
    """Print what the agents will see, which is the first thing to check on bad results."""
    try:
        document = read_document(path)
    except DocumentError as error:
        print(error, file=sys.stderr)
        return False
    for page in document.pages:
        print(f"--- page {page.number} ---\n{page.text}")
    return True


def show_extraction(
    path: Path, document_type: DocumentType, settings: Settings, client: LLMClient
) -> bool:
    """Print what each agent found, side by side."""
    try:
        document = read_document(path)
    except DocumentError as error:
        print(error, file=sys.stderr)
        return False
    [results] = run_extractors(client, build_extractors(settings), [(document, document_type)])
    for result in results:
        status = result.error or f"{result.latency_seconds:.1f} s"
        print(f"Agent {result.agent}: {result.model}, {status}")
    succeeded = [result for result in results if not result.error]
    if not succeeded:
        return False
    print(f"\n{'field':<16}" + "".join(f"{result.agent:<34}" for result in succeeded))
    for name in SCHEMAS[document_type].model_fields:
        cells = ("-" if r.values[name] is None else str(r.values[name]) for r in succeeded)
        print(f"{name:<16}" + "".join(f"{cell:<34}" for cell in cells))
    return True


def main() -> None:
    # Windows consoles may default to a code page without Turkish letters.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(prog="docquorum")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="test that every configured model responds")
    read = commands.add_parser("read", help="print the text extracted from a PDF")
    read.add_argument("file", type=Path)
    extract = commands.add_parser("extract", help="run the three extractors on a PDF")
    extract.add_argument("file", type=Path)
    extract.add_argument("--type", type=DocumentType, choices=list(DocumentType), required=True)
    arguments = parser.parse_args()

    if arguments.command == "read":
        sys.exit(0 if show_text(arguments.file) else 1)
    settings = Settings()
    if arguments.command == "extract":
        client = build_client(settings)
        sys.exit(0 if show_extraction(arguments.file, arguments.type, settings, client) else 1)
    # The cache is skipped on purpose: a stored answer would hide a stopped server.
    sys.exit(0 if check(settings, LiteLLMClient(settings), LiteLLMEmbedder(settings)) else 1)


if __name__ == "__main__":
    main()
