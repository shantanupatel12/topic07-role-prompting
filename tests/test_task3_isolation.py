import llm
from agent import Agent
from roles import get_role


def test_history_never_reaches_the_other_agent(fake):
    client, steps = fake(), llm.Steps()
    first = Agent(get_role("researcher"), client, steps)
    second = Agent(get_role("reviewer"), client, steps)
    first.ask("secret ZEBRA")
    second.ask("hello")
    assert "ZEBRA" not in str(client.seen[-1])
    assert "ZEBRA" not in str(second.history)


def test_outside_edit_cannot_change_memory(fake):
    agent = Agent(get_role("teacher"), fake(), llm.Steps())
    agent.ask("hi")
    agent.history[0]["content"] = "injected"
    assert agent.history[0]["content"] == "hi"
