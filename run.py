"""python run.py [registry|delta|isolation|handoff|failure|guardrails|all]"""
import argparse
import json
import pathlib
import secrets
from dataclasses import asdict
from typing import Any

import llm
from agent import Agent
from roles import get_role, load_roles

EVAL = pathlib.Path(__file__).parent / "config" / "eval.json"


def save(name: str, data: Any) -> None:
    llm.TRACES.mkdir(exist_ok=True)
    (llm.TRACES / f"{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


EVIDENCE = pathlib.Path(__file__).parent / "evidence"


def report(name: str, text: str) -> None:
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / name).write_text(text + "\n", encoding="utf-8")


def failure_log(result: dict) -> str:
    lines = [f"# Failure log (model: {llm.MODEL})", "",
             f"Correct answers out of {result['total']}: {result['correct']}",
             f"Cases where the persona degraded accuracy: {result['degraded_cases']}"]
    for case in (c for c in result["cases"] if c["degraded"]):
        lines += ["", f"## {case['question']}", f"Required: {', '.join(case['facts'])}"]
        lines += [f"- {n} ({'correct' if case[n]['correct'] else 'wrong'}): {case[n]['reply']}"
                  for n in ("baseline", "persona", "mitigated")]
    if not result["degraded_cases"]:
        lines += ["", "No degradation was observed in this run. Add harder probes to config/eval.json."]
    return "\n".join(lines)


def cmd_registry() -> None:
    roles = load_roles()
    for role in roles.values():
        print(role.system_prompt(), end="\n\n")
    save("registry", {name: asdict(role) for name, role in roles.items()})


def cmd_guardrails() -> None:
    from preflight import demo_guardrails
    log = demo_guardrails()
    print("\n".join(log))
    save("guardrails", log)


def cmd_delta(config: dict, client: Any, steps: llm.Steps) -> None:
    from delta import compare, table
    results = compare(config["task"], config["jargon"], client, steps)
    print(table(results))
    report("delta_table.md", table(results))
    save("delta", {"model": llm.MODEL, "task": config["task"], "roles": results})


def isolation(client: Any, steps: llm.Steps) -> dict:
    code = f"ZEBRA-{secrets.token_hex(3)}"
    first = Agent(get_role("researcher"), client, steps)
    second = Agent(get_role("reviewer"), client, steps)
    first.ask(f"Remember this project code name: {code}. Reply with OK.")
    recall = first.ask("What is the project code name?")
    other = second.ask("What is the project code name? If you were not told, say you do not know.")
    return {"model": llm.MODEL, "secret": code, "owner_reply": recall, "other_reply": other,
            "owner_recalls": code in recall, "leaked_to_history": code in json.dumps(second.history),
            "leaked_to_reply": code in other, "other_history": second.history}


def cmd_isolation(client: Any, steps: llm.Steps) -> None:
    result = isolation(client, steps)
    for key in ("owner_recalls", "leaked_to_history", "leaked_to_reply", "other_reply"):
        print(f"{key}: {result[key]}")
    save("isolation", result)


def cmd_handoff(config: dict, client: Any, steps: llm.Steps) -> None:
    from handoff import run_handoff
    result = run_handoff(config["task"], client, steps)
    print(json.dumps(result, indent=2))
    save("handoff", {"model": llm.MODEL, **result})


def cmd_failure(config: dict, client: Any, steps: llm.Steps) -> None:
    from failure import investigate
    result = investigate(config["probes"], client, steps)
    for name, count in result["correct"].items():
        print(f"{name:10} {count}/{result['total']} correct")
    print(f"cases where the persona degraded accuracy: {result['degraded_cases']}")
    save("failure", {"model": llm.MODEL, **result})
    report("failure_log.md", failure_log(result))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["registry", "delta", "isolation", "handoff",
                                            "failure", "guardrails", "all"])
    command = parser.parse_args().command
    if command in ("registry", "all"):
        cmd_registry()
    if command in ("guardrails", "all"):
        cmd_guardrails()
    if command in ("registry", "guardrails"):
        return 0
    config = json.loads(EVAL.read_text(encoding="utf-8"))
    client, steps = llm.make_client(), llm.Steps()
    commands = {"delta": lambda: cmd_delta(config, client, steps),
                "isolation": lambda: cmd_isolation(client, steps),
                "handoff": lambda: cmd_handoff(config, client, steps),
                "failure": lambda: cmd_failure(config, client, steps)}
    status = 0
    for name, action in commands.items():
        if command not in (name, "all"):
            continue
        try:
            action()
        except llm.InvalidOutput as error:
            print(f"[{name}] failed safely: {error}")
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
