"""Web dashboard for the role prompting project. Run: GEMINI_API_KEY=... python app.py"""
import json
import os
import pathlib
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from typing import Any

os.environ.setdefault("MAX_ATTEMPTS", "2")
os.environ.setdefault("TIMEOUT_S", "40")

import llm
from agent import Agent
from delta import PERSONAS, compare
from failure import investigate
from handoff import run_handoff
from roles import RoleError, get_role

ROOT = pathlib.Path(__file__).parent
llm.TRACES = pathlib.Path(os.getenv("DATA_DIR") or ROOT) / "traces"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MODELS = [os.getenv("MODEL") or "gemini-3.5-flash-lite",
          os.getenv("FALLBACK_MODEL") or "gemini-3.8-flash"]
MAX_PROMPT, WINDOW_S, MAX_RUNS = 1000, 600, 30
_runs: list[float] = []
_lock = threading.Lock()


class FallbackClient:
    """Try the main model, then the fallback, and remember which one answered."""

    def __init__(self, inner: Any) -> None:
        self.inner, self.used = inner, ""
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kwargs: Any) -> Any:
        for index, model in enumerate(MODELS):
            try:
                response = self.inner.chat.completions.create(**{**kwargs, "model": model})
                self.used = model
                return response
            except Exception as error:
                llm.trace("model_error", model=model, error=type(error).__name__)
                if index == len(MODELS) - 1:
                    raise


def allowed() -> bool:
    """Protect the API quota on a public URL."""
    with _lock:
        now = time.time()
        _runs[:] = [t for t in _runs if now - t < WINDOW_S]
        if len(_runs) >= MAX_RUNS:
            return False
        _runs.append(now)
        return True


def safe_logs() -> list[dict]:
    """Recent events without prompts or replies, because the dashboard is public."""
    path = llm.TRACES / "trace.jsonl"
    if not path.exists():
        return []
    keep = ("ts", "event", "label", "model", "error", "attempt", "latency_s")
    lines = path.read_text(encoding="utf-8").splitlines()[-40:]
    return [{k: v for k, v in json.loads(line).items() if k in keep} for line in reversed(lines)]


def handle(action: str, body: dict, client: Any) -> dict:
    steps = llm.Steps(limit=12)
    prompt = str(body.get("prompt", "")).strip()
    if action != "failure" and not 0 < len(prompt) <= MAX_PROMPT:
        raise ValueError(f"prompt must be 1 to {MAX_PROMPT} characters")
    if action == "run":
        role = str(body.get("role", ""))
        if role not in PERSONAS:
            raise ValueError("role must be teacher, auditor or planner")
        return {"reply": Agent(get_role(role), client, steps).ask(prompt), "validated": True}
    if action == "compare":
        terms = json.loads((ROOT / "config" / "eval.json").read_text())["jargon"]
        return {"roles": compare(prompt, terms, client, steps)}
    if action == "handoff":
        return run_handoff(prompt, client, steps)
    probes = json.loads((ROOT / "config" / "eval.json").read_text())["probes"]
    index = int(body.get("probe", 0))
    if not 0 <= index < len(probes):
        raise ValueError("unknown probe")
    return investigate([probes[index]], client, steps)


class Handler(BaseHTTPRequestHandler):
    def send(self, status: int, data: Any, kind: str = "application/json") -> None:
        payload = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        if self.path.split("?")[0] == "/":
            self.send(200, (ROOT / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/health":
            self.send(200, {"ok": True, "key_configured": bool(os.getenv("GEMINI_API_KEY")),
                            "models": MODELS})
        elif self.path == "/api/logs":
            self.send(200, safe_logs())
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self) -> None:
        action = self.path.removeprefix("/api/")
        if action not in ("run", "compare", "handoff", "failure"):
            return self.send(404, {"error": "not found"})
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= 8000:
                raise ValueError("request body is empty or too large")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("body must be a JSON object")
            key = os.getenv("GEMINI_API_KEY")
            if not key:
                return self.send(503, {"error": "GEMINI_API_KEY is not set on the server"})
            if not allowed():
                return self.send(429, {"error": "too many runs, try again in a few minutes"})
            client = FallbackClient(llm.make_client(base_url=BASE_URL, api_key=key))
            result = handle(action, body, client)
            self.send(200, {**result, "model": client.used})
        except (ValueError, RoleError, llm.BudgetExceeded) as error:
            self.send(400, {"error": str(error)})
        except llm.InvalidOutput as error:
            self.send(422, {"error": f"Quarantined: {error}"})
        except Exception as error:
            llm.trace("request_failed", label=action, error=type(error).__name__)
            self.send(502, {"error": f"Model call failed: {type(error).__name__}"})


if __name__ == "__main__":
    port = int(os.getenv("PORT") or 8000)
    print(f"listening on 0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
