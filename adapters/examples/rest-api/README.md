# REST API adapter example

- `adapter.yaml`: API-key auth from the env var `ACME_API_KEY`, in-scope hosts, and a sandbox proof
- `checks.example.yaml`: declarative checks mapped to `API-001` ACs
- `api_check.py`: runs the checks **read-only by default**, saves `<CASE>_<AC>_<name>_exchange.json` with the API key and other sensitive headers redacted, and updates `EVID/manifest.json`

Tested in `tools/tests/test_api_and_db_examples.py` against a local stub server.
