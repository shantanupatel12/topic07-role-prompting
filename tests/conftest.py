import pathlib
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import llm  # noqa: E402


@pytest.fixture(autouse=True)
def temp_traces(tmp_path, monkeypatch):
    """Keep test output out of the evidence folder."""
    monkeypatch.setattr(llm, "TRACES", tmp_path)


class FakeClient:
    """API test double for unit tests. `reply` receives the messages and returns text."""

    def __init__(self, reply) -> None:
        self.reply, self.seen = reply, []
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs):
        self.seen.append(kwargs["messages"])
        message = SimpleNamespace(content=self.reply(kwargs["messages"]))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)


@pytest.fixture
def fake():
    return lambda reply="OK": FakeClient(reply if callable(reply) else lambda _: reply)
