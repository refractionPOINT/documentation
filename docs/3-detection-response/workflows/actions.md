---
description: Make external reads and writes explicit, with reviewed intents, stable business keys and destination receipts.
---

# Actions and connectors

A workflow reads from and writes to other services through **operations**,
such as `cases.create@1`. The [catalog](connectors.md) lists them. To use one:

1. Declare the operation and its connection in
   [`workflow.toml`](projects.md#connections-reads-and-effects).
2. In the policy, grant the operation in `operations`.
3. For `lc@1` and `cases@1`, set `identity` in the policy to the Secret that
   holds the API key. Do not list the alias in the profile. For `okta@1` and
   `jira@1`, set up a [shared connection](#connections).

## Reads and writes

A read is one step, `w.read`, or a `ctx.read` in an activity. The code gets
only the fields listed in the `projection`.

A write takes two or three steps:

1. `w.intent` describes the change: the operation, the target, the arguments
   and the business key. It sends nothing.
2. `w.approval` asks a person, when the operation needs it. The approval is
   valid for this change only.
3. `w.effect` checks the permissions and limits again, then sends the change.

Four operations always need an approval: `jira.sync@1`, `mail.quarantine@1`,
`okta.suspend@1` and `quota.sensor_raise@1`. Approving a release does not
approve these changes. An activity cannot send a change. It returns data, and
the flow decides.

## Business keys and receipts

The `operation_key` of an intent stops the same change from being sent twice.
Build it from the event you handle, such as the detection ID. Do not use a run
ID: a second run for the same event would then write again.

- The same key with the same request returns the first result.
- The same key with a different request is refused, and the step ends with
  `operation_conflict`.
- After the service refused a change with `conflict`, its key cannot be used
  again. Use a new key for the next proposal.
- The connection is part of the request. If you changed its `host`, `kind`,
  `header` or `secret`, or recreated it or its Secret, and wrote the policy
  again, a key used before that also ends with `operation_conflict`, even for
  the same change. The same goes for the policy's `identity`, when you name
  another Secret or recreate it. Workflows does not send the change again. Check
  the destination. If the change is still needed, use a new key.
- After a lost reply, the write may or may not have happened. Workflows never
  sends it again by itself, except `cases.create@1` (see below). The run, and
  any parent run, waits as `needs_resolution`: you have to
  [reconcile it](operations.md#reconcile-an-unknown-write).

`cases.create@1` settles a lost reply on its own. The Cases extension creates
one case per operation key, so Workflows looks the key up about 35 seconds
later, and again after 1, 2 and 4 minutes. A receipt is the original result,
and the step goes on with it. No receipt means that Workflows sends the same
change again under the same key. Meanwhile the run stays `active`, the step is
`ready` with the reason `outcome_unknown`, `next_check_ms` on the job says when
the next check is, and nobody can resolve it by hand. Only when the checks are
used up, or the run is cancelled, stops or reaches a deadline, does the step
need a person. For
every other write, check the destination yourself after a lost reply.

## Native Cases creation

`cases.create@1` creates a case using a stable operation key. Grant it and the
extension action `ext-cases/create_case`. Reading the receipt of the run's own
operation key needs no separate grant. Grant `cases.receipt@1` and
`ext-cases/get_create_case_receipt` only for a workflow that looks up receipts
itself. The identity must have the underlying Cases authority.

Declare a connection with the adapter `cases@1` in the package. It needs no
entry in the profile. The case is created in the workflow's own organization
with the policy's `identity`. If you delete and recreate the Secret of that
identity, [write the policy again](releases.md#when-to-write-the-policy-again).
A new value in it needs nothing.

A receipt proves that the case was created. It does not say whether the case
is still open: an analyst may have changed it since.

## Turn adapters off or on

`adapter.disable@1` and `adapter.enable@1` change the enabled setting of one
cloud adapter in the bound organization through `lc@1`. Use the exact record
name as both the intent target and its `name` argument. Each deliberate action
has its own operation key. The identity needs `cloudsensor.get.mtd` and
`cloudsensor.set.mtd`, alongside the workflow's normal policy grants.

Workflows never turns the adapter back on by itself. Add a second step for
that, after a `w.sleep_until` or an approval if you want one. Cancelling a
workflow after it turned an adapter off does not turn it back on. A later enable action applies the
requested setting to the adapter's current configuration; it does not restore
an earlier copy of its settings.

Each action changes only the enabled setting, and fails if somebody edits the
record at the same moment. The result identifies the adapter and requested `enabled` value. `changed: false`
means a fresh read already showed that setting; `changed: true` means the
update was acknowledged. Neither result proves the adapter is healthy or
actively collecting data.

These operations have no destination receipt lookup. An uncertain update stays
unresolved and is not automatically sent again. A later read showing the
desired setting cannot prove which caller changed it.

## Sync a linked case and Jira issue

Use this when an existing LimaCharlie case and Jira Cloud issue should share a
status change or a public note. Each run transfers one change in one direction.
You choose the trigger, direction and status mapping.

Bind `jira@1` to a shared connection using `basic` authentication and your
tenant's exact hostname under `atlassian.net`. Store the email address and API
token together in a Secret, separated by a colon. Grant the connection,
hostname and operations in policy. The policy's LimaCharlie identity also
needs access to the case. Keep credentials and comment bodies out of the event.

1. Call `jira.inspect@1` with the case number, case UUID, Jira project ID and
   issue ID. Set `origin` to `cases` or `jira`.
2. For `field: status`, supply `case_status` and `jira_status`. Include
   `transition_id` only when writing to Jira. For `field: comment`, supply
   `source_id` with the case event UUID or Jira comment ID instead.
3. Check the returned decision. Only `send` proposes a write. A `matched`
   or `echo` result needs no action. Keep `local_only` content at its source.
   Review a `conflict` on both records. For `pending`, investigate the
   outstanding operation before making a manual change.
4. For `send`, pass the original `link`, returned `plan` and stable `event_id`
   to `jira.sync@1`. Use the issue ID as the target and the event ID as the
   operation key. Obtain approval for this exact change.

Only single-paragraph plain text can transfer between public case notes and
explicitly public Jira Service Management comments. The Jira APIs must agree
on the text and visibility. Role-restricted and group-restricted comments
stay private. Sync cannot create tickets, delete comments or change visibility.

Workflows rechecks both records before writing and reads them after delivery.
Cases checks the previous update time or note edit count on the write. Jira
can still change between the last check and the write. Workflows saves the
paired IDs and revisions so a reflected update can be recognized.

For a new status sync, Workflows compares the two statuses with the last
confirmed pair. An unrelated comment or label edit between syncs does not
count as a status change. If both statuses changed, review the conflict.
If a record changes after you inspect it but before delivery, inspect it
again and approve the new plan.

An uncertain delivery blocks further writes on that pair. Workflows never
resubmits it automatically. After checking both records, an operator can
[release the hold](operations.md#release-a-hold-for-future-changes).
Existing plans then expire. Workflows keeps the link between paired comments.

**Check both sides before approving a new sync.** After you release a status
update or comment edit, Workflows compares current values until it confirms
a new write to that field. A `matched` result sends nothing and does not
restore conflict detection. If both sides change later, the plan can say
`send` instead of `conflict`. Approving it could overwrite the other edit.
Compare the latest status or comment on both records and resolve any
differences before approving the direction of the change.

If a comment creation lost its reply, the original source comment stays
blocked to avoid creating a duplicate. Other comments can sync with separate
approval.

## Review an account suspension

Use `okta@1` for an account identified by its immutable user ID. To configure
a shared connection, store the raw API token in a secret. In
`workflow_connection`, set `kind` to `api_key`, `header` to `Authorization`,
`host` to your directory hostname and `secret` to the secret reference.
The adapter supplies the `SSWS` prefix. Never put the token in a workflow
input. Use a hostname directly under `okta.com`, `okta-emea.com` or
`oktapreview.com`.

Map the package alias to the connection name in the binding profile and
in `shared_connections` in the policy. Include the hostname in `http_hosts`.
Grant `okta.user@1` and `okta.suspend@1` on that alias and in policy.
You can rotate the token at any time: put the new value in the same Secret.
After you change the connection's hostname or recreate it,
[write the policy again](releases.md#when-to-write-the-policy-again).

1. Read the user with `okta.user@1`. Check the directory ID, operator ID,
   account ID, status and revision. Only an active account other than the
   operator qualifies.
2. Create a suspension intent. Use the user ID as the target and the event
   ID as the operation key. Pass `org_id`, `principal_id`, `user_id`,
   `expected_status` set to `ACTIVE`, `expected_revision` exactly as read
   and `event_id`. Have someone who did not start the run or give it input
   review the intent; see [Who can decide](operations.md#who-can-decide).
3. After approval, the adapter checks those identities and the account
   version again. A change at the provider can still occur between this
   check and the suspension request.
4. Read the user again. Report suspension only after observing `SUSPENDED`
   in the same directory. An acknowledged request alone leaves the outcome
   unconfirmed. If the reply is lost, check the account and resolve the
   uncertain operation before making another request.

Workflows never automatically reactivates an account.

## Review an email and check quarantine

Use the three mail operations on the same `lc@1` connection. Grant
`mailsec.get` to read messages and actions. Quarantine also needs
`mailsec.act` and an approval for the exact message and request.

1. Call `mail.message@1` with the permanent `msg_uuid`. The workflow gets
   the message ID, provider, mailbox ID, verdict and update time. Email
   Security can audit this detail read even though the workflow receives
   no message body.
2. Decide what to recommend. For example, if a user clicked a malicious
   link, prioritize reviewing their sign-in activity. Supply interaction
   evidence from a trusted event. Missing evidence leaves the interaction
   unknown.
3. To propose quarantine, set the target to the message ID. Pass `msg_uuid`,
   `provider`, `mailbox_id`, the exact `updated_at` as `expected_updated_at`,
   a reason, and a stable `event_id` that also serves as the operation key.
   Set `placement` to `organization_policy`. Reviewers should check the
   organization's fallback policy before approving. The destination can
   use a folder fallback. Workflows rechecks the message before sending,
   but a mailbox change can still race the request.
4. Check `mail.action@1` with the original arguments as `request` and
   the returned `action_id`. After a lost reply, an empty action ID requests
   a bounded search for the matching audit entry. An inconclusive search
   leaves the outcome unknown. Avoid submitting a second request.

The initial response describes dispatch. Only `quarantine_observed` reports
that Microsoft confirmed the requested placement at `completed_at`. The
message may have moved since. `already_quarantined` means the message was
already there. `fallback` describes the configured folder path.
`unconfirmed` leaves placement unresolved, even when the action returned
`ok`.

## Request a sensor quota increase

Use `quota.sensor_plan@1` to check whether the organization needs more
sensor capacity. Planning requires `sensor.list` and makes no billing change.
The usual billing rules apply to a quota change. Grant `billing.ctrl` only to an identity
that should be able to request one.

For example, suppose weighted usage is 98 and the enforced quota is 100.
With `headroom` of 10, the organization needs room for 108. An `increment`
of 20 produces a proposed quota of 120. Set `ceiling` to the highest quota
you allow and `cooldown_seconds` to the minimum time between acknowledged
requests. The plan returns `limit` if one increment cannot cover the need
or would exceed the ceiling.

Only continue when the plan returns `raise`. Declare both operations on
the same `lc@1` connection. Set the `quota.sensor_raise@1` intent target to
`sensor_quota` and use the same stable source event identifier for `event_id`
and the operation key. Copy the four planning settings, `revision`, `desired`
and the observed `quota` as `expected_quota`. Get approval for that intent
before applying it. Workflows checks usage and quota again before submission.

The result reports the absolute quota `requested`. Check enforcement separately.
An exact repeat of the event can return its original acknowledgement. If a
reply is lost, further workflow increases for the organization pause. Check
the billing record before taking any manual action. A matching quota alone
cannot identify who changed it. If enforcement falls below the last
acknowledged request, the plan reports `drift`. Independent billing clients
can still change the quota.

After checking billing, an operator can [release the hold](operations.md#release-a-hold-for-future-changes).
This invalidates prior plans and starts the original cooldown again. The
last acknowledged quota stays unchanged. Read a fresh plan and obtain
new approval before requesting a new increase.

## Connections

`okta@1` and `jira@1` use a shared connection: a `workflow_connection` record
with the host, the kind of credential and a reference to a
[Secret](../../7-administration/config-hive/secrets.md). Never put the
credential itself in the record.

1. Create the Secret, then the `workflow_connection` record. Do not use the
   Secret of the policy's `identity`.
2. In the profile, map the package's alias to the record:
   `connections: {directory: main}`.
3. In the policy, grant the same pair, `shared_connections: {directory: main}`,
   and list the hostname in `http_hosts`.

The policy's own `connections` field, which describes a connection inline,
does not work with any operation of today's catalog.

To rotate the credential, put the new value in the same Secret. The next read or
write uses it, also in runs that already started, and there is nothing else to
do. After you change the
connection's `host`, `kind`, `header` or `secret`, or recreate the connection
or its Secret,
[write the policy again](releases.md#when-to-write-the-policy-again). You then
[cannot roll back](releases.md#when-a-rollback-is-refused) to a release made
before the change.

A connection record does not add a new service. Only the operations in the
[catalog](connectors.md) can use it.

### Who the workflow acts as

A workflow acts as the account whose credential is in the Secret. A new value
can belong to another account of the same host, and no policy write or review
is needed for it.

- **Jira.** Jira writes do not check the account. Anyone who can change the
  Secret of the connection decides which Jira account the workflows write as.
- **Okta.** A suspension goes out only from the account and directory that read
  the user in the plan. With a token of another account it ends as `conflict`:
  read the user again, then propose the suspension with a new operation key and
  ask for a new approval.

Give `secret.set` only to people and keys that may decide this.

## Check a connection

This runs one read of a release with its real connection and credentials:

```bash
limacharlie --oid "$OID" workflow connection check --workflow score-entity \
  --release-sha256 "$RELEASE" --connection okta --operation okta.user@1 \
  --consent --idempotency-key "$KEY"
```

The release must be live, and its package must declare that read on the
connection. You need `workflow.get`, `workflow_policy.get`, `workflow.exec`
and `workflow.evidence.get`. A successful check proves that the host answers
and accepts the credential. It does not prove that a write will be accepted.

## Restores and callbacks

No operation supports an automatic restore or a callback today. `w.on_cancel`
and `w.restore` exist in the language for operations that will. To undo a
change, add a step that makes the opposite change, such as
`adapter.enable@1` after `adapter.disable@1`. To wait for another system, use a
[signal](operations.md#send-a-signal).
