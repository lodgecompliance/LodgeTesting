# LangGraph

Model the run as a graph whose **state keys are partitioned**. The Verifier and Adjudicator nodes read only `packet`, never `tester_*`.

```python
from typing import TypedDict, Optional
from pathlib import Path
from langgraph.graph import StateGraph, START, END
import sys; sys.path.insert(0, "integrations/plain-python")
from oe_loop import system_prompt, verifier_packet, compare_steps

class RunState(TypedDict, total=False):
    run_dir: str
    tester_done: bool            # Tester-only
    packet: str                  # what graders may see
    comparison: list
    splits: list

def tester(state: RunState) -> RunState:
    # agent loop with browser/API tools + adapter hooks; writes EVID/ and TESTER/
    return {"tester_done": True}

def build_packet(state: RunState) -> RunState:
    return {"packet": verifier_packet(Path(state["run_dir"]), Path("cases"))}

def verifier(state: RunState) -> RunState:
    # llm = your chat model; new message list each time (no shared memory)
    # verdict_json = llm.invoke([("system", system_prompt("verifier", CFG)), ("user", state["packet"])])
    # write VERIFIER/verdicts_v1.json
    comp = compare_steps(Path(state["run_dir"]))
    return {"comparison": comp, "splits": [c["step"] for c in comp if c["decision_path"] == "needs_adjudication"]}

def adjudicator(state: RunState) -> RunState:
    pkt = verifier_packet(Path(state["run_dir"]), Path("cases"), state["splits"])
    # fresh llm call with system_prompt("adjudicator", CFG) and pkt; write VERIFIER/verdicts_adjudicator.json
    return {"comparison": compare_steps(Path(state["run_dir"]))}

g = StateGraph(RunState)
g.add_node("tester", tester); g.add_node("packet", build_packet)
g.add_node("verifier", verifier); g.add_node("adjudicator", adjudicator)
g.add_edge(START, "tester"); g.add_edge("tester", "packet"); g.add_edge("packet", "verifier")
g.add_conditional_edges("verifier", lambda s: "adjudicator" if s.get("splits") else END)
g.add_edge("adjudicator", END)
app = g.compile()
app.invoke({"run_dir": "runs/OE-RUN-20270102-01-O"})
```

- **Human-in-the-loop:** use LangGraph's `interrupt()` inside the tool that requests an OTP or a send approval. The human resumes the graph with the value. Don't checkpoint the OTP value: fill it inside the tool and return only "filled".
- **Checkpointers persist state.** Keep secrets out of state entirely.
