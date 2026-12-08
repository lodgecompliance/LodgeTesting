# Backend / DB read-only check example

Use this when an AC's source of truth is a database record, for example "exactly one email was queued to the test inbox". It's the mechanical way to answer questions like "how many emails were sent?" without access to anyone's mailbox.

- `adapter.yaml`: points at a **read replica** with a SELECT-only role
- `queries.example.yaml`: queries that are always filtered to test fixtures
- `db_readonly_check.py`: runs them against SQLite (read-only URI + `PRAGMA query_only`) with a SELECT-only statement guard and a forbidden-identifier stop, and writes `<CASE>_<AC>_<name>_query.json` evidence

## Postgres / MySQL
Use the same guard function with your driver, and add a database-enforced read-only layer:
```sql
-- Postgres: dedicated role + read-only session
CREATE ROLE oe_readonly LOGIN PASSWORD '...';   -- password goes in the vault, not here
GRANT SELECT ON bookings, email_outbox TO oe_readonly;
ALTER ROLE oe_readonly SET default_transaction_read_only = on;
```
```sql
-- MySQL
GRANT SELECT ON acme.* TO 'oe_readonly'@'%';
SET SESSION TRANSACTION READ ONLY;
```
Point it at a replica, never the primary.
