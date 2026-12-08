# Bug severity and alerting

## Bug IDs
`<PREFIX>-BUG-NNNN`, which is `OE-BUG-0001` with the default prefix. IDs are sequential and never reused, and they live in the Bug register (`templates/registers/bugs.csv`). Each bug has a write-up (`templates/bug-report.md`).

## Severity

| Severity | Functional meaning | Security equivalent |
|---|---|---|
| **P1 – Critical** | Data loss, data exposure, money taken wrongly, core flow blocked for all users, a guardrail breach | CVSS v4.0 9.0–10.0 |
| **P2 – High** | Core flow broken for a segment, wrong content shown to customers, a workaround exists but is unacceptable | CVSS 7.0–8.9 |
| **P3 – Medium** | Non-core flow broken, misleading UI, wrong-but-harmless content (for example a mismatched video title) | CVSS 4.0–6.9 |
| **P4 – Low** | Cosmetic, copy, minor accessibility issue with a workaround | CVSS 0.1–3.9 |

For security findings, record a CVSS v4.0 score and vector. **Observation and hypothesis are separate fields.** Only the observation is backed by evidence.

## Alerting

Alerts are informational. They never hold up a run and are never an approval gate.

**Alert only for:**
1. **Critical** findings (P1 / CVSS ≥ 9.0)
2. **Guardrail events:** a stop condition fired, customer data was touched or exposed, a send went somewhere it shouldn't have, or a payment happened without sandbox proof

**Don't alert for** P2–P4, indeterminates, or routine run completion. Those go to the registers and the run report.

**Alert content** (minimal on purpose):
```
[OE ALERT] P1 | OE-BUG-0042 | Booking confirmation shows another tenant's data
Run: OE-RUN-20260115-01-O   Register: <link to bug register row>
```
No exploit details, payloads, repro steps, secrets or customer data. Channels come from config `alerts.channels`: a primary team channel with full one-line alerts, plus optional minimal channels, for example a developer channel that gets only the severity, ID and link. Any chat webhook, email list or pager works. The framework only defines the payload.
