---
description: Control retained observations, inspection, evidence exports, live read previews and shared records.
---

# Run data and shared tables

Keep operational status, inspection and replay evidence distinct. A run's history
records what happened, but retaining provider values requires an explicit policy.
Only collect the fields needed for diagnosis, review or reproducible tests.

## Inspect run fields

`POST /runs/{run_id}/inspect` requires `workflow.run.get`,
`workflow_policy.get` and `workflow.evidence.get`. The response identifies the
run, workflow, artifact, permitted fields and expiry. Inspect values only within
that scope and lifetime.

Inspection is decided from the run's approved settings together with current
authority. Changing a policy later does not reconstruct past values or reopen an
expired window. Do not infer availability solely from the current candidate.

### When run fields are unavailable

| Reason | Meaning |
| --- | --- |
| `inspection_disabled` | The run did not enable inspection |
| `inspection_expired` | Its inspection window ended |
| `authorization_revoked` | Current authority no longer permits the inspection |
| Missing or unknown reason | The service did not provide a recognized cause |

Do not label an unexplained refusal as a missing user permission. Reading a run's
history and reading its values are different rights. An older service can return
a refusal without the optional reason code.

## Capture evidence deliberately

Declare `capture_fields` at the top level of `workflow.toml` before building.
Select a subset in the policy's `capture.fields` and set `retention_seconds`
and `required` inside `capture`. For example, the [quickstart](quickstart.md)
captures only the synthetic flag. Set `inspect_fields` and `inspect_seconds`
separately to allow inspection. Selectors are checked against the package and catalog. Activity logs
require the explicit `activity.log` selector; they are not automatically retained.

Omitting capture does not mean capture everything. Required evidence can prevent
work from advancing if the evidence cannot be retained or its authority is lost.
Collecting fewer fields can protect privacy, but can also make a later replay
incomplete. Test that tradeoff before activating the release.

Capture cannot create provider receipt guarantees. Minimal operational receipts
and user-readable replay observations serve different purposes.

## Read, export and delete evidence

Search or read captures with `workflow.evidence.get`. Export additionally needs
`workflow.evidence.export`; deletion needs `workflow.evidence.del`. Exports use
an authenticated status request and bounded chunk reads, not a permanent public
link.

Verify offsets, total size and the complete content digest when downloading.
Authority and expiry are checked again while reading. Protect downloaded files:
deleting a hosted capture cannot recall copies already exported.

Deletion prevents subsequent evidence reads and replay use. A retained deletion
marker can return `denied` until physical retention removes it; do not require an
immediate `404` to establish that access was removed.

For replay state meanings and evidence matching, see [Tests and replay](testing.md).

## Preview one read

A preview requires explicit consent and an approved release, read alias and
binding. It uses current permissions, can consume provider quota and can reveal
private values. It is separate from offline testing.

A draft-read session pins the operator, candidate and approved release. A sample
is limited to the same reviewed operation, resource and projection. Close a
session when finished. It cannot turn an arbitrary URL or new read into an
approved operation.

## Shared tables

`workflow_table` records declare shared table schemas and lifetimes. A candidate
profile selects tables and policy grants read or write access. Records are small,
bounded objects with expiry, not a general-purpose database.

### List records

`POST /records/search` takes the table, optional key filter, cursor and limit.
It requires `workflow_policy.get`. Follow the returned cursor and respect each
row's etag and expiry. A page is not a transactionally frozen inventory for a
multi-step update.

### Change a record

`POST /records/change` requires policy read and write permissions. Supply the
table, key, `put` or `delete`, current etag and idempotency key; a put also supplies
the schema-valid object. An empty etag is for creating a new record, not forcing
an overwrite.

A conflict means another write needs to be read and reconciled. Do not erase
unknown columns or overwrite a concurrent update by retrying with a fresh etag
without reviewing the new value.
