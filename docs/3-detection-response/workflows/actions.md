---
description: Make external reads and writes explicit, with reviewed intents, stable business keys and destination receipts.
---

# Actions and connectors

An operation is a versioned contract for a provider interaction. A package names
the operations it needs; a binding chooses the organization resource; policy
grants the authority. A provider adapter must support the exact operation and
version in the region before it can run.

## Reads and proposed writes

A read alias declares its operation, binding, field projection and call limit.
The broker checks current authority and returns only the permitted observation.
Python computation can use that data to propose a change.

A write follows three explicit stages:

1. An **intent** names the operation, connection, target, arguments and business key.
2. An **approval**, when required, binds a person's decision to that concrete intent.
3. An **effect** submits it after current permissions and limits are checked again.

Activating a release, even a reviewed one, does not replace a required per-run intent approval. An
activity returning a proposal cannot dispatch it by itself.

## Business keys and receipts

Choose an operation key from the business event being handled. Keep it stable
across recovery, retries and equivalent reruns. A run ID or release ID is usually
a poor key: another execution of the same event would then look like a new write.

The runtime associates the key with the destination and normalized request. A
changed request must not silently adopt a receipt for another intent. For an
adapter with atomic destination receipts, recovery can look up the committed
result without sending the write again.

A timeout does not establish that a write failed. An absent receipt is also
inconclusive if the original call might still commit. Workflows keeps that
outcome unresolved instead of blindly sending a second write. See
[Reconcile an unknown write](operations.md#reconcile-an-unknown-write).

## Native Cases creation

`cases.create@1` creates a case using a stable operation key. Grant both it and
`cases.receipt@1`, together with the corresponding extension actions
`ext-cases/create_case` and `ext-cases/get_create_case_receipt`. The identity must
have the underlying Cases authority.

Declare the native `cases@1` alias in the package. It does not need a mutable
shared connection entry in the profile. The destination is the trusted
organization, bound to the approved identity's Secret reference and record
identity. If you recreate the Secret record,
[write the policy again](releases.md#when-to-write-the-policy-again).

The result distinguishes creation, replay and the resource's current state.
Receipt recovery does not imply that a case remains open or unchanged. Other
callers or analysts may subsequently modify it.

## Turn adapters off or on

`adapter.disable@1` and `adapter.enable@1` change the enabled setting of one
cloud adapter in the bound organization through `lc@1`. Use the exact record
name as both the intent target and its `name` argument. Each deliberate action
has its own operation key. The identity needs `cloudsensor.get.mtd` and
`cloudsensor.set.mtd`, alongside the workflow's normal policy grants.

Workflows never restarts the adapter automatically. You choose whether to
put an approval, a durable delay or another check between the two actions. Canceling a workflow after it turns an
adapter off does not turn it back on. A later enable action applies the
requested setting to the adapter's current configuration; it does not restore
an earlier copy of its settings.

Each action preserves unrelated metadata and uses a conditional update. The
result identifies the adapter and requested `enabled` value. `changed: false`
means a fresh read already showed that setting; `changed: true` means the
update was acknowledged. Neither result proves the adapter is healthy or
actively collecting data.

These operations have no destination receipt lookup. An uncertain update stays
unresolved and is not automatically sent again. A later read showing the
desired setting cannot prove which caller changed it. Confirm that the
region, SDK and toolchain expose matching operation versions before granting
them to a release; rebuild incompatible experimental package locks.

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
After changing the connection or rotating its secret, write the policy again to rebind it. That freezes a new release.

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

Keep credential values in [Secrets](../../7-administration/config-hive/secrets.md).
A profile selects named resources; the policy grants them. After you change a shared connection or rotate its Secret, [write the policy again](releases.md#when-to-write-the-policy-again).
Shared connections can describe a host, credential kind and Secret reference.
An OAuth token URL or API-key header is part of the reviewed destination
configuration, not an incidental display setting.

Adding a connection record does not implement a new provider operation. Check
the [operation catalog](connectors.md) before designing an integration.

## Check a connection

The connection-check operation requires source read, policy read, execute and
evidence-read permissions. It checks an approved binding with current authority;
it is not an unrestricted HTTP client. A successful check does not prove that
every write will be accepted or that its destination supports idempotency.

## Restore and callback support

Restores and asynchronous callbacks need explicit adapter support. A restore is
a durable obligation with its own ownership and precondition rules. It is not a
generic inverse of an arbitrary HTTP request.

A callback must match its precommitted issuer, correlation and delivery identity.
Neither a callback URL nor general execute permission is sufficient to complete
another job. Do not assume that an operation can use callbacks merely because
the platform exposes a callback endpoint.
