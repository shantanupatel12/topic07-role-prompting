"""Behaviour delta: reading level, jargon density and length for each role on one task."""
import re
from typing import Any

import llm
from agent import Agent
from roles import load_roles


def jargon_count(text: str, terms: list[str]) -> int:
    lower = text.lower()
    return sum(len(re.findall(rf"(?<!\w){re.escape(t)}s?(?!\w)", lower)) for t in terms)


def syllables(word: str) -> int:
    """Estimate syllables as vowel groups, ignoring a silent final 'e'."""
    word = word.lower()
    count = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e") and not word.endswith(("le", "ee")) and count > 1:
        count -= 1
    return max(count, 1)


def reading_grade(text: str) -> float:
    """Flesch-Kincaid grade level using the syllable estimate above."""
    words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", text)
    if not words:
        return 0.0
    sentences = len([s for s in re.split(r"[.!?]+|\n+", text) if re.search("[A-Za-z]", s)])
    total = sum(syllables(w) for w in words)
    return round(0.39 * len(words) / max(sentences, 1) + 11.8 * total / len(words) - 15.59, 1)


def metrics(text: str, terms: list[str]) -> dict:
    words = len(text.split())
    hits = jargon_count(text, terms)
    return {"words": words, "grade": reading_grade(text),
            "jargon": hits, "jargon_per_100_words": round(100 * hits / words, 1) if words else 0.0}


PERSONAS = ("teacher", "auditor", "planner")


def compare(task: str, terms: list[str], client: Any, steps: llm.Steps) -> dict:
    results = {}
    roles = load_roles()
    for name, role in ((n, roles[n]) for n in PERSONAS):
        reply = Agent(role, client, steps).ask(task)
        results[name] = {**metrics(reply, terms), "reply": reply}
    return results


def table(results: dict) -> str:
    lines = ["| role | words | reading grade | jargon terms | jargon per 100 words |",
             "|---|---|---|---|---|"]
    lines += [f"| {n} | {r['words']} | {r['grade']} | {r['jargon']} | {r['jargon_per_100_words']} |"
              for n, r in results.items()]
    return "\n".join(lines)
