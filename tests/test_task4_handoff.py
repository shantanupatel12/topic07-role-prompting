import json

import llm
import pytest
from handoff import run_handoff


def test_structured_handoff_reaches_reviewer(fake):
    def reply(messages):
        if "Review this handoff" in messages[-1]["content"]:
            return json.dumps({"verdict": "revise", "issues": ["add lockout"]})
        return json.dumps({"findings": ["limit attempts"], "uncertainties": []})

    client = fake(reply)
    result = run_handoff("task", client, llm.Steps())
    assert result["handoff"]["to_role"] == "reviewer"
    assert "limit attempts" in client.seen[-1][-1]["content"]


def test_unstructured_reply_is_quarantined(fake):
    with pytest.raises(llm.InvalidOutput):
        run_handoff("task", fake("not json"), llm.Steps())
    assert "quarantine" in (llm.TRACES / "trace.jsonl").read_text()
