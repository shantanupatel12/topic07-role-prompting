"""Failure log: does a persona lose accuracy, and does the mitigation restore it?"""
from dataclasses import replace
from typing import Any

import llm
from agent import Agent
from roles import Role, get_role

MITIGATION = ("Accuracy comes first: keep every exact name, code and number the answer needs, "
              "then explain it simply. This overrides the rule about technical terms.")


def correct(reply: str, facts: list[str]) -> bool:
    return all(fact.lower() in reply.lower() for fact in facts)


def mitigate(role: Role) -> Role:
    kept = tuple(c for c in role.constraints if "technical terms" not in c)
    return replace(role, constraints=(*kept, MITIGATION))


def ask_variant(question: str, role: Role | None, client: Any, steps: llm.Steps) -> str:
    if role is not None:
        return Agent(role, client, steps).ask(question)

    def non_empty(raw: str) -> str:
        if not raw.strip():
            raise ValueError("empty reply")
        return raw.strip()

    messages = [{"role": "user", "content": question}]
    return llm.complete(messages, client, steps, "baseline", non_empty)


def investigate(probes: list[dict], client: Any, steps: llm.Steps) -> dict:
    teacher = get_role("teacher")
    variants = {"baseline": None, "persona": teacher, "mitigated": mitigate(teacher)}
    cases = []
    for probe in probes:
        row: dict = {"question": probe["question"], "facts": probe["facts"]}
        for name, role in variants.items():
            reply = ask_variant(probe["question"], role, client, steps)
            row[name] = {"correct": correct(reply, probe["facts"]), "reply": reply}
        row["degraded"] = row["baseline"]["correct"] and not row["persona"]["correct"]
        cases.append(row)
    score = {name: sum(c[name]["correct"] for c in cases) for name in variants}
    return {"total": len(cases), "correct": score,
            "degraded_cases": sum(c["degraded"] for c in cases), "cases": cases}
