"""MKC-48, review N4 of MKC-47: the replay key must include `chat_structured`'s `method`.

`ModelClient.chat_structured(..., method=...)` passes LangChain's structured-output method
(`json_schema` for the decision layer's fallback, ADR 004). The replay key is built from the
client method name (`chat_structured`) only, so a reply recorded with one structured-output
method replays for a call with another. A different method can give a different reply, so
the key must change with it.

Pinned at the `ModelClient` level only: `replay_key` may take the method however the
development agent likes, as long as the existing calls of `tests/models/test_replay.py`
(which pass no such argument) keep working, and a call without `method` keeps replaying
what was recorded without it.
"""

from pathlib import Path

import pytest

from mkc.models.client import ModelClient
from mkc.models.replay import ReplayStore
from mkc.models.types import ReplayMiss
from tests.models.fakes import ai, fake
from tests.models.test_client import USER, Built, Verdict, config

CALL = {"id": "s1", "name": "Verdict", "args": {"code": "9", "confident": True}}


def _recorder(tmp_path: Path) -> ModelClient:
    factory = Built(fake(ai("", tool_calls=[CALL])))
    return ModelClient(config(), factory, mode="record", store=ReplayStore(tmp_path))


def _replayer(tmp_path: Path) -> tuple[ModelClient, Built]:
    factory = Built(fake())
    client = ModelClient(config(), factory, mode="replay", store=ReplayStore(tmp_path))
    return client, factory


def test_a_reply_recorded_with_json_schema_does_not_replay_without_a_method(
    tmp_path: Path,
) -> None:
    _recorder(tmp_path).chat_structured("decide", USER, Verdict, method="json_schema")
    replayer, factory = _replayer(tmp_path)
    with pytest.raises(ReplayMiss):
        replayer.chat_structured("decide", USER, Verdict)
    assert factory.calls == []


def test_a_reply_recorded_without_a_method_does_not_replay_for_json_schema(
    tmp_path: Path,
) -> None:
    _recorder(tmp_path).chat_structured("decide", USER, Verdict)
    replayer, factory = _replayer(tmp_path)
    with pytest.raises(ReplayMiss):
        replayer.chat_structured("decide", USER, Verdict, method="json_schema")
    assert factory.calls == []


def test_the_same_method_replays_the_recorded_reply(tmp_path: Path) -> None:
    """Green guard: the fix keeps record/replay working for both kinds of call."""
    recorder = _recorder(tmp_path)
    with_method = recorder.chat_structured("decide", USER, Verdict, method="json_schema")
    replayer, factory = _replayer(tmp_path)
    assert replayer.chat_structured("decide", USER, Verdict, method="json_schema") == with_method
    assert factory.calls == []


def test_a_call_without_a_method_still_replays(tmp_path: Path) -> None:
    """Green guard: callers that never pass `method` (every role but `decide`) replay as
    before."""
    recorded = _recorder(tmp_path).chat_structured("facts", USER, Verdict)
    replayer, factory = _replayer(tmp_path)
    assert replayer.chat_structured("facts", USER, Verdict) == recorded
    assert factory.calls == []
