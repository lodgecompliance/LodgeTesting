# Web adapter (Playwright)

- `adapter.yaml`: declarative rules for a fictional SPA
- `acme_web_adapter.py`: a subclass of the reference `AppAdapter` showing login with an OTP handoff, fixture tracking, a sandbox proof gate and a send approval gate

Evidence for SPA pages should come from `tools/capture_spa.py`, which uses a fresh context by default (like a logged-out customer). For a signed-in capture, save a test account's storage state after `login()` and pass `--storage-state`:

```python
context.storage_state(path="customer_test.storage-state.json")   # gitignored; contains session cookies
```
Delete the storage-state file at the end of the run. It's a live session.
