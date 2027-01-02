---
description: Every workflow policy field, grants versus live controls, optional review, emergency stop, revocation, admission and monthly limits, monitors and shared resources.
---

# Governance

The `workflow_policy` record decides what a workflow may do. It has two kinds
of fields:

- **Grants** are part of the release. Changing one freezes a new release, which
  needs a new review when `require_review` is on.
- **Live controls** apply at once to new admissions and never create a
  release or a review.

Writing access to a policy is the authority to grant what it grants, so give
`workflow_policy.set` only to the people, keys and repositories that should
hold it.

## Policy fields

### Selection

| Field | Meaning |
| --- | --- |
| `version` | `3` |
| `package_sha256` | The package to run. It must match the `workflow` draft, or a [retained release](releases.md#roll-back). |
| `profile` | The draft's profile to use |
| `profile_sha256` | The digest of that profile; see [Compute the digests offline](releases.md#compute-the-digests-offline) |
| `require_review` | `true` holds each new release until a user or API key with `workflow.approve` approves it, also the one who made the change. Default `false`. |

### Grants

| Field | Grants |
| --- | --- |
| `allow_manual`, `allow_schedule`, `allow_subflow` | Starts from the API, the package's schedule, or a parent workflow |
| `dr_rules` | D&R rules that may start the workflow, as `namespace.rule`, such as `general.my-rule`. A bare name means the `general` namespace. |
| `webhook_secret` | `hive://secret/<name>`: the Secret that signs [webhook](triggers.md#signed-webhooks) starts |
| `tables` | `{record: read \| write}`, by the name of the `workflow_table` record, for each table the profile binds |
| `operations` | Operation versions the workflow may call, such as `cases.create@2`. A name that the [catalog](connectors.md) does not have is refused with the field `operations[<i>]`, and the error lists the versions there are. A policy that starts nothing, because it is paused or has no triggers, is taken with such a name, so you can always close a workflow. |
| `shared_connections` | `{alias: record}`: the `workflow_connection` records the operations may use; see [Connections](actions.md#connections) |
| `connections` | Inline connections. Every operation refuses them today: use `shared_connections`. |
| `http_hosts` | Exact hostnames a connection may reach |
| `targets` | Other organizations the workflow may act in, each with its own identity |
| `identity` | `hive://secret/<name>`: the identity used for native operations in this organization. Writing the policy needs `secret.get`. A workflow cannot use a Secret with an access tag (`acl:` or `segment:`). |
| `extensions` | Extension actions the workflow may use, such as `ext-cases/create_case`, written out one by one. A workflow that [calls an extension](extensions.md#grant-the-calls) needs each action it calls here. |
| `private_actions` | Reserved for [private actions](requests.md#private-actions). No effect yet. |
| `ai_agents` | The `ai_agent` records that [`w.ask`](requests.md#ask-an-ai-agent) may use. Needs `limits.ai_tokens`. |
| `activity_classes` | Resource classes activities may use: `small`, `standard`, `large`. List the class of every activity in the package. There is no default. |
| `capture` | What evidence is kept, and for how long; see [Run data](data.md#capture-evidence-deliberately) |
| `inspect_seconds` | How long after a run begins its data can be inspected, 60 to 604,800. Needs `inspect_fields` or `inspect_step_values`. |
| `inspect_fields` | The fields that can be inspected. Needs `inspect_seconds`. |
| `inspect_step_values` | Lets `run io` and the canvas show each step's input and output. Needs `inspect_seconds`; see [Step values](data.md#step-values) |
| `limits` | Per-run resource limits; see below |

The policy must grant everything the package uses. If something is missing,
the write is refused with `GRANT_EXCEEDED`, and the message names it. The
writer also needs access to the Secrets, connections and tables the policy
references.

These bounds apply when you write the record:

| Item | Bound |
| --- | --- |
| Whole policy record | 1 MiB |
| `dr_rules` | 256 |
| `tables`, `ai_agents` | 16 each |
| `connections` and `shared_connections` | 16 together |
| `http_hosts`, `extensions` | 64 each |
| `inspect_fields` | 64. Each has at least two parts separated by a dot, and none can name a credential or a raw body. |
| `capture.fields` | 1 to 256 |
| `capture.retention_seconds` | 60 to 2,592,000 (30 days, as long as a run is kept). A higher value is refused when the policy is checked or written. |
| `ai_agents` | Needs `limits.ai_tokens`. `ai_max_steps` and `ai_max_budget_usd` are refused: `limits.ai_tokens` bounds what a run may use. |

### Live controls

| Field | Bound | Default |
| --- | --- | --- |
| `paused` | `true` refuses new starts and keyed events | `false` |
| `max_active` | 1 to 50,000 | the regional ceiling, 50,000 |
| `max_starts_per_hour` | 1 to 1,000,000 | none |
| `max_events_per_hour` | 1 to 5,000,000 | none |
| `max_events_per_source_hour` | 1 to 1,000,000 | none |
| `source_orgs` | up to 10,000 organization IDs | none |
| `queue.max_per_key` | 1 to 10,000 | 1,000 |
| `queue.max_total` | 1 to 1,000,000 | 100,000 |
| `queue.ttl_seconds` | 300 to 604,800 | 86,400 |
| `keep_releases` | 1 to 100 | 10 |
| `max_start_delay_seconds` | 0 to 21,600: how late a D&R start may still [begin](triggers.md#when-a-start-cant-begin-at-once). A start less than a minute late always counts as on time, so 1 to 59 act like 60. `0` means that a start doesn't wait: one that a limit, such as an [hourly limit](triggers.md#alerts-above-an-hourly-limit), holds is refused at once. | 7,200 |
| `owner` | who is responsible, shown with monitor alerts: 1 to 128 bytes, with no control characters or outer spaces | none |
| `approvers` | up to 32 email addresses or `key:<key_id>`, with the `key_id` that `limacharlie auth whoami` prints for that API key (not its `key_hash`): who may [decide approvals](requests.md#choose-who-may-approve) | everybody with `workflow.approve` |
| `monitor` | see [Monitors and health thresholds](#monitors-and-health-thresholds) | off |

"None" means the policy sets no bound of its own. The regional ceilings and
the monthly run limits still apply.

Resuming a paused workflow, raising a limit or adding a source organization
lets more run with the policy's credentials. That write needs the same read
access to the referenced Secrets, connections and tables as a new grant.
Pausing or lowering a limit needs only `workflow_policy.set`.

## Review

Review is optional. With `require_review`, a frozen release is
`awaiting_review` until a user or API key with `workflow.approve` approves
it, also the person who made the change. The history shows who made it and
who approved it. If two people have to look at each change, give
`workflow.approve` only to people who don't edit workflows. A denial or revocation sticks to
the release, and writing the same policy again cannot clear it. While an update
waits, the workflow goes on with the version before it, without what the update
takes away. See [Optional review](releases.md#optional-review),
[Who may approve an update](releases.md#who-may-approve-an-update) and
[While an update waits for its review](releases.md#while-an-update-waits-for-its-review).

Review the release, not a source label: the package and profile, the
resolved Secret and connection references, the operations and hosts, the
child releases, the capture settings and the limits.

## Emergency stop

A stop ends the runs of a workflow that are under way and refuses new ones,
until someone lifts it. One command stops it in one organization or in
thousands. It needs `workflow.revoke` in each organization.

```bash
limacharlie workflow fleet stop --workflow contain-host --group "$GROUP" \
  --reason "isolates the wrong hosts" --dry-run
limacharlie workflow fleet stop --workflow contain-host --group "$GROUP" \
  --reason "isolates the wrong hosts"
```

- `--workflow` stops every version of a workflow, `--package-sha256` every
  workflow made from one package, and `--everything` every workflow. A workflow
  that pins a stopped child, at any depth, is stopped too.
- Name the organizations with `--group ID`, `--oid OID` (repeat it) or
  `--oids FILE`, with one organization ID per line, up to 10,000 in one
  command, or with `--all-orgs` for every organization you can access.
  Without one of them the command refuses to run, also with
  `--everything`, and the global `--oid` does not count. `--all-orgs` reads
  the whole list first and says how many there are: when it cannot read all
  of it, it stops, and nothing was changed. An organization that joins the
  group later is not covered. Use a user API key or a login: an
  organization API key works in its own organization only.
- The organizations are sent in parts of 1,000, and the command adds up the
  results.
- Everybody who sees the status of the workflow sees `--reason`.
- The command prints the stop ID before it sends anything, shows in how many
  organizations it stops and how many runs end, and asks. A preview that
  fails, or takes over 15 seconds, does not block the stop: the command says
  what it could not read and asks all the same. `--dry-run` only shows that.
- In an emergency or a script, add `--yes`: the stop is then the first
  request, with no preview.

```bash
limacharlie workflow fleet stop --everything --all-orgs --reason "INC-42" --dry-run
limacharlie workflow fleet stop --everything --all-orgs --reason "INC-42" --yes
```

What a stop does:

- A run under way ends `cancelled` with the reason `stopped`. A write whose
  outcome nobody knows leaves the run in `needs_resolution`, as a cancel does.
  A stop is not a failure: it sends no `workflow_run_failed` event and no
  failure alert. The actions that a person has to settle are told as always,
  in one message with their count.
- Starts, signals and answers are refused with `WORKFLOW_STOPPED`, and so are
  [read previews](data.md#preview-one-read) and
  [connection checks](actions.md#check-a-connection). Nothing is kept for
  later: keyed events that wait in the queue and
  [starts that wait for a place](triggers.md#starts-that-wait-for-a-place)
  are dropped (`workflow_events_dropped` with the reason `stopped`), and a
  schedule skips its slots. The dropped events and starts count as lost, one
  for each, and so does a rule's start that waited in the queue for late
  starts.
- The [activation status](releases.md#check-activation-status) has `stop`:
  who stopped the workflow, when and why. Its `state` is `revoked` with the
  reason `RELEASE_REVOKED`, so read `stop` first to tell a stop from a
  revocation. A workflow that is `disabled` or `denied` stays so. The
  `workflow_activation_changed` event comes within about 10 minutes. The stop
  itself does not wait for it.
- When several stops hold a workflow, `stop` is the widest of those that name
  the workflow itself, or without one, the widest that reaches it through a
  child. After the lift of that one, the next one shows. `status get` lists
  the others in `other_stops`, in the order in which they would show, and
  `other_stops_more` says how many more there are.
- `status get` also has `earlier_stops`: the stops that ended runs of the
  workflow and hold it no more, newest first, each with `stop` and who
  lifted it in `lifted`. What their runs left behind is still there, and
  `fleet stop-changes` with the stop ID lists it. One without `lifted` is
  still in force, for a package or a child workflow that the workflow no
  longer uses. A stop that ended no run of the workflow is not there, nor
  one that ended only runs that another workflow started as a child. Each
  stays for 30
  days after the last of its runs was ended, or longer when such a run had
  more time left. `earlier_stops_more: true` says that there are more, or
  that one could not be read.

**A stop takes nothing back.** What the workflow already did stays done.
Hosts that it isolated stay isolated until someone reconnects them: a step
that would reconnect them later in the flow does not run. Before it asks, and
again with its result, `fleet stop` lists what stays behind in `left_behind`,
the isolated hosts of all organizations first. That list needs
`workflow.run.get`, and the targets in it need `workflow.approve`. With
`--yes`, the list comes only with the result, so that the stop does not wait
for it.

To reconnect a host, check it first: somebody may have isolated it again for
another reason. Then reconnect it, one sensor at a time. A stop prints the
command that reconnects each host that stays isolated, and `--reconnect-file
FILE` on `fleet stop` and `fleet stop-changes` writes them all to a file,
with the host, the organization and the run above each. Nothing is
reconnected for you. Each item has the organization in `oid` and the sensor
in `change.target_sensor`:

```bash
limacharlie --oid "$OID" endpoint-policy rejoin --sid "$SID"
```

To see the list again, also after the lift:

```bash
limacharlie workflow fleet stop-changes --stop-id "$STOP_ID" --group "$GROUP" --all
```

When a stop of the same target held already (`already_stopped`), the second
stop made none. Its `left_behind`, and `fleet stop-changes` with its
`stop_id`, are those of the stop that held.

`items` has the hosts that stay isolated first, over all organizations, then
every other change that went out. `top_run_id` is the run to open, and
`change` is a change as [`run changes`](operations.md#see-what-a-run-changed)
shows it, with `extension` and `action` for an `extension.request@1`. The
text lines and the CSV column `operation` show those as `ext-name/action`.
`totals` and `orgs` count them. The count of each organization also has
`unclear`: how many of its changes are actions of which nobody knows whether
they were done, which a person has to
[settle](operations.md#reconcile-an-unknown-write). The list is one moment, that of its
first page. A page can be short or empty and still go on: read until a page
has no `--cursor`. A `--cursor` works for about 50 minutes, and an older one is
refused: start again without `--cursor`. Counts that stopped early have
`at_least`. `ending: true` says that the stop is still ending runs: read the
list again from the start. Hosts may also be isolated in the organizations in
`unknown`, whose region did not answer or cannot tell yet (exit status 3), and
in `not_allowed`, where you lack `workflow.run.get` (exit status 4). `NOT_OPEN`
is no failure. The first page has `asked`, the number of organizations that
the list is about, and `not_allowed_count`. With `--workflow`,
`--package-sha256` or `--everything` in place of `--stop-id`, it shows what a
stop would leave behind now.

<!-- Screenshot: the console's stop dialog with the list of what stays behind, once the console page is final. -->

### Results of a stop

`counts` and `results` say what happened in each organization:

| `result` | Meaning |
| --- | --- |
| `stopped` | The stop holds now. `runs` says how many runs were open when it came. The count never holds up the stop, so `runs` is missing when the count took longer than the stop, or failed. A run that an earlier stop, a cancel or its own end already ended, and that only waits for somebody to settle an outcome, counts neither here nor in `fleet stop-changes`: the stop changes nothing for it. A passed deadline alone doesn't end such a run, so the stop ends it and counts it. |
| `already_stopped` | A stop of the same target holds already, this one or an earlier one. `stop` says which, and only its ID lifts it. |
| `lifted` | After `fleet stop`: this stop was lifted before, so nothing was stopped. Use a new stop ID. |
| `not_stopped` | After `fleet lift`: there was no such stop |
| `other_stop` | After `fleet lift`: this stop is lifted, and another one still holds |
| `not_allowed` | You lack `workflow.revoke` there |
| `unknown` | Without a `reason`, or with `SITE_UNAVAILABLE`, nobody knows: send the same command again. With another reason nothing was done, and sending again gets the same answer. `KEY_REUSED`: the stop ID belongs to a stop of another target. `LIMIT_REACHED`: 200 stops are in force there, or 1,000 stops of different targets were made there within 120 days, lifted ones included. Lifting old stops frees room only under the first limit. `NOT_OPEN`: Workflows is not open in its region. `NOT_SUPPORTED`: its region cannot stop workflows yet, so what runs there goes on. See [Why an organization is unknown](multi-org.md#why-an-organization-is-unknown). |

The command also prints how to send the same stop again. Sending it again
does nothing twice. It exits with status 0 when all is done, also where
Workflows is not open (`NOT_OPEN`), 3 when nobody knows the result in some
organization, and 4 when it was refused or failed in some. When both apply, 3
wins.

### Lift a stop

```bash
limacharlie workflow fleet lift --stop-id "$STOP_ID" --group "$GROUP" \
  --reason "fixed in the new release"
```

A lift ends only the stop with that ID, and needs `workflow.revoke`. New runs
start at once on the same release, with no new review and no policy write. The
runs that the stop ended do not come back. An event from before the lift never
starts a run, wherever it waited: in a queue, behind a pause or a full
`max_active`, as a late start, or as a schedule slot. What comes in after the
lift does. An organization can have 200 stops in force, and 1,000 of
different targets within 120 days, lifted ones included. A stop of everything
is never refused for that. Its status shows the widest stop. Who made a stop
and why can be read while the stop is in force and for 30 days after its lift,
and what it stopped, and when it was made and lifted, for at least 400 days. `fleet status` names the stop ID of each
stopped workflow.

### Pause, stop or revoke

| | Pause | Emergency stop | Revocation |
| --- | --- | --- | --- |
| Runs under way | Go on | End | End at their next step |
| Covers | One workflow | A workflow, a package or everything, in many organizations | A workflow, a build, a set of bindings or the organization |
| Ends with | `paused: false` | A lift, by stop ID | A clear, then a policy write |
| Kept in Git | Yes, it is a policy field | No | No |

None of them takes back what the runs already did.

A pause holds back new starts only. The runs under way still send their
messages: approvals and questions, with their reminders and escalations,
failed and slow runs, actions that somebody has to settle, and the
[alerts](#monitors-and-health-thresholds) of `backlog_runs` and `lag_seconds`.

Each of them also holds the workflows that start this one as a
[child](language.md#subflow), at any depth: a parent does not start work that
it could not finish.

## Revocation

Revoke to block a build, a set of bindings, a workflow or the whole
organization until someone clears it. The releases that the revocation
covers show `revoked`, new runs are refused, and runs that already started end
as `blocked` with `authorization_revoked` at their next step. A Python step
that was just starting may still start within 2 seconds of the revocation.
Reads it asks for after the revocation are refused, and it is normally
stopped within 5 seconds, or about 14 when the platform cannot reach it. A request that was
already sent cannot be recalled: check it and
[reconcile it](operations.md#reconcile-an-unknown-write).

A revocation takes nothing back: hosts that the runs isolated stay isolated
until someone reconnects them. [`run changes`](operations.md#what-stays-behind)
lists them for each run.

A revocation names one scope. Previewing, revoking, listing and clearing need
only `workflow.revoke`, as a user or with an API key.

| `--selector` | `--value` | Covers |
| --- | --- | --- |
| `workflow` | The workflow's name | Every release of the workflow |
| `artifact` | An `artifact_sha256` | Every release that uses this build |
| `bindings` | A `bindings_sha256` | Every release with these exact bindings |
| `org` | The organization ID | Every workflow of the organization |

A release is covered too when a child workflow it pins, at any depth, is.
`workflow release get` shows both digests.

### Preview a revocation

A preview shows what a revocation would stop. It changes nothing.

```bash
limacharlie --oid "$OID" workflow policy preview-revocation \
  --selector workflow --value score-entity
```

| Field | Meaning |
| --- | --- |
| `affected_workflows`, `affected_releases`, `active_runs` | Totals for the whole scope, not for the page. `active_runs` counts the runs that can still go on: those that are active, waiting, cancelling or restoring, and those in `needs_resolution`, which go on once somebody settles the outcome and then meet the revocation. A run in `needs_resolution` that has ended already, for example by a cancel, is not counted. |
| `items` | The releases covered, also ones that are no longer live, and also those of workflows whose policy an access tag hides from you: a revocation stops them too. `via_child` names the child workflow that a release is covered through. |
| `incomplete` | The organization has more than a preview reads, so the totals are lower bounds |
| `denied` | Whether the scope is revoked now |
| `generation` | What the next `clear` of this scope needs. `0` if it was never revoked. |

### Revoke and clear

Send the `generation` of the preview. A revocation takes effect with an old one
too, so it works at the first try. To clear a revocation, you need the current
one: if someone changed the scope in the meantime, the request is refused, so
read it again.

```bash
limacharlie --oid "$OID" workflow policy revoke \
  --selector workflow --value score-entity --reason "TICKET-123" \
  --expected-generation "$GENERATION" --idempotency-key "$KEY"
```

`policy revocations` lists the revocations in force, the latest change first,
with who made each one and why. Clear one with its `revocation_id` and
`generation`:

```bash
limacharlie --oid "$OID" workflow policy revocations
limacharlie --oid "$OID" workflow policy clear --revocation-id "$REVOCATION_ID" \
  --reason "TICKET-123 resolved" --expected-generation "$GENERATION" --idempotency-key "$KEY"
```

Clearing does not bring a release back by itself:
[write the policy again](releases.md#when-to-write-the-policy-again) or, when
the policy requires review, approve the release again. Runs that started before
the revocation stay stopped: start new ones.

In the console, open **Settings** and select **Revocations**, or select
**Revoke** on a release. The page lists the active revocations, shows what a
new one affects, and asks for a reason before you confirm.

### Stop a connection

No revocation names a connection. To stop everything that uses a shared
connection, such as `okta`, disable its `workflow_connection` record. To see
first which workflows use it, list the uses of the record by its GUID. You
need `workflow_policy.get` or `workflow_policy.get.mtd` to read the GUID and
the uses, and `workflow_policy.set` or `workflow_policy.set.mtd` to disable
the record:

```bash
CONNECTION_GUID=$(limacharlie --oid "$OID" --output json \
  api 'hive/workflow_connection/{oid}/okta/mtd' | jq -r .sys_mtd.guid)
limacharlie --oid "$OID" workflow records uses \
  --selector connection --value "$CONNECTION_GUID"
limacharlie --oid "$OID" hive disable --hive-name workflow_connection --key okta
```

The list has every retained release that uses the record, directly or through
a child it pins (`via_child`), with its `active_runs` (counted as in a
[revocation preview](#preview-a-revocation)), and totals for the whole record: `affected_workflows`, `affected_releases` and `active_runs`. A
disabled or expired record still lists the releases bound to it, which says
who used it, not that its calls work: they are refused while it is disabled
or expired.
A deleted record has no list, because its GUID leads to no record. A workflow whose policy an `acl:` tag hides
from you counts in the totals and is not listed, and no `via_child` names it
either. So a release that uses the record only through such a child is in
the totals alone, and one that uses the record itself says nothing of such a
child that can't use it any more. A page can be short, even empty, and
still have a `cursor`. `incomplete: true` says that the organization has more
than one list reads, so the totals are lower bounds.

For a connection, `last_check` is what the last
[check of the connection](actions.md#check-a-connection) found, whoever asked
and for whichever workflow: `at_ms`, `ok`, and the `checked` and `code` of the
check. With `checked: form_only`, nobody asked the service whether it takes
the credential. `last_check` is absent when nobody checked the connection in
the last 30 days or since its record changed, and when what was checked can't
be used any more for one of the reasons below.

For a table (`--selector table`), the first page has `records`: how many
records the table has, which are lost when it is deleted, also when no
release uses it. Records whose time is over don't count. Workflows counts up
to 10,000: with `records_at_least: true` the table has at least that many.
Without `records` the number is not known, which doesn't mean that the
table is empty: the records could not be counted, or the table is turned off,
has expired, is gone or has an access tag.

A release with `unusable_because` cannot use the connection any more: each of
its open runs ends `blocked` with `authorization_revoked` at its next call
through it. When several reasons hold, the first of this table is given:

| `unusable_because` | Why |
| --- | --- |
| `secret_gone` | The Secret that the connection names is missing, turned off or expired, has an `acl:` or `segment:` tag, or was deleted and made again since. It doesn't say which. |
| `recreated` | The record was deleted and made again under the same name. A release keeps the name of a connection, so it is listed for the new record. |
| `changed` | The release was made from an earlier version of the record, such as another `host`, `header` or Secret. |

A new value in the same Secret changes nothing. A connection record that is
itself turned off gets no `unusable_because`: turning it on again makes every
release work as before. A release that can use the connection, and pins a
child that can't, has it too, with the child in `via_child`. To let such a
workflow use the connection again, save its policy again, which makes a new
release. Before you change a connection's record, look at `active_runs`:
those runs end there.

A table works the same way: list the uses of its `workflow_table` record with
`--selector table` and the GUID of the record. No revocation names a table
either.

Once the record is disabled, new runs of these workflows are refused with
`STALE_REFERENCES`. Running runs and their child runs are refused when they next
use the connection. A `w.read` or `w.effect` step then ends as `blocked`. An
activity whose `ctx.read` is refused ends as `failed` with `user_error`.

Enable the record to allow its use again, with no new review. In the console,
open **Settings**, select **Connections** and open the connection: the page shows
what **Disable connection** affects.

## Run limits

The policy's `limits` bound each run: `run_seconds` (1 to 2,592,000),
`max_logical_operations` (1 to 4,096), `max_parallel_jobs` (1 to 16),
`max_activity_attempts` (1 to 4), `provider_calls`, `ai_tokens`, and the
decimal strings `cpu_ms`, `memory_mib_ms`, `storage_bytes` and
`egress_bytes`. Every member is at least 1; omit one to inherit the
platform cap. `ai_tokens` has no platform cap: a policy without it cannot
release a package that asks an AI. The catalog and the activity's resource class set further hard
bounds. Waits for people or callbacks belong in the flow, not in an
activity that holds a sandbox open.

**A run ends after 24 hours by default.** Set `run_seconds`, up to 30 days,
when a flow waits longer than that for a person, a signal or a timer.
The time counts from when the run begins. For a [delayed
start](triggers.md#keyed-starts), that is when the delay ends or a `flush`
ends it early, so the delay is not part of `run_seconds`. The inspect window,
capture retention and `slow_seconds` count from the same moment.

A policy that sets `cost_micros` in `limits` is refused: cost limits are not
available yet.

## Admission

`max_active`, `max_starts_per_hour` and the event limits are separate from
per-run limits and from monthly budgets. A start over a limit is refused
with `budget_exceeded` (HTTP 429), and a `workflow_limit_reached`
[health event](operations.md#health-events) names the limit. Many starts
wait instead, up to `max_start_delay_seconds`:

- A start by a D&R rule, a webhook or a schedule at `max_active` waits in
  the workflow for a place, and a keyed event waits as a pending key. See
  [Starts that wait for a place](triggers.md#starts-that-wait-for-a-place).
- An alert from a D&R rule above `max_starts_per_hour`,
  `max_events_per_hour` or `max_events_per_source_hour` waits for room. A
  webhook or a schedule above `max_starts_per_hour` waits too. See
  [Alerts above an hourly limit](triggers.md#alerts-above-an-hourly-limit).
- A start by a person or an API key is refused at once.

A region can also set a shared start limit: how many runs an hour an
organization starts over all its workflows that set no
`max_starts_per_hour`. A workflow that sets one goes by its own number
alone, so setting it is how to give a workflow more room. The hour is a UTC
clock hour. Once the shared number is reached, starts by people and API
keys are refused with `LIMIT_REACHED` on `max_starts_per_hour`. A start by a
D&R rule waits for the next hour instead, and can begin some minutes into
it. When that is later than
[`max_start_delay_seconds`](triggers.md#when-a-start-cant-begin-at-once)
allows, the start is refused with `START_TOO_OLD`, and the rule's
organization gets a `workflow_trigger_refused` event. A webhook without a
key [waits in the workflow](triggers.md#starts-that-wait-for-a-place). A
schedule begins at its time although the number is reached, a child run
goes on because its parent was let in, and accepted keyed events wait for
the next hour. The
notice is `workflow_limit_reached` with `reason: organization`, once for each
hour, for up to three of the workflows that started the most. It also goes to
their `monitor.channel`, with the reason `start_limit`.

A [child run](language.md#subflow) is admitted like any other run. It counts
toward the child workflow's own `max_active` and `max_starts_per_hour`, and
toward the monthly run limits.

When many starts arrive together, a manual start can return HTTP 503 with
`error_code: unavailable`, `retryable: true` and `retry_after_ms`. Wait at
least that long and send the same request with the **same idempotency
key**. A timeout or an `outcome_unknown` response can mean the start
committed, so check before acting. A new key can create a second run.

## Monthly run limits

Read `GET /budgets?period=YYYY-MM` for the organization's limit, or add
`workflow` for one workflow (`limacharlie workflow budget get --period
YYYY-MM [--workflow NAME]`). The period is a UTC calendar month. Both
limits must allow a new start. A start counts once code of the run ran or
something was sent, also when the platform lost the run after that. A run
the platform lost before either does not count.

An unconfigured scope has revision `"0"` and limit `"0"`, with its current
usage. A configured zero limit at a nonzero revision blocks new starts.
Change a limit with `budget set`, the observed expected revision and a new
idempotency key. The period is a month from 2020-01 to 2100-12. Counters are decimal strings: never round them through
floating point. Counts are usage, not invoices.

### When a run budget is reached

Once a monthly run limit is reached, every start is refused until the UTC
month ends or somebody sets the limit above the runs of the month. A schedule
skips its slots and does not make up for them, and the step that starts a
child run ends `blocked`. Keyed events that already wait stay queued until
`queue.ttl_seconds` is over.
[Starts that wait for a place](triggers.md#starts-that-wait-for-a-place)
end: they count as lost, with `limit: run_budget`, and
`workflow_events_dropped` has them with the reason `run_budget`.

- The first refused start sends a `workflow_limit_reached`
  [health event](operations.md#health-events) with `limit: run_budget`, the
  runs of the month in `value` and the limit in `threshold`. It comes once
  for the month and the limit, whatever asked for the start. For the
  organization's limit, it comes once for all workflows, with
  `reason: organization`, and names the workflow that was refused first.
- [Health](operations.md#numbers) has the alert `run_budget` and
  `state: alerting` for as long as the limit is reached. The organization's
  limit is an alert of each of its workflows.
- `workflow_limit_cleared` comes when the month ends, or as soon as somebody
  sets the limit above the runs of the month.

### Usage by day, month and source organization {#usage-by-source-organization}

```bash
limacharlie --oid "$OID" workflow usage --period 2026-12
limacharlie --oid "$OID" workflow usage --period 2026-12-25
limacharlie --oid "$OID" workflow usage --period 2026-12 --workflow score-entity --by source
```

`usage` needs `workflow_policy.get`. `--period` is a UTC month (`2026-12`)
or one UTC day (`2026-12-25`). A day is kept for 400 days. Without
`--workflow` the numbers are those of the organization. Its `cost_micros` is
always `0` and has no unit: it is not a cost. `--by source` adds the runs and
events of every organization that sent work, and reads all the pages. It is
for a month only, like the monthly run limits. To read one page at a time, add
`--limit` (1 to 100) and then `--cursor`.

A month and a day both have `run_count`, every run that began, child runs
included, and what steps used: `provider_calls`, `cpu_ms`, `memory_mib_ms`,
`storage_bytes`, `egress_bytes` and `ai_tokens`, on the day it was measured.
A month counts a step where it began, so around midnight at the end of a month
the days and the month can differ.

The fields in the table below are counted by day, and for them a month is the
sum of its days. They
start when your region gets the version that counts them, so that first month
is not a whole one. A key that is missing in an object is 0.

| Field | Counts |
| --- | --- |
| `runs_started` | Runs that something outside started, on the day they began. Child runs are not in it. |
| `started_by_trigger` | The same by trigger: `manual`, `dr`, `webhook`, `schedule` and `key`. |
| `python_steps` | Each time Python code ran and its result or failure was taken. Each try of the step's own `retry` counts. |
| `python_ms` | How long that code ran, in milliseconds. Starting a sandbox is not in it. |
| `python_ms_at_least_10s` | The same, with each run of code counted as at least 10,000 ms. |
| `steps_by_kind` | Steps of runs that ended, each once however often it was tried, on the day the run ended: `python`, `call` (a service or LimaCharlie), `ai`, `approval`, `wait`, `child_run`, `table` and `logic` (everything else). |
| `runs_by_python_time` | Runs of `runs_started` that ended that day, by the Python time of the run and its child runs: `up_to_10s`, `up_to_1m`, `up_to_5m`, `up_to_15m` and `more`. |
| `runs_by_steps` | The same runs by their steps and those of their child runs: `up_to_10`, `up_to_100`, `up_to_1000` and `more`. |
| `kept_bytes` | Bytes of values that runs still had when they ended: the input, the values of the run's own steps and its result. Without `inspect_seconds`, or once it is over, the result alone. |

None of these fields counts test runs, simulations or replays. Work that the
platform lost or ran again counts nowhere, and neither does code whose result
was dropped because the run was stopped. A run that the platform lost before
any of it ran is taken back from `run_count` and `runs_started`. `kept_bytes`
leaves out the history, replay evidence, shared tables and bookkeeping, and it
does not go down when values are deleted later.

## Monitors and health thresholds

The `monitor` object sets alerts for one workflow. Each alert also emits a
`workflow_monitor_alert` health event. The messages go through the Feedback
extension, which runs in the United States: see
[Where data runs](index.md#where-data-runs).

| Field | Alert when |
| --- | --- |
| `failures` | A run fails. A failure that a [handler](failures.md) caught sends nothing, and neither does a run that a person [denied](operations.md#a-run-that-a-person-denied). Also when a person has to settle an action whose outcome nobody knows; see below. |
| `approvals` | A run starts to wait for an approval. Live: changing it needs no new release. See [Tell people an approval waits](requests.md#tell-people-an-approval-waits). |
| `questions` | A run starts to wait for one of these signals, up to 16 names |
| `approval_channel` | Send the messages about approvals and questions to this channel instead of `channel` |
| `approval_reminders_seconds` | Up to 5 rising times after the request, 1 to 2,592,000 seconds, at which an approval that waits is told again. Needs `approvals`. |
| `approval_escalation` | `after_seconds` after the request, tell `channel`, and let `approvers` decide too. Needs `approvals`. See [Remind and escalate](requests.md#remind-and-escalate). |
| `silence_seconds` (300 to 2,592,000) | No run started for this long |
| `slow_seconds` (1 to 86,400) | A run takes longer than this |
| `volume_per_hour` (1 to 1,000,000) | This many runs started in the current hour |
| `backlog_runs` (1 to 1,000,000) | Active runs, waiting runs and pending keys add up to this |
| `queue_depth` (1 to 1,000,000) | This many keyed events are queued |
| `lag_seconds` (10 to 86,400) | The oldest work that could go on has waited this long. See [Health checks](#health-checks). |
| `channel` | Also send alerts to this [Feedback](../../5-integrations/extensions/limacharlie/feedback.md) channel. The policy also needs `identity`, and `ext-feedback/send_notification` in `extensions`. |

### When a person has to settle an action

When nobody knows whether an action happened, and Workflows cannot look it up
itself, the run waits as `needs_resolution` until a person
[settles it](operations.md#reconcile-an-unknown-write). That is no failure.
With `monitor.failures` in the policy of the top-level run, `channel` gets a
message:

- It names one action, with a link to its step, or else gives the count. The
  first goes out 10 seconds after the action came to need a person, and a
  workflow gets at most one a minute, so a stop that leaves hundreds open is
  one message. An action settled meanwhile is not in it.
- It names neither the target nor the subject.
- It also goes out when the workflow is stopped or another release is live.
  For a policy that is turned off, expired or deleted, no message goes out,
  but the alert is still there. A pause doesn't stop it.

The alert has `reason: unclear` and `state: needs_resolution`, and becomes
`settled` with the last of its actions. `workflow_monitor_alert` has the same
reason. Each action also sends a
[`workflow_run_unclear` event](operations.md#health-events), whether or not
the policy has `monitor`.

To see the alerts of a workflow and what became of their messages:

```bash
limacharlie --oid "$OID" workflow monitors --workflow contain-host
```

While the platform gets no token for a message, nothing is sent, and the
message is tried again for up to two minutes after the alert was raised. It
is `waiting` until then.

`message` is `waiting`, `sent` (Feedback took it), `not_sent`, also when
[nobody got it](actions.md#when-a-message-reaches-nobody), or `unconfirmed`
when no clear answer came back. An unconfirmed message is not sent again. Without a channel for the alert there is no `message`.

The newest alert comes first, and the list keeps that order over all its
pages. With `--output yaml`, each alert also shows `raised_ms`, when it was
raised, and `changed_ms`, when its `state` last changed.

An alert about a wait, with the reason `approval`, `question`, `reminder` or
`escalation`, is `waiting` while a person can still end the wait. It becomes
`settled` when the wait ends, and `outcome` says how:

| `outcome` | The wait |
| --- | --- |
| `approved` | Got the approvals it needed |
| `denied` | Was denied |
| `answered` | Got its signal |
| `expired` | Got no answer in time |
| `run_cancelled` | Ended because someone cancelled the run, or a run above it |
| `run_stopped` | Ended because the workflow was [stopped](#emergency-stop) |
| `run_ended` | Ended without an answer for another reason, for example because another step failed first |
| `mixed` | The alert stands for several waits, which did not all end the same way |

- One alert can stand for several waits, in one run or in the child runs of
  one run. Its `run_id` is then the run whose page shows them all, and it
  becomes `settled` a few seconds after the last of them ends.
- An alert of several waits gets its `outcome` a few seconds after it
  becomes `settled`. An `unclear` alert has no `outcome`: each of its actions
  has its own.
- A message still to be sent when the wait ended is not sent
  (`message: not_sent`).
- A page that leaves out an alert it cannot read says `incomplete: true`.
  The list is whole only when no page says it.
- Pages show the list as it was at the first page, for up to 50 minutes. An
  older cursor is refused with `REQUEST_INVALID` and the field `cursor`:
  start again at the first page.

### Health checks

The platform checks `backlog_runs`, `queue_depth` and `lag_seconds` every 5
minutes while none is reached, and every minute while one is. `window_s` in
the event is the time since the previous check. A policy write changes the
thresholds within seconds. Reaching one emits `workflow_backlog`, `workflow_queue_full` (with
`reason: queue_depth`) or `workflow_lag` once. Going back under emits
`workflow_backlog_cleared`, `workflow_limit_cleared` (with
`limit: queue_full` and `reason: queue_depth`) or `workflow_lag_cleared`
once. Set them to hear about a backlog before a limit refuses work. Failures and limit hits are reported without any monitor
setting. See [Health events](operations.md#health-events).

Lag is how long the oldest work that could go on has waited: a step that is
overdue, or an event that waits for its run while no run holds its key. An
event counts from its arrival. When the run that held its key ends, the time
the event waited behind that run counts too. Events queued behind a run that
holds their key are not lag, and neither are runs that wait for an approval,
a signal or a timer. Watch those events with `queue_depth` and those runs
with `backlog_runs`.

A pause holds back new starts, not the alerts about the runs under way:
`backlog_runs` and `lag_seconds` still alert during a pause. Held back is only
what the pause itself causes: `silence_seconds`, since nothing starts, and
`queue_depth`, since events wait until the pause ends. A pause clears an open
`queue_depth` alert (`workflow_limit_cleared` with `limit: queue_full`), although
events still wait. A policy that is turned off sends no message.

## Shared connections

`workflow_connection` records hold connection descriptors separately from
source. Credential values stay in Secrets. You can give the Secret a new value
at any time: the next read or write uses it.
[Whoever can change that Secret](actions.md#who-the-workflow-acts-as) decides
which account the workflows act as. After you change the connection's
`host`, `kind`, `header` or `secret`, or recreate the connection or its Secret,
the next start makes a
[new release](releases.md#when-to-write-the-policy-again), which waits for its
approval when the policy requires review.

To save a connection, you must be able to read every Secret that it names,
however you write it: in the console, with the CLI, through the API or as
code. That is `secret.get` (or `secret.get.<name>`) and membership in the
Secret's resource ACL scope, if it has one. That holds for a new connection
and for any change to one. Without it, the save is refused, and the message
names the field and the Secret. Saving it
again unchanged, or only removing its `test_secret`, needs no such access.
Writing the same policy again needs no access to the connection's Secrets
either.

## Team library

The optional `workflow_library` Hive holds non-secret authoring material,
such as project templates and suite references. A library item grants
nothing. Validate generated or imported code and include it in the package.

## Manage it as code

Keep projects, locks and tests in Git, and render the `workflow`,
`workflow_policy` and `workflow_table` records in CI. Any Hive writer
deploys them. See [Multiple organizations](multi-org.md).
