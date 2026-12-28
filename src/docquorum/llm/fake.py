"""A scripted client for tests: no model, no network, same answer every time."""

from collections.abc import Callable, Iterable

from docquorum.llm.base import LLMError, LLMRequest, LLMResponse


class FakeClient:
    """Replies with the given texts in order, or with whatever a function returns."""

    def __init__(self, replies: Iterable[str] | Callable[[LLMRequest], str]) -> None:
        self.requests: list[LLMRequest] = []
        self._function = replies if callable(replies) else None
        self._queue = [] if callable(replies) else list(replies)

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if self._function:
            text = self._function(request)
        elif self._queue:
            text = self._queue.pop(0)
        else:
            raise LLMError("FakeClient has no replies left")
        return LLMResponse(text=text, model=request.model)
