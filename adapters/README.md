# Adapters

How any application plugs in. Start with [SPEC.md](SPEC.md), copy [adapter.template.yaml](adapter.template.yaml), and see the examples:

- [web-playwright](examples/web-playwright): browser apps and SPAs
- [rest-api](examples/rest-api): HTTP APIs, with redacted request/response evidence
- [backend-db-readonly](examples/backend-db-readonly): read-only database checks

The reference Python interface is in [python/oe_adapter.py](python/oe_adapter.py).
