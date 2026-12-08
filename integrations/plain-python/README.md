# Plain Python (any LLM provider)

`oe_loop.py` contains the parts of the method that should be **code, not judgment**:

| Function | What |
|---|---|
| `system_prompt(role, config_text)` | shared method + role skill + config |
| `verifier_packet(run_dir, cases_dir, steps=None)` | ACs + manifest + text evidence. **Excludes `TESTER/` by construction** |
| `decide(t, v, a)` | agree, needs_adjudication, adjudicated (majority), or a three-way split → indeterminate |
| `compare_steps(run_dir)` | per-step comparison of `TESTER/run.json` with the latest `VERIFIER/verdicts*.json` |
| `run_loop(...)` | one verification round with injected `verifier_llm` and `adjudicator_llm` callables |

```bash
python integrations/plain-python/oe_loop.py packet --run examples/acme-bookings/runs/ACME-RUN-20261208-01-O --cases examples/acme-bookings/cases
python integrations/plain-python/oe_loop.py decide --run examples/acme-bookings/runs/ACME-RUN-20261208-01-O
```

## Wiring an LLM

```python
from pathlib import Path
from oe_loop import run_loop

def make_llm(model):
    def llm(system: str, user: str) -> str:
        # Call your provider here: one fresh request per call, no shared history.
        # Ask for JSON that matches schemas/verdict.schema.json (use the provider's JSON mode if it has one).
        ...
    return llm

result = run_loop(Path("runs/OE-RUN-20270102-01-O"), Path("cases"), Path("oe.config.yaml"),
                  verifier_llm=make_llm("model-a"), adjudicator_llm=make_llm("model-b"))
```

Independence: use a **different model or provider** for the Verifier and Adjudicator than for the Tester, so they don't share blind spots (see [Independence in docs/02](../../docs/02-roles.md#independence-and-maker-checker)).

## Tester side
The Tester is an agent loop with tools: browser (Playwright), `capture_spa.py`, `api_check.py`, `db_readonly_check.py`, `redact_image.py` and `manifest.py`, plus the adapter's guardrail hooks. Write tool functions that call the adapter first:

```python
def tool_send_confirmation(booking_id, recipient):
    if not adapter.approve_send(recipient, f"Confirmation for {booking_id}"):
        return "Human did not approve. Mark the step indeterminate (needs_human_input)."
    ...
```
