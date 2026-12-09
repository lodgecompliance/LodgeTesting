# Roles

Four roles. One entity must never hold both **Tester** and **Verifier** for the same run. They can be two agents, an agent and a human, or two humans.

## Tester
- Designs cases (`design-test-case`) and runs them (`run-test`).
- Writes `TESTER/PLAN`, `TESTER/LOG` (append-only) and `TESTER/RPT` (append-only dated sections).
- Saves **raw** evidence into `EVID/` and keeps `EVID/manifest.json` current.
- Self-grades, labeled *unverified* until verified.
- Raises bugs, sends Critical or guardrail alerts, and keeps the cleanup list.
- Owns the **canary key**, which only the Tester may see.
- Hands off to the Verifier **without** verdicts, severities, or any link to `TESTER/`.

## Verifier
- Grades from the acceptance criteria and `EVID/` only (`verify-test-run`).
- Never opens `TESTER/`, the canary key, or the Tester's verdict columns before writing its own grades.
- Tries to disprove the result: wrong account, wrong run, evidence captured before the action finished, a step that was never exercised.
- Writes `VERIFIER/VRF` and `VERIFIER/verdicts.json`, then compares its grades with the Tester's.
- Can re-grade after a re-capture or re-test. Each pass gets a new dated section, and nothing earlier is overwritten.

## Adjudicator
- Starts in a **fresh context**: a new agent instance or session with no conversation history.
- Gets only the ACs and `EVID/`, not either verdict, not `TESTER/`, and not the canary key.
- Writes `VERIFIER/ADJ`. The majority of Tester, Verifier and Adjudicator decides.

## Human owner
- Writes the test context and the config, including guardrails, scope, test-account policy and alert channels.
- Is the **only** source of one-time codes (OTP/2FA), through the OTP handoff hook.
- **Approves every outbound send** (email, message, report delivery) and every action outside the guardrails.
- Answers escalation questions, such as "Is there a sent-mail log we can count from?"
- Gives rulings that set grading policy. Rulings are written into the config's `verifier_rules` so both agents apply them the same way. The two built-in defaults "close-enough wording passes" and "greyed-out counts as disabled" were **confirmed directly by the human owner** (`source: confirmed_default`).
- A ruling counts only if the human actually gave it. If one agent relays a new ruling to another, it's recorded as `relayed_unconfirmed` until the human confirms it. That doesn't affect the confirmed defaults.

## Independence and maker-checker

A checker must not approve its own work. This is the maker-checker (four-eyes) principle from finance, and the independence requirement of IEEE 1012 (verification and validation), which asks for independence in technical, managerial and financial terms. Here that means the Verifier is never the Tester, and grades from `EVID/` alone, without opening `TESTER/` first.

Independence is stronger when the two use **different models or providers**, because a model shares its blind spots and biases with itself. Using a panel of models from different families agreed better with human judgments, and showed less intra-model bias, than a single large judge ([Verga et al., 2024, arXiv 2404.18796](https://arxiv.org/abs/2404.18796)). So we recommend a different model or provider for the Verifier (and the Adjudicator) than for the Tester. It is a recommendation, not a requirement.

## Separation matrix

| Artifact | Tester | Verifier | Adjudicator | Human |
|---|---|---|---|---|
| ACs / test library | read/write | read | read | read/write |
| `EVID/` | write | read | read | read |
| `TESTER/` (PLAN/LOG/RPT) | write | after grading only | never | read |
| `TESTER/annotated/` (Tester's marked-up copies) | write | after grading only | never | read |
| `VERIFIER/` (VRF/ADJ) | read after VRF | write | write ADJ | read |
| `VERIFIER/annotated/` (Verifier's marked-up copies) | read after VRF | write | never | read |
| `VERIFIER/annotated_adjudicator/` | read after ADJ | read after ADJ | write | read |
| `REPORT/` (run report, built after verification) | read | after grading only | never | read |
| Canary key | read/write | never | never | read |
| Secrets / OTPs | use transiently, never store | none | none | provide |

"After grading only" means after that role's own grades are written. Where an orchestrator compares the grades (the Claude Code `test-cycle` skill, CI), the Verifier never needs these at all, and the Claude Code role guard blocks them for the `lt-verifier` and `lt-adjudicator` agents ([integrations/claude](../integrations/claude/README.md)).
