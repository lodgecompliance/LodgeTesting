# OpenAI Agents SDK

```python
from pathlib import Path
from pydantic import BaseModel
from agents import Agent, Runner, function_tool
import sys; sys.path.insert(0, "integrations/plain-python")
from oe_loop import system_prompt, verifier_packet, compare_steps

CFG = Path("oe.config.yaml").read_text()

class Grade(BaseModel):
    criterion_id: str
    step: int
    verdict: str            # pass | fail | indeterminate
    reason: str | None = None
    evidence: list[str]
    notes: str | None = None

class VerdictPass(BaseModel):
    run_id: str
    grader_role: str
    grader: str
    pass_label: str
    graded_at: str
    blind: bool
    grades: list[Grade]

@function_tool
def capture_page(url: str, prefix: str, expect: list[str], forbid: list[str]) -> str:
    """Run tools/capture_spa.py into the current run's EVID/ and return the grep summary."""
    ...

tester = Agent(name="Tester", instructions=system_prompt("tester", CFG), tools=[capture_page])
verifier = Agent(name="Verifier", instructions=system_prompt("verifier", CFG), output_type=VerdictPass)
# No handoffs between them: a handoff would carry conversation history into the Verifier.

run_dir = Path("runs/OE-RUN-20270102-01-O")
Runner.run_sync(tester, f"Execute {run_dir.name} per the PLAN.")
v = Runner.run_sync(verifier, verifier_packet(run_dir, Path("cases"))).final_output
(run_dir / "VERIFIER" / "verdicts_v1.json").write_text(v.model_dump_json(indent=2))

splits = [r["step"] for r in compare_steps(run_dir) if r["decision_path"] == "needs_adjudication"]
if splits:
    adjudicator = Agent(name="Adjudicator", instructions=system_prompt("adjudicator", CFG), output_type=VerdictPass)
    a = Runner.run_sync(adjudicator, verifier_packet(run_dir, Path("cases"), splits)).final_output
    (run_dir / "VERIFIER" / "verdicts_adjudicator.json").write_text(a.model_dump_json(indent=2))
```

**Don't use handoffs** from Tester to Verifier. Handoffs pass the conversation along, which breaks blindness. Use separate `Runner.run` calls with a constructed packet. Turn off tracing or redact it for tool calls that handle OTPs.
