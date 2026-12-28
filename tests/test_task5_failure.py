import llm
from failure import investigate

PROBES = [{"question": "Which code?", "facts": ["429"]}]


def test_degradation_and_mitigation_are_recorded(fake):
    def reply(messages):
        system = messages[0]["content"]
        return "A busy shop." if "Never use technical terms" in system else "It is 429."

    result = investigate(PROBES, fake(reply), llm.Steps())
    assert result["degraded_cases"] == 1
    assert result["correct"] == {"baseline": 1, "persona": 0, "mitigated": 1}


def test_no_degradation_is_not_invented(fake):
    assert investigate(PROBES, fake("429"), llm.Steps())["degraded_cases"] == 0
