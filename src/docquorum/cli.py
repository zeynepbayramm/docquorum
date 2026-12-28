"""Command line entry point: `docquorum check` and `docquorum read FILE`."""

import argparse
import sys
from pathlib import Path

from pydantic import BaseModel

from docquorum.config import Settings
from docquorum.ingestion import DocumentError, read_pdf
from docquorum.llm import LLMClient, LLMError, Message, generate_structured
from docquorum.llm.litellm_client import LiteLLMClient


class Probe(BaseModel):
    invoice_number: str
    total: float


_PROBE_MESSAGES = [
    Message(role="system", content="Extract the requested fields. Answer in JSON."),
    Message(role="user", content="Fatura No: TR-2041\nGenel Toplam: 1.250,50 TL"),
]
_EXPECTED = Probe(invoice_number="TR-2041", total=1250.50)


def check(settings: Settings, client: LLMClient) -> bool:
    """Send one tiny Turkish invoice to each model and report the outcome."""
    roles: dict[str, list[str]] = {}
    for role, model in settings.models_by_role().items():
        roles.setdefault(model, []).append(role)

    all_reachable = True
    for model, used_by in roles.items():
        print(f"{model}  ({', '.join(used_by)})")
        try:
            answer = generate_structured(client, model, _PROBE_MESSAGES, Probe)
        except LLMError as error:
            all_reachable = False
            print(f"  FAILED: {error}")
            continue
        verdict = "OK" if answer == _EXPECTED else "RUNS, BUT MISREAD THE SAMPLE"
        print(f"  {verdict}: {answer.model_dump_json()}")
    return all_reachable


def show_text(path: Path) -> bool:
    """Print what the agents will see, which is the first thing to check on bad results."""
    try:
        document = read_pdf(path)
    except DocumentError as error:
        print(error, file=sys.stderr)
        return False
    for page in document.pages:
        print(f"--- page {page.number} ---\n{page.text}")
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
    arguments = parser.parse_args()

    if arguments.command == "read":
        sys.exit(0 if show_text(arguments.file) else 1)
    settings = Settings()
    # The cache is skipped on purpose: a stored answer would hide a stopped server.
    sys.exit(0 if check(settings, LiteLLMClient(settings)) else 1)


if __name__ == "__main__":
    main()
