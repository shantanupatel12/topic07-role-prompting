"""An agent owns its role and its history. Nothing is shared between instances."""
from typing import Any

import llm
from roles import Role

MAX_TURNS = 4


class Agent:
    def __init__(self, role: Role, client: Any, steps: llm.Steps) -> None:
        self.role, self._client, self._steps = role, client, steps
        self._history: list[dict] = []

    @property
    def history(self) -> list[dict]:
        """A copy, so callers cannot change the agent's memory."""
        return [dict(message) for message in self._history]

    def ask(self, text: str) -> str:
        user = {"role": "user", "content": text}
        recent = self._history[-2 * MAX_TURNS:]
        messages = [{"role": "system", "content": self.role.system_prompt()}, *recent, user]
        reply = llm.complete(messages, self._client, self._steps, self.role.name, self.role.check)
        self._history += [user, {"role": "assistant", "content": reply}]
        return reply
