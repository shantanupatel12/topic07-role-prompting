import llm
import pytest
from preflight import demo_guardrails


def test_retry_backs_off_and_is_capped():
    delays = []

    def call():
        raise TimeoutError()

    with pytest.raises(TimeoutError):
        llm.with_retry(call, attempts=3, sleep=delays.append)
    assert delays == [2, 4]


def test_non_transient_error_is_not_retried():
    delays = []
    with pytest.raises(KeyError):
        llm.with_retry(lambda: {}["x"], sleep=delays.append)
    assert delays == []


def test_budget_blocks_the_call(fake):
    client = fake()
    with pytest.raises(llm.BudgetExceeded):
        llm.complete([{"role": "user", "content": "x" * 40000}], client, llm.Steps(), "t", str)
    assert client.seen == []


def test_step_limit():
    with pytest.raises(llm.StepLimitExceeded):
        llm.Steps(limit=0).tick()


def test_real_client_times_out_against_silent_server(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)
    assert "APITimeoutError" in demo_guardrails()[0]
