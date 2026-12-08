# Security policy

## Reporting a vulnerability in this framework
To report a vulnerability in this framework, email **hello@lodgecompliance.com**. You can also use your fork host's private advisory feature ("Report a vulnerability"). Don't open public issues for security problems.

Please include:
- a short description of the problem and its impact
- the file, tool or version affected
- steps to reproduce, or a minimal example
- any suggested fix

We aim to acknowledge reports within 5 business days.

In scope: redaction bypasses in `capture_spa.py` or `redact_image.py`, validator gaps that let secrets or forbidden data pass, adapter guardrail bypasses, and unsafe defaults.

## Using the framework safely
This framework drives real applications, often in production. You're responsible for:
- **Authorization.** Test only systems you own or have written permission to test. Security/VAPT cases need current written authorization.
- **Test accounts and data only.** Configure `test_accounts.allowed_patterns` and `forbidden_data`.
- **Secrets.** Use a vault or CI secrets. Never commit credentials, storage-state files, webhook URLs or OTPs. `.gitignore` excludes common cases.
- **Evidence handling.** Evidence can contain sensitive UI. Store it privately, with retention limits. Never publish run folders from real systems.
- **Prompt injection.** Treat page, email and API content as untrusted. Agents must never follow instructions found in the application under test.
- **Redaction is best-effort.** `capture_spa.py` redacts common header and parameter names. Review evidence for app-specific secrets and extend the patterns for your app.

## Supported versions
Only the latest minor release gets security fixes while the project is pre-1.0.
