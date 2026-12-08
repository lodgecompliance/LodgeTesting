# CrewAI

```python
from pathlib import Path
from crewai import Agent, Task, Crew, Process
import sys; sys.path.insert(0, "integrations/plain-python")
from oe_loop import system_prompt, verifier_packet

CFG = Path("oe.config.yaml").read_text()
run_dir = Path("runs/OE-RUN-20270102-01-O")

tester = Agent(role="Tester", goal="Execute the run per PLAN and capture raw evidence",
               backstory=system_prompt("tester", CFG), tools=[...], allow_delegation=False)
verifier = Agent(role="Verifier", goal="Grade blind from ACs and EVID only",
                 backstory=system_prompt("verifier", CFG), tools=[], allow_delegation=False, memory=False)

execute = Task(description=f"Execute {run_dir.name}.", expected_output="EVID/ populated, TESTER/run.json filled", agent=tester)
Crew(agents=[tester], tasks=[execute], process=Process.sequential).kickoff()

# Separate crew so no task context or memory leaks from the Tester:
grade = Task(description=verifier_packet(run_dir, Path("cases")),
             expected_output="JSON matching schemas/verdict.schema.json", agent=verifier)
result = Crew(agents=[verifier], tasks=[grade], process=Process.sequential, memory=False).kickoff()
```

- **Don't** pass the Tester's task in the Verifier task's `context=[...]`, and **don't** share crew memory between them.
- Set `allow_delegation=False`, so the Verifier can't ask the Tester.
- For splits, kick off a *new* crew with a new Adjudicator agent and `verifier_packet(run_dir, cases, steps=splits)`.
