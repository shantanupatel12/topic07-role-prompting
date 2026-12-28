# Topic 7: Create and Validate Role Prompting

Teacher, auditor and planner personas, plus researcher and reviewer for the handoff, defined in config, with measured behaviour
differences, isolated histories, a structured handoff and a persona failure log.

## Setup (Windows PowerShell, Python 3.10+)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:OPENAI_API_KEY="<your key>"
$env:OPENAI_BASE_URL="https://api.groq.com/openai/v1"
$env:MODEL="openai/gpt-oss-120b"
$env:REQUEST_DELAY="3"
```
macOS/Linux: `source .venv/bin/activate` and `export NAME="value"`.
For OpenAI, set only `OPENAI_API_KEY`.

## Run
| Task | Command | Output | Needs key |
|---|---|---|---|
| 1 Persona registry | `python run.py registry` | `traces/registry.json` | no |
| 2 Behaviour delta | `python run.py delta` | `traces/delta.json`, `evidence/delta_table.md` | yes |
| 3 Role isolation | `python run.py isolation` | `traces/isolation.json` | yes |
| 4 Role handoff | `python run.py handoff` | `traces/handoff.json` | yes |
| 5 Failure log | `python run.py failure` | `traces/failure.json`, `evidence/failure_log.md` | yes |
| Guardrails | `python run.py guardrails` | `traces/guardrails.json` | no |
| Everything | `python run.py all` | all of the above | yes |
| Tests | `pytest -q` | terminal | no |

Every model call, retry, rejection and handoff is appended to `traces/trace.jsonl`.

## Web dashboard
`app.py` serves `static/index.html` on `PORT`. Set `GEMINI_API_KEY` on the server, then run `python app.py`.
It offers Teacher, Auditor and Planner, comparison, handoff, the persona failure test and a log view.

## Structure
`config/` roles and evaluation data, `roles.py` registry, `llm.py` guardrails, `agent.py` isolated
history, `delta.py`, `handoff.py`, `failure.py`, `preflight.py`, `run.py`, `tests/`, `traces/`,
`evidence/`.

## Evidence status
Included from real runs without a model: test output, registry output, guardrail log (a real
client timing out against a local server that never answers, plus deliberately injected bad input)
and the secret scan. **Live results for tasks 2 to 5 are not included yet.** Run
`python run.py all` with your key, then commit `traces/` and `evidence/`.

## Guardrails
Step limit (`MAX_STEPS`), per-call timeout (`TIMEOUT_S`), exponential backoff with capped attempts,
token budget (`TOKEN_BUDGET`, estimated at 4 characters per token), validation with quarantine and
one corrective retry, keys from environment variables only.

Secret scan: `git grep -nE "(sk|gsk)[-_][A-Za-z0-9]{20,}"` should print nothing.

## Test output
Tests use a fake client, except the timeout test which uses the real client against a local server.
```
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0 -- /tmp/v7b/bin/python
rootdir: /home/claude/topic07-role-prompting
plugins: anyio-4.16.0
collecting ... collected 17 items

tests/test_cli_reports.py::test_failure_log_states_when_nothing_degraded PASSED [  5%]
tests/test_guardrails.py::test_retry_backs_off_and_is_capped PASSED      [ 11%]
tests/test_guardrails.py::test_non_transient_error_is_not_retried PASSED [ 17%]
tests/test_guardrails.py::test_budget_blocks_the_call PASSED             [ 23%]
tests/test_guardrails.py::test_step_limit PASSED                         [ 29%]
tests/test_guardrails.py::test_real_client_times_out_against_silent_server PASSED [ 35%]
tests/test_task1_registry.py::test_three_complete_roles PASSED           [ 41%]
tests/test_task1_registry.py::test_broken_config_fails PASSED            [ 47%]
tests/test_task2_delta.py::test_delta_measures_each_role PASSED          [ 52%]
tests/test_task2_delta.py::test_partial_words_are_not_jargon PASSED      [ 58%]
tests/test_task2_delta.py::test_reading_grade_rises_with_complexity PASSED [ 64%]
tests/test_task3_isolation.py::test_history_never_reaches_the_other_agent PASSED [ 70%]
tests/test_task3_isolation.py::test_outside_edit_cannot_change_memory PASSED [ 76%]
tests/test_task4_handoff.py::test_structured_handoff_reaches_reviewer PASSED [ 82%]
tests/test_task4_handoff.py::test_unstructured_reply_is_quarantined PASSED [ 88%]
tests/test_task5_failure.py::test_degradation_and_mitigation_are_recorded PASSED [ 94%]
tests/test_task5_failure.py::test_no_degradation_is_not_invented PASSED  [100%]

============================== 17 passed in 8.37s ==============================
```

## Reflection
Role prompting is only useful if its effect can be checked, so each persona is data rather than a
string hidden in code. The registry holds an objective, tone, hard constraints and a word limit for
each role, and refuses to load when a field is missing. The word limit is also enforced on the
reply, which turns one constraint from a request into a guarantee. The other constraints are
instructions that the model may or may not follow.

Behaviour is compared on one task using word count, Flesch-Kincaid grade and jargon density. The
syllable count is an estimate from vowel groups, chosen to avoid a dictionary download, so grades
are comparable between roles but will differ slightly from other tools. The jargon list is small
and specific to the login security task.

Isolation comes from design: every agent owns a private history, sends only that history, and
returns copies to callers. The live check plants a random code name in one agent and inspects the
other agent's messages and reply. The handoff is a typed object with findings and uncertainties,
and both sides must return valid JSON before anything moves on.

The failure study asks the same factual questions with no persona, with the teacher persona and
with a mitigated teacher. The teacher forbids technical terms and codes, which I expect to hide
exact answers. The mitigation keeps exact names and then explains them. This is a hypothesis until
a live run records it, and the log says so if no degradation appears. Substring checks are crude
and four probes are a small sample. Next steps would be more probes, repeated runs, a judge model
for tone, and real token counting. Because every call is traced with its full messages and raw reply, any surprising result can be inspected and reproduced.
