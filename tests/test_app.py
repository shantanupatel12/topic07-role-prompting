import json

import app
import pytest


def test_run_uses_the_selected_role(fake):
    client = fake("Lock the account.")
    assert app.handle("run", {"role": "auditor", "prompt": "hi"}, client)["validated"]
    assert "You are the auditor" in client.seen[0][0]["content"]


@pytest.mark.parametrize("body", [{"role": "hacker", "prompt": "hi"}, {"role": "teacher", "prompt": ""}])
def test_bad_request_is_rejected(fake, body):
    with pytest.raises(ValueError):
        app.handle("run", body, fake())


def test_public_logs_hide_prompts(fake):
    app.handle("run", {"role": "teacher", "prompt": "private words"}, fake("ok"))
    assert "private words" not in json.dumps(app.safe_logs())
