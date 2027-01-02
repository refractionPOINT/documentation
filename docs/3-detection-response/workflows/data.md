---
description: Control retained observations, inspection and evidence, and keep shared state and live flags in workflow tables.
---

# Run data and shared tables

Keep operational status, inspection and replay evidence distinct. A run's history
records what happened, but retaining provider values requires an explicit policy.
Only collect the fields needed for diagnosis, review or reproducible tests.

## Inspect run fields

`POST /runs/{run_id}/inspect` requires `workflow.run.get`,
`workflow_policy.get` and `workflow.evidence.get`. An optional `job_id` in the
body inspects one job of the run instead, such as a group or a map item. The
response identifies the
run, workflow, artifact, permitted fields and expiry. Inspect values only within
that scope and lifetime.

The values, evidence and replays of a [restricted
run](operations.md#restricted-runs) are only for callers who hold its `acl:`
scopes, whatever the policy lets people inspect.

Inspection is decided from the run's approved settings together with current
authority. Changing a policy later does not reconstruct past values or reopen an
expired window. Do not infer availability from the current draft or policy.

The window counts from when the run begins, so a
[start delay](triggers.md#keyed-starts) does not shorten it. Likely
credentials in the fields show as `[redacted]`.

### When run fields are unavailable

| Reason | Meaning |
| --- | --- |
| `inspection_disabled` | The policy that the run began with grants no inspection: it has no `inspect_fields` for these fields, or no `inspect_step_values` for [step values](#step-values) |
| `inspection_no_time` | That policy grants it, but keeps no values: its `inspect_seconds` is 0. A policy with a longer time counts for runs that begin after it |
| `inspection_expired` | Its inspection window ended |
| `authorization_revoked` | Current authority no longer permits the inspection |
| Missing or unknown reason | The service did not provide a recognized cause |

Do not label an unexplained refusal as a missing user permission. Reading a run's
history and reading its values are different rights. An older service can return
a refusal without the optional reason code.

## Capture evidence deliberately

Declare `capture_fields` at the top level of `workflow.toml` before building.
Select a subset in the policy's `capture.fields` and set `retention_seconds`
and `required` inside `capture`. `retention_seconds` is at most 2,592,000 (30
days), as long as a run is kept. To let people inspect fields after a run
begins, set `inspect_fields` and `inspect_seconds` (60 to 604,800).
`inspect_fields` needs `inspect_seconds`, and `inspect_seconds` needs
`inspect_fields` or [`inspect_step_values`](#step-values). For a package that declares
`capture_fields = ["input.flag"]`, this policy keeps the flag for an hour
and lets authorized users inspect it for an hour:

```yaml
capture:
  fields: [input.flag]
  retention_seconds: 3600
  required: true
inspect_fields: [input.flag]
inspect_seconds: 3600
```

A selector is `input.<field>`, `config.<field>`, `<step_id>.<field>` or
`activity.log`. Each names a field of the input, config or activity output
schema, or a field that a declared read returns. In the answer of an action,
it can also be a list or an object whose size the catalog bounds at every
depth, such as `tags` of `sensor.tag@1`. Such a value is kept whole. For an approval, a signal or a table step,
`<step_id>.value` selects the whole result. The step must run at one place
of the flow: a function that two `w.group` or `w.map` steps run repeats its
step IDs, and a selector that names one of them is refused with the places
where it runs. The build refuses a selector with a `/` or a `~`, and one whose
last name is a [credential's](http.md#fields-that-hold-credentials), such as
`token` or `client_secret`: `create.json.token.id` is taken, and
`input.tokens.0` is not, because a list item has the name of its list. Names
such as `author`, `authenticated`, `headers`, `body` and `max_tokens` are
taken. In a value kept whole, `[redacted]` stands in place of a credential.
Selectors are checked against the
package and catalog. Activity logs are kept only with `activity.log`.

`inspect_fields` reads the steps of the run itself. The value of a step
inside a `w.group` or a `w.map` does not show when you inspect the run. It
shows only when you inspect the job of that group or item:
`limacharlie --oid "$OID" workflow run inspect --run-id "$RUN_ID" --job-id "$JOB_ID"`.
To see such a value for the run, return it from the group, and select the
step outside that uses it. `capture_fields` does take a step inside a group, so a list
copied from `capture_fields` to `inspect_fields` can hold names that do not
show for the run. Writing such a policy is taken, with the warning
`highlight_in_group`; see
[Warnings on a policy that is taken](releases.md#warnings-on-a-policy-that-is-taken).

`inspect_fields` also has a stricter rule for names than `capture_fields`. Each
part is a lowercase name or a list index, so `fetch.webUrl` can be captured but
not inspected.

Omitting capture does not mean capture everything: such a run is not recorded,
and you cannot export or [replay](testing.md#replay-recorded-observations) it
later. Required evidence can prevent
work from advancing if the evidence cannot be retained or its authority is lost.
Collecting fewer fields can protect privacy, but can also make a later replay
incomplete. Test that tradeoff before activating the release.

The evidence of one run is bounded:

| Limit | Value |
| --- | --- |
| One value | 64 KiB |
| Recorded observations | 512 |
| All values together | 1 MiB |
| Log lines | 16 KiB for each attempt of an activity, 256 KiB for the run |

A value that does not fit is left out, and the rest is kept. The evidence is
then `incomplete`, and the export lists each missing value under `omitted`
with its step, the field and a `reason`, such as `too_large`, `too_many`,
`evidence_full` or `not_selected`. With `required: true`, the step is blocked
instead.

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

Deleting a recording removes its content at once. Until the recording's own
`expires_at_ms`, reading or searching it still answers, with `state: deleted`
and only its IDs. Exporting or replaying it, also with a replay made before,
fails with `NOT_FOUND` and a message that says it was deleted.

For replay state meanings and evidence matching, see [Tests and replay](testing.md).

## Preview one read

A preview requires explicit consent and an active release, read alias and
binding. It uses current permissions, can consume provider quota and can reveal
private values. It is separate from offline testing.

A draft-read session pins the operator, the `workflow` draft and the active release. A sample
is limited to the same reviewed operation, resource and projection. Close a
session when finished. It cannot turn an arbitrary URL or new read into an
approved operation.

A preview is refused while an [emergency stop](governance.md#emergency-stop)
holds the workflow. A preview holds at most 16 KiB of the answer. A list read whose page is larger
is refused with `REQUEST_INVALID`: run the workflow and inspect the step to
see it.

A preview waits up to 20 seconds for a search or a call to an outside
service, and up to 10 seconds for other reads. A read that takes longer is
refused as `unavailable`, and the message says that it was too slow: preview
a shorter time range of a search, or run the workflow, where a read has the
time limit of its step. A search that finds no room to start is refused with
`CAPACITY_BUSY`: try again with a new idempotency key.

## Step values

`run io` and the run canvas can show each step's input and output. Step data
is off by default. Three things are needed:

- The policy sets `inspect_step_values: true` and `inspect_seconds`. It is a
  grant, so turning it on is a new release.
- The run is inside its `inspect_seconds` window.
- You hold `workflow.run.get` and `workflow.evidence.get`.

```yaml
inspect_step_values: true
inspect_seconds: 86400
```

In the console, open the workflow, select the **Settings** tab and
**Edit policy**, and turn on **Keep step data**. **Keep step data for
(hours)** takes 1 minute to 168 hours, 24 hours by default. Saving writes these
two settings. A run that began with step data off says "Step data was not
kept for this run", and links there.

- Turning it on applies to the runs that begin once the new release is
  active, after its [review](releases.md#optional-review) when the policy
  asks for one. An older run still answers `inspection_disabled`.
- Turning it off, once that release is active, also hides the step data of
  older runs: they answer `authorization_revoked`. Turning it on again shows
  them again while their window lasts.
- Only callers with `workflow.evidence.get`, besides `workflow.run.get`, see
  the values. For anyone else, reading them is refused, and the run canvas
  shows the steps without their input and output.
- `inspect_seconds` also bounds [`inspect_fields`](#capture-evidence-deliberately),
  so the hours apply to both. More hours apply to the runs that begin
  afterwards. Fewer hours also shorten the window of older runs.

It does not need `inspect_fields`, which only selects the fields that
`run inspect` returns.

Otherwise the response has `available: false` and a `reason`:
`inspection_disabled`, `inspection_no_time`, `inspection_expired` or
`authorization_revoked` (see
[When run fields are unavailable](#when-run-fields-are-unavailable)), or
`not_evaluated` when the step did not run or did not end with a value there. Each
value is up to 64 KiB. A longer one is cut, and `input_truncated` or
`output_truncated` is `true`.

A step that ended `http_refused` or `extension_refused` has `response` in
place of `output`: what the service or the extension said, in the form that a
[handler gets it](failures.md#what-the-handler-gets) as `failure.get("response")`,
with the same fields kept and left out. It is there for the step that ended
the job, and for a step whose handler took over, for its last attempt. The
rules of `output` hold for it too: the same permissions, window, audit and
64 KiB (`response_truncated`). The console hides likely credentials in it as
in `output`, and the CLI and API return the exact value. Such a step is not
`not_evaluated`.

`run io`, evidence, table records and read samples hold the exact values,
with any credential a step handled. The console hides likely credentials
until you select **Show exact value**. The CLI and API do not hide them.

## Shared tables

A table is a small key-value store that flows read and write, and that
operators can change. Each table is a `workflow_table` Hive record, so its
definition deploys with the rest of your IaC. Its records are not Hive
records: they change at run time.

If the region is [restored from a backup](operations.md#after-a-restore), its
tables go back to the time of the backup. So keep a list that must hold for
safety, such as hosts that must never be isolated, in a
[Lookup](../../7-administration/config-hive/lookups.md) instead, and read it with `lookup.get@1`. A restore does not
change Lookups.

```yaml
hives:
  workflow_table:
    score-entity-scores:
      data:
        columns: {score: number, last_seen: timestamp}
        ttl_seconds: 604800
        ttl_from: write
      usr_mtd:
        enabled: true
```

| Field | Bound | Meaning |
| --- | --- | --- |
| `columns` | 1 to 32 columns of type `string`, `number`, `boolean`, `timestamp`, `detection`, `case` or `run` | Types are enforced and unknown columns refused. Any column can be absent from a record. A `timestamp` is RFC 3339 text with a time zone, such as `2026-01-01T00:00:00Z`. |
| `ttl_seconds` | `0`, or 60 to 31,536,000. Default 604,800 (7 days). | How long a record lives without being written. `0` means it never expires. |
| `ttl_from` | `write` (default) or `create` | `write` restarts the TTL on every write. `create` keeps the first expiry. |
| `max_records` | 1 to 10,000 | Required when `ttl_seconds` is `0`, refused otherwise |

Every table expires its records unless it is a bounded configuration table.
On a full bounded table, a write that would add a key returns a
`table_full` conflict; nothing is evicted silently. Records are at most
8 KiB. A key is 1 to 256 bytes with no control characters. A column name
starts with a lowercase letter, then has lowercase letters, digits, `-` and
`_`, 64 characters in all. The same rule applies to the names of workflows,
profiles, tables and aliases. A column name that says it holds a
secret, such as `password` or `access_token`, is refused: keep credentials in
Secrets. A TTL or `max_records` change applies on the next write. To change
`columns`, see [Change the columns of a table](#change-the-columns-of-a-table).

A flow uses a table through an alias: see [Tables](language.md#tables).
Reading needs the policy grant `tables: {record-name: read}`, writing needs
`write`. A flow's writes commit with the step, exactly once.

### Read records

```bash
limacharlie --oid "$OID" workflow records get --table score-entity-scores --key ws1
limacharlie --oid "$OID" workflow records list --table score-entity-scores
```

Both need `workflow_policy.get` and `workflow.evidence.get`, because a
record holds what the workflow wrote. A workflow reading and writing its
own tables needs neither.
`POST /records/search` takes the table, an
optional key, a cursor and a limit. Follow the cursor; a page is not a
frozen snapshot. A record of a never-expiring table has no `expires_at_ms`.

### Change records

```bash
limacharlie --oid "$OID" workflow records put --table score-entity-scores --key ws1 --set score=3
limacharlie --oid "$OID" workflow records merge --table score-entity-scores --key ws1 --set last_seen=2026-01-01T00:00:00Z
limacharlie --oid "$OID" workflow records incr --table counters --key scored --column n --by 1
limacharlie --oid "$OID" workflow records delete --table score-entity-scores --key ws1 --if-etag "$ETAG"
```

Changes need `workflow_policy.get`, `workflow_policy.set` and
`workflow.evidence.get`. Without one of them the request is refused, and the
refusal names the permission. `--set
COLUMN=VALUE` parses the value as JSON when it can (`true`, `5`) and as a
string otherwise; `--value-file` takes the whole value. `--if-etag` and
`--if-absent` make the write conditional. A failed condition writes nothing
and exits with status 4 and the `conflicts`. Each change prints its
idempotency key on standard error before it is sent: reuse it with
`--idempotency-key` if the outcome was uncertain.

`workflow_policy.set` can also widen what a workflow may do, so don't give
it to a script that only fills a table. To let a script write to one table,
give it a [signed webhook](triggers.md#signed-webhooks) to a small workflow
whose policy may write only that table:

```python
from limacharlie.workflow import workflow


@workflow
async def main(w, note):
    await w.table_write("save", ops=[{"table": "notes", "key": note["host"], "op": "merge",
                                      "value": {"owner": note["owner"]}}])
    return note
```

```toml
triggers = ["webhook"]

[tables]
notes = "write"
```

```json
{
  "webhook_secret": "hive://secret/host-notes-webhook",
  "tables": {"host-notes": "write"}
}
```

The profile maps `notes` to the `host-notes` table, whose definition has
`columns: {owner: string}`.
`workflow policy draft` writes these grants, with a placeholder for the
Secret's name. The script holds only the Secret's value and signs each
request:

```bash
limacharlie --oid "$OID" --output json workflow webhook sign host-notes --secret-file key.bin \
  --delivery-id "$DELIVERY_ID" --file note.json > signed.json
limacharlie --oid "$OID" workflow webhook send --file signed.json
```

Give the workflow a Secret that no other policy names. Then the Secret can
start only this workflow, and the workflow can write only this table. The
script needs no LimaCharlie permission at all.

`POST /records/change` applies an atomic batch of 1 to 32 operations over
at most 4 tables, each `(table, key)` once:

```json
{
  "idempotency_key": "flip-2026-12-20-01",
  "ops": [
    {"table": "score-entity-flags", "key": "flags", "op": "merge", "value": {"shadow": false}},
    {"table": "counters", "key": "flips", "op": "incr", "column": "n", "by": 1}
  ]
}
```

| Field | Use |
| --- | --- |
| `op` | `put` (replace), `merge` (shallow upsert), `incr` (add `by` to the number `column`, creating the record when absent) or `delete` |
| `value` | The record for `put`, the fields for `merge` |
| `if_etag`, `if_absent` | Preconditions, never both |
| `ttl_seconds` | 60 up to the table's TTL, to shorten this record's life. Refused on a never-expiring table. |

The result is `{ok, results, conflicts}`. Each result has the operation's
new `etag`, value and action (`put`, `merge`, `incr`, `delete` or `noop`).
If any precondition fails, nothing is written and `ok` is `false`, with
each conflict's reason: `etag_mismatch`, `exists`, `absent` or
`table_full`. A schema or type error refuses the whole request. In Python,
`Workflows(org).change_records(ops=[...], idempotency_key=...)` sends the
same batch.

### Change the columns of a table

Change `columns` in the definition while the table is in use. No records are
lost:

| Change | Records | Workflows that use the table |
| --- | --- | --- |
| Add a column | Stay. The new column is absent until something writes it. | Go on, and so do waiting runs. You don't write a policy again. |
| Remove a column | Stay. The values of the column are kept out of sight, and are back when you add the column again. | One that uses the column is `blocked` with `STALE_REFERENCES`, and is ready again when the column is back. Others go on. |
| Give a column another type | The write is refused | Use a new column name, or a new table |

- **See what a write removes.** The answer of a write or a validation has the
  warning `column_removed` for each column that goes, when you have
  `workflow_policy.get`. Validate first to learn it before anything changes:

  ```bash
  limacharlie --oid "$OID" hive validate --hive-name workflow_table \
    --key score-entity-scores --input-file table.json
  ```

- **A removed column is never read as empty.** A run that waits fails at its
  next step with that table, with `reference_invalid`, and `detail` names the
  table and the column. Add the column again, or change the workflow and
  release it. This holds for a read with a default too, when the table had the
  column at the time of the release.
- **What counts as using a column.** A workflow uses a column when the
  column's name is anywhere in its workflow function, as a key or a member that
  it reads or writes. If yours has the same word for something else, it is
  blocked too. The message names the column: check the workflow, then
  [write the policy again](releases.md#when-to-write-the-policy-again). An
  `incr` whose column name the workflow computes does not count: its step fails
  with `table_invalid` when the column is gone.
- **While an update waits for its review,** the version that runs until then is
  checked against the table in the same way: a new column does not stop it, and
  a removed one that it uses does.
- **A column that the table never had** can be read with a default, as in
  `flags.get("shadow", False)`: the run gets the default until the table has
  the column.
- **Whole records.** When a workflow passes on a whole record, to an activity,
  a step or its output, nobody can tell which columns matter. A release that
  was frozen before the removal fails that step when the record has a value in
  the removed column, and `detail` names the column. To go on without it,
  [write the policy again](releases.md#when-to-write-the-policy-again): a
  release that is frozen after the removal gets the record without the column.
- **Child workflows.** A child that uses a removed column does not start, so
  none of its steps run. The step of the parent that would start it fails with
  `reference_invalid`, and `detail` names the table, the column and the child.
  The same goes for a child of that child. If the column does not come back,
  two writes are needed: first the policy of the child, then the policy of each
  workflow that starts it.
- **A new name** for a column is one removed and one new column: the values
  don't move to the new name.
- **Removed, then added again with another type** in a later write, a column blocks the workflows that use it
  until you check them and
  [write the policy again](releases.md#when-to-write-the-policy-again). A
  record can still hold an old value that does not fit the new type. A step
  that gets such a record fails with `reference_invalid` when the workflow uses
  the column, and `detail` names the table and the column. Write the column of
  that record again, or delete the record.
- **Removing a column does not erase its values.** `put`, `merge` and `incr`
  keep them. To erase them, delete the records. The values that are out of
  sight don't count toward the 8 KiB of a record, but a record can't have more
  than 64 KiB with them.
- **A deleted table** does not come back. One that you create under the same
  name is a new table and starts empty, and the old records are deleted after
  30 days. [Write the policy again](releases.md#when-to-write-the-policy-again)
  of each workflow that uses it.

## Flags and live configuration

Configuration that must be reviewed and frozen with the release goes in the
profile's `config`. Configuration that operators flip at run time goes in a
table. A flip is one records write: it is audited, needs
`workflow_policy.set`, and is not a release, so it needs no review.

Use a bounded, never-expiring table so a flag cannot silently expire:

```yaml
hives:
  workflow_table:
    score-entity-flags:
      data:
        columns: {shadow: boolean}
        ttl_seconds: 0
        max_records: 64
      usr_mtd:
        enabled: true
```

Bind it in the profile (`tables: {runtime_config: score-entity-flags}`),
declare `runtime_config = "read"` in `workflow.toml`, grant
`tables: {score-entity-flags: read}` in the policy, and read it with
[`w.flags`](language.md#flags). Flip a flag:

```bash
limacharlie --oid "$OID" workflow records merge --table score-entity-flags --key flags --set shadow=true
```

The next `w.flags` call sees the new value. Runs record the value they
read, so a replay uses the same one. In the console, the workflow's
**Settings** tab shows the same record under **Tables it reads**.

For several organizations, keep per-organization flag values out of Git:
they are run-time state. Put the table definition in Git, and flip values
with the CLI or API.
