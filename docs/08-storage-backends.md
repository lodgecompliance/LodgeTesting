# Storage backends

The method needs four kinds of storage. Any backend works if it supports **folder-level access separation**, so the Verifier can be kept out of `TESTER/` and the canary key, and **append-friendly documents**.

| Need | What it holds |
|---|---|
| Test library | Cases + acceptance criteria (+ improvements, changelog) |
| Run folders | `EVID/`, `TESTER/` (with `annotated/`), `VERIFIER/` (with `annotated/` and `annotated_adjudicator/`), and `REPORT/` once verified, per run |
| Registers | Runs register, Bug register |
| Canary key | Known answers. **Only the Tester can access it.** |

Set it in `oe.config.yaml` → `storage.backend`.

## `local` / `git` (reference backend)
- The library is YAML files in `cases/`. Registers are CSV files in `registers/`, and runs are folders in `runs/`.
- All bundled tools work against this layout directly.
- Git gives you an append-only history for free. Use a **private** repository for real evidence, and keep the canary key in a separate private repo or secret store the Verifier can't read.
- Access separation: run the Verifier in a checkout or container that mounts only `cases/` and `runs/<id>/EVID` + `runs/<id>/VERIFIER`. `REPORT/` shows the Tester's grades, so treat it like `TESTER/`. The Adjudicator mounts `EVID/` plus an empty `VERIFIER/` for its own outputs (`ADJ.md`, `verdicts_adjudicator.json`, `annotated_adjudicator/`).

## `s3` (or any object store: GCS, Azure Blob, MinIO)
- Same layout as key prefixes: `s3://<bucket>/<project>/runs/<RUN_ID>/EVID/...`
- Separation through IAM: the Verifier role gets `GetObject` on `*/EVID/*` and `PutObject` on `*/VERIFIER/*` only, and is denied on `*/TESTER/*`, `*/REPORT/*` and `canary/*`.
- Turn on bucket versioning and Object Lock (governance mode) so EVID can't be changed afterwards.
- Registers: CSV objects, or a small database table.

## `gdrive` (Google Drive + Google Sheets)
- One shared folder per project with `Context/`, `Library` (a Sheet with tabs Cases, Acceptance Criteria, Runs, Improvements, Changelog), `Bug Register` (a Sheet), `Runs/<RUN_ID>/{EVID,TESTER,VERIFIER}`, and `Canary Key/`, which is shared with the Tester only.
- RPT, LOG, VRF and ADJ are Google Docs, using the same templates. Use **append-only** sections and keep version history on.
- Verifier-only columns in the Sheets can be protected ranges.
- Export Sheets tabs to CSV and run `validate.py` on them in CI.

## `notion`
- Databases: Cases, Acceptance Criteria, Runs, Bugs, Improvements. Each run is a page with child pages for TESTER, VERIFIER and EVID (files attached).
- Separation is weaker, because page permissions are inherited. Put TESTER pages in a teamspace the Verifier's integration can't read, and keep the canary key in a separate teamspace.
- Use database properties that match the CSV register headers so the data can be exported.

## Choosing
Start with `local`/`git`. Move to the backend your organization already uses for documents once the process works. The schemas and templates stay the same.
