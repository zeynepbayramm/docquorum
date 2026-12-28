import pytest

from docquorum.llm import CachedClient, FakeClient, LLMError, LLMRequest, Message


def request(text: str = "hello", model: str = "m") -> LLMRequest:
    return LLMRequest(model=model, messages=(Message(role="user", content=text),))


def test_repeated_request_is_served_from_cache(tmp_path):
    fake = FakeClient(["first", "second"])
    client = CachedClient(fake, tmp_path / "nested" / "cache.sqlite")

    original = client.complete(request())
    repeated = client.complete(request())

    assert (original.text, original.cached) == ("first", False)
    assert (repeated.text, repeated.cached) == ("first", True)
    assert len(fake.requests) == 1


def test_different_text_or_model_is_a_different_entry(tmp_path):
    fake = FakeClient(["a", "b", "c"])
    client = CachedClient(fake, tmp_path / "cache.sqlite")

    answers = [
        client.complete(r).text for r in (request("x"), request("y"), request("x", model="other"))
    ]

    assert answers == ["a", "b", "c"]


def test_changed_namespace_does_not_reuse_old_answers(tmp_path):
    path = tmp_path / "cache.sqlite"
    CachedClient(FakeClient(["old"]), path, "ctx=4096").complete(request())

    answer = CachedClient(FakeClient(["new"]), path, "ctx=8192").complete(request())

    assert answer.text == "new"


def test_errors_are_not_cached(tmp_path):
    path = tmp_path / "cache.sqlite"
    with pytest.raises(LLMError):
        CachedClient(FakeClient([]), path).complete(request())

    assert CachedClient(FakeClient(["recovered"]), path).complete(request()).text == "recovered"
