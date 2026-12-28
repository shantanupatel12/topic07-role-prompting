"""Guardrail evidence that needs no API key: a local server that accepts and never answers."""
import socket

import llm


def demo_guardrails() -> list[str]:
    log: list[str] = []
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(8)
    url = f"http://127.0.0.1:{server.getsockname()[1]}/v1"
    client = llm.make_client(base_url=url, api_key="placeholder-not-a-key", timeout=0.5)
    ask = [{"role": "user", "content": "hi"}]
    try:
        llm.with_retry(lambda: client.chat.completions.create(model="none", messages=ask), attempts=3)
    except Exception as error:
        log.append(f"[timeout+retry] gave up after 3 attempts: {type(error).__name__}")
    finally:
        server.close()
    try:
        llm.complete([{"role": "user", "content": "x" * 40000}], client, llm.Steps(), "demo", str)
    except llm.BudgetExceeded as error:
        log.append(f"[budget] {error}")
    try:
        llm.Steps(limit=0).tick()
    except llm.StepLimitExceeded as error:
        log.append(f"[step-limit] {error}")
    log.append(check_quarantine())
    return log


def check_quarantine() -> str:
    """Feed a deliberately bad string (not model output) to the handoff validator."""
    from handoff import parse_review
    raw = "Looks fine to me!"
    try:
        parse_review(raw)
    except ValueError as error:
        llm.trace("quarantine", label="injected-bad-input", reason=str(error), raw=raw)
        return f"[validation] quarantined injected bad input: {error}"
    return "[validation] ERROR: bad input was accepted"
