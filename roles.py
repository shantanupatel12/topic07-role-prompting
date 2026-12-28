"""Persona registry: load and validate role definitions from config."""
import json
import pathlib
from dataclasses import dataclass

CONFIG = pathlib.Path(__file__).parent / "config" / "roles.json"


class RoleError(ValueError):
    """Unknown role or invalid role definition."""


@dataclass(frozen=True)
class Role:
    name: str
    objective: str
    tone: str
    constraints: tuple[str, ...]
    max_words: int

    def system_prompt(self) -> str:
        rules = "\n".join(f"- {rule}" for rule in (*self.constraints,
                                                   f"Use at most {self.max_words} words."))
        return (f"You are the {self.name}.\nObjective: {self.objective}\nTone: {self.tone}\n"
                f"Hard constraints:\n{rules}")

    def check(self, raw: str) -> str:
        text = raw.strip()
        if not text:
            raise ValueError("empty reply")
        if len(text.split()) > self.max_words:
            raise ValueError(f"over the {self.max_words}-word limit")
        return text


def load_roles(path: pathlib.Path = CONFIG) -> dict[str, Role]:
    data = json.loads(path.read_text(encoding="utf-8"))
    roles = {}
    for name, spec in data.items():
        try:
            role = Role(name, spec["objective"], spec["tone"], tuple(spec["constraints"]),
                        int(spec["max_words"]))
        except (KeyError, TypeError) as error:
            raise RoleError(f"role '{name}' is missing or has a bad field: {error}") from error
        if not (role.objective and role.tone and role.constraints and role.max_words > 0):
            raise RoleError(f"role '{name}' has an empty field")
        roles[name] = role
    if len(roles) < 3:
        raise RoleError("at least 3 roles are required")
    return roles


def get_role(name: str) -> Role:
    roles = load_roles()
    if name not in roles:
        raise RoleError(f"unknown role '{name}', choose from {sorted(roles)}")
    return roles[name]
