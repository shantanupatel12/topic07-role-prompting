"""Guarded model calls: token budget, step limit, timeout, retry, validation and tracing."""
import json
import os
import pathlib
import time
from datetime import datetime, timezone
from typing import Any, Callable, TypeVar

TRACES = pathlib.Path(__file__).parent / "traces"
MODEL = os.getenv("MODEL") or "gpt-4o-mini"
TIMEOUT_S = float(os.getenv("TIMEOUT_S") or 30)
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS") or 5)
MAX_STEPS = int(os.getenv("MAX_STEPS") or 60)
TOKEN_BUDGET = int(os.getenv("TOKEN_BUDGET") or 3000)
MAX_OUTPUT_TOKENS = 2048
TRANSIENT = ("APITimeoutError", "APIConnectionError", "RateLimitError",
             "InternalServerError", "TimeoutError", "ConnectionError")
T = TypeVar("T")


class BudgetExceeded(Exception):
    """The request is larger than the token budget."""


class StepLimitExceeded(Exception):
    """Too many API calls in one run."""


class InvalidOutput(Exception):
    """Model output failed validation and was quarantined."""


class Steps:
    def __init__(self, limit: int = MAX_STEPS) -> None:
        self.limit, self.used = limit, 0

    def tick(self) -> None:
        if self.used >= self.limit:
            trace("step_limit", limit=self.limit, message="step limit reached")
            raise StepLimitExceeded(f"step limit of {self.limit} API calls reached")
        self.used += 1


def trace(event: str, **data: Any) -> None:
    TRACES.mkdir(parents=True, exist_ok=True)
    record = {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **data}
    with (TRACES / "trace.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def estimate_tokens(messages: list[dict]) -> int:
    """Rough estimate: about 4 characters per token."""
    return sum(len(m["content"]) // 4 + 4 for m in messages)


def make_client(base_url: str | None = None, api_key: str | None = None,
                timeout: float = TIMEOUT_S) -> Any:
    from openai import OpenAI
    key = api_key or os.getenv("OPENAI_API_KEY")
    if not key:
        raise SystemExit("Set the OPENAI_API_KEY environment variable first (see README).")
    return OpenAI(api_key=key, base_url=base_url or os.getenv("OPENAI_BASE_URL") or None,
                  timeout=timeout, max_retries=0)


def with_retry(call: Callable[[], T], attempts: int = MAX_ATTEMPTS,
               sleep: Callable[[float], None] = time.sleep) -> T:
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except Exception as error:
            name = type(error).__name__
            if name not in TRANSIENT or attempt == attempts:
                trace("call_failed", attempt=attempt, error=name)
                raise
            delay = min(2 ** attempt, 30)
            trace("retry", attempt=attempt, error=name, delay_s=delay)
            print(f"[retry] attempt {attempt} failed with {name}; waiting {delay}s")
            sleep(delay)
    raise ValueError("attempts must be at least 1")


def complete(messages: list[dict], client: Any, steps: Steps, label: str,
             check: Callable[[str], T]) -> T:
    """Call the model; `check` returns a clean value or raises ValueError. One corrective retry."""
    for attempt in (1, 2):
        size = estimate_tokens(messages)
        if size > TOKEN_BUDGET:
            trace("budget_reject", label=label, tokens=size, budget=TOKEN_BUDGET)
            raise BudgetExceeded(f"request of ~{size} tokens exceeds budget {TOKEN_BUDGET}")

        def call() -> Any:
            steps.tick()
            return client.chat.completions.create(
                model=MODEL, temperature=0.2, max_tokens=MAX_OUTPUT_TOKENS, messages=messages)

        started = time.perf_counter()
        response = with_retry(call)
        raw = response.choices[0].message.content or ""
        usage = getattr(response, "usage", None)
        trace("model_call", label=label, model=MODEL, messages=messages, output=raw,
              latency_s=round(time.perf_counter() - started, 3),
              total_tokens=getattr(usage, "total_tokens", None))
        time.sleep(float(os.getenv("REQUEST_DELAY") or 0))
        try:
            return check(raw)
        except ValueError as error:
            trace("quarantine", label=label, attempt=attempt, reason=str(error), raw=raw[:500])
            messages = [*messages, {"role": "user",
                                    "content": f"Your reply was rejected: {error}. Try again."}]
    raise InvalidOutput(f"{label}: output failed validation twice")
