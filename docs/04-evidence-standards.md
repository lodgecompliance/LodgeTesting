# Evidence standards

Evidence is what lets someone who wasn't there grade the run. If the Verifier can't grade a criterion from `EVID/` alone, it's indeterminate.

## Rules

1. **Raw only in `EVID/`.** Screenshots, request/response pairs, rendered DOM, network logs, scanner output, exported emails, and DB query results. **No verdicts, no "PASS" labels, and no conclusions** in file names or contents.
2. **Named for traceability:** `<CASE-ID>[_<ACnn>][_<qualifier>]_<what>_<nn>.<ext>`
   - `FUN-008_retest_queue_row_01.png`
   - `FUN-016_AC02_public_page_fullpage.png`
   - `API-003_AC01_get_booking_response.json`
   - Avoid words like `pass`, `fail`, `ok`, `broken` and `bug` in names (`validate.py` warns on them).
3. **Manifest.** `EVID/manifest.json` (see `schemas/evidence-manifest.schema.json`) lists every file with its case and criterion IDs, a capture timestamp with UTC offset, the actor or account role, the tool, a SHA-256 hash, and redaction notes. `tools/capture_spa.py` and `tools/manifest.py` keep it updated, and `tools/validate.py` checks the hashes.
4. **Strongest source of truth, proportionate evidence.** Use the one the AC names: UI state, API response, DB record, log or scanner output. Prefer a **system-generated record** (an API response, a DB query result, a log line): it is exact, searchable and easy to redact. A screenshot of a JSON response is weaker than the JSON. Take a screenshot when **the visual itself is the source of truth** (layout, rendering, what a customer actually sees), not as a default.
5. **Capture after the action completes.** Wait for network idle or the success toast, and screenshot the result, not the spinner.
6. **Context in the frame.** Where possible, show the URL bar or page title, the signed-in account (redacted if needed), and a timestamp.

## Single-page apps (SPAs)

"Save page as HTML" on an SPA captures the empty app shell (`<div id="root"></div>`) and proves nothing. For every page an AC depends on, use a **fresh headless browser context** (no cookies, like a logged-out customer or an incognito window) or an explicit test-account storage state, and capture:

| Artifact | Why |
|---|---|
| Full-page screenshot | What a human sees, below the fold included |
| Rendered DOM (`page.content()` after load) | Text the grader can search, including hidden or offscreen elements |
| Network log (JSON) | Which API calls happened and their status codes. **Cookies, `Authorization`, `Set-Cookie`, API keys and token query parameters are redacted.** |
| String hit counts | `expect` and `forbid` strings with their counts in the DOM, for example `"Manage booking": 1`, `"$49.00": 0` |

`tools/capture_spa.py` does all four in one command and adds them to the manifest.

> Grep counts are *observations*, not verdicts. The Verifier still decides whether a count meets the AC.

## Redaction

- **Always redact:** passwords, OTP/2FA codes, session cookies, bearer tokens, API keys, payment details (even test cards beyond the last 4 digits), and personal data of anyone who isn't a designated test persona.
- **Images:** use `tools/redact_image.py` to draw solid boxes. Don't blur, because blur can be reversed. If the coordinates come from a scaled preview, pass `--scale-from WxH`.
- **Text:** `capture_spa.py` redacts sensitive headers and query parameters. For other text evidence, replace values with `[REDACTED]`.
- Note every redaction in the manifest's `redactions` field. Don't redact the thing being graded. If you must, the criterion becomes indeterminate.
- Whether internal-only evidence may keep test-persona names and addresses is a **human ruling**. Record it in `verifier_rules`.

## Evidence from humans
Sometimes only the human has the evidence, such as a screenshot of a mailbox the agent can't access. The Tester:
1. copies it into `EVID/` with `source: human` in the manifest
2. redacts codes and secrets in it before saving
3. never repeats any code it contains in messages, logs or reports

## Retention
Follow the config's `storage.retention_days`. Evidence from real environments can contain sensitive UI, so never commit it to a public repository.
