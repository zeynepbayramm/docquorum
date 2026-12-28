"""A client wrapper that stores answers in SQLite and replays them.

The evaluation compares several aggregation strategies on the same agent outputs.
Without a cache each strategy would trigger new, slightly different model calls, and
the comparison would mix strategy effects with model randomness.
"""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from docquorum.llm.base import LLMClient, LLMRequest, LLMResponse


class CachedClient:
    def __init__(self, inner: LLMClient, path: Path, namespace: str = "") -> None:
        """`namespace` holds settings outside the request that also change answers."""
        self._inner = inner
        self._path = path
        self._namespace = namespace
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, body TEXT NOT NULL)"
            )

    def complete(self, request: LLMRequest) -> LLMResponse:
        key = self._key(request)
        with closing(self._connect()) as db:
            row = db.execute("SELECT body FROM responses WHERE key = ?", (key,)).fetchone()
        if row:
            return LLMResponse.model_validate_json(row[0]).model_copy(update={"cached": True})

        # Failures raise here, so only successful answers are ever stored.
        response = self._inner.complete(request)
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO responses (key, body) VALUES (?, ?)",
                (key, response.model_dump_json()),
            )
        return response

    def _key(self, request: LLMRequest) -> str:
        payload = json.dumps(
            {"namespace": self._namespace, "request": request.model_dump(mode="json")},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _connect(self) -> sqlite3.Connection:
        # One short-lived connection per operation keeps this safe under Streamlit,
        # which runs user sessions in different threads.
        return sqlite3.connect(self._path, timeout=30)
