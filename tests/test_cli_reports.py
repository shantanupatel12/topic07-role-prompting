import run


def test_failure_log_states_when_nothing_degraded():
    result = {"total": 1, "correct": {"persona": 1}, "degraded_cases": 0, "cases": []}
    assert "No degradation was observed" in run.failure_log(result)
