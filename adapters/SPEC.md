# App adapter specification (v1)

An **app adapter** is how any application plugs into the framework. It's a declarative `adapter.yaml` (schema: `schemas/adapter.schema.json`) plus, optionally, a code module that implements the hooks below. Agents read the YAML to know the rules. Tools and orchestration code call the hooks to *enforce* them.

```
oe.config.yaml ──app.adapter──► adapter.yaml ──(optional) module──► hooks
                                     │
     agents read rules ◄─────────────┘──────────► tools enforce rules
```

## 1. Required sections

| Section | Purpose | Must |
|---|---|---|
| `name`, `kind` | Identify the app. `kind`: `web`, `api`, `backend` or `mixed` | |
| `environments` | `base_url` (and `api_base_url`) plus `in_scope_hosts` for each environment | Every request goes to an in-scope host |
| `auth` | How **test accounts** sign in: `password`, `sso_test_tenant`, `api_key`, `oauth_client_credentials`, `magic_link`, `otp_email`, `session_state`, `none` | `credential_ref` names a vault path or env var, **never the secret** |
| `otp_handoff` | How a one-time code gets from the human to the app | `store: false`, always |
| `payments` | `sandbox: true` plus `sandbox_proof`: observable signals that the payment is in test mode | Abort if no proof is observed |
| `fixtures` | `create` and `cleanup` hooks for test data | Every created artifact is recorded on the cleanup list |
| `forbidden_data` | Identifiers and regex patterns for real data, plus tables that are read-only | Checked before state-changing actions and in evidence |
| `sends` | `requires_approval: true`, `allowed_recipient_patterns` | No send without human approval naming the recipient |

Optional: `capture` (defaults for `capture_spa.py`, such as `wait_for` selectors and `expect` strings shared by many cases).

## 2. Hooks (code interface)

The reference interface is `adapters/python/oe_adapter.py` (`AppAdapter`). Any language works if it provides the same operations:

| Hook | Signature (conceptual) | Contract |
|---|---|---|
| `base_url(env)` | → URL | From `environments` |
| `assert_in_scope(url)` | raises if the host isn't in scope | Call before every navigation or request |
| `assert_allowed_account(account_ref)` | raises unless it matches `test_accounts.allowed_patterns` or a human-approved exception | Call before signing in |
| `get_credential(role)` | → secret from the vault or env | Never log or return it to the LLM transcript. Hand it straight to the browser or HTTP client. |
| `request_otp(purpose)` | → code (transient) | Calls the **human** through the configured handoff. The code is used once and dropped. Never logged, stored, cached or echoed. |
| `assert_sandbox_payment(observed)` | raises unless a `sandbox_proof` signal is present | Call before submitting any payment |
| `approve_send(recipient, summary)` | → bool | Asks the human. `False` means don't send. Recipients outside `allowed_recipient_patterns` are refused outright. |
| `assert_no_forbidden(text)` | raises if a forbidden identifier or pattern is present | Call on records before state-changing actions |
| `create_fixture(kind, **params)` | → fixture ID | Records the fixture on the cleanup list immediately |
| `cleanup(fixture_id)` / `cleanup_all()` | → status | Updates the cleanup list (`removed` / `failed`) |

## 3. OTP handoff

Codes are the most sensitive thing an agent touches. The handoff must:

1. Ask the **human owner** through a channel they trust: a secure in-app form, a terminal prompt with hidden input (`getpass`), or a webhook to a human-operated form.
2. Return the code **only to the code that fills the input field**. In LLM systems, the tool that fills the field should fetch the code itself, so the code never goes into model context.
3. Never write the code to the LOG, RPT, run.json, memory, chat, commits or traces. Turn off request-body logging for the OTP request, or redact it (`capture_spa.py` redacts `code` and `otp` fields).
4. Black out the code if it appears in any screenshot (`tools/redact_image.py`).
5. Time out (`timeout_seconds`) and mark the step `indeterminate` (`needs_human_input`) if no code arrives.

`method: none` is allowed only for apps without OTP.

**Claude Code:** the LodgeTesting plugin's `human-hooks` MCP server implements this handoff. Its `request_otp` tool asks the human through the client dialog and returns only a handle; `oe_adapter.handoff_otp_provider(handle)` is the `otp_provider` that reads the code once, deletes it, refuses it after `LODGETESTING_OTP_TTL` seconds and times out to `needs_human_input`. See [integrations/claude](../integrations/claude/README.md#one-time-codes-and-send-approvals).

## 4. Sandbox payments

`payments.sandbox` must be `true`. The schema won't accept anything else. List concrete `sandbox_proof` signals, such as:
- a URL prefix of a test-mode checkout session (for example, a checkout URL containing `cs_test_`)
- a visible "Test mode" or "Sandbox" badge
- the publishable key prefix `pk_test_` in the page
- a documented test card number (the reference is stored as `test_card_ref`, not the number, if your org treats it as sensitive)

If none is observed, **stop**. That's a guardrail event.

## 5. Fixtures and fresh-fixture re-tests

Many flows *consume* state: a report can be sent only once, and a purchase changes the plan. The adapter's `fixtures.create` describes how to make a fresh, equivalent test record, so the Tester can re-run only the affected steps instead of marking them indeterminate forever. Fixture names should be recognizable, for example `OE-TEST <run id> <n>`, so humans and cleanup scripts can spot them.

## 6. Forbidden data

- `identifiers`: names, tenant IDs or record IDs of real customers. Any match means **stop**.
- `patterns`: regexes for live secrets or real PII formats.
- `read_only_tables`: for backend checks. These tables may be queried with `SELECT` but never written.

## 7. Examples

| Folder | Kind | Shows |
|---|---|---|
| [`examples/web-playwright`](examples/web-playwright) | web | Test-account login, OTP handoff via `getpass`, sandbox proof check, fixture tracking, SPA capture |
| [`examples/rest-api`](examples/rest-api) | api | Declarative HTTP checks → redacted request/response evidence + manifest |
| [`examples/backend-db-readonly`](examples/backend-db-readonly) | backend | Read-only DB connection, `SELECT`-only guard, result evidence |
