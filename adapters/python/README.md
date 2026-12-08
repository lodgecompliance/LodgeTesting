# Python reference adapter

`oe_adapter.py` has no dependencies beyond PyYAML. Subclass `AppAdapter` and implement `create_fixture` and `cleanup` for your app. The guardrail hooks are already implemented. Tests: `tools/tests/test_adapter.py`.
