import json
from types import SimpleNamespace

import pytest

from conftest import make_job
from jobhunter.llm import ClaudeJudge, LLMError
from jobhunter.schemas import FitScore


class FakeMessages:
    def __init__(self, response):
        self.response = response
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def _client(text: str, stop_reason: str = "end_turn"):
    response = SimpleNamespace(
        stop_reason=stop_reason,
        content=[SimpleNamespace(type="text", text=text)],
        _request_id="req_test",
    )
    messages = FakeMessages(response)
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


def test_score_sends_structured_request_and_parses():
    payload = {"score": 8, "job_size": "small", "reason": "fits", "risks": [], "relevant_experience": ["RAG"]}
    client, messages = _client(json.dumps(payload))
    judge = ClaudeJudge("claude-opus-5-5", "medium", client=client)

    fit = judge.score(make_job(), ["## Book library RAG assistant"])

    assert fit == FitScore(**payload)
    kw = messages.kwargs
    assert kw["model"] == "claude-opus-5-5"
    assert kw["fallbacks"] == "default"
    assert kw["output_config"]["effort"] == "medium"
    schema = kw["output_config"]["format"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(payload)
    assert "Book library RAG assistant" in kw["messages"][0]["content"]


def test_refusal_raises():
    client, _ = _client("", stop_reason="refusal")
    with pytest.raises(LLMError):
        ClaudeJudge("claude-opus-5-5", client=client).score(make_job(), [])
