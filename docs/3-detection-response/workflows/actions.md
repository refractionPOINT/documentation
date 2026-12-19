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

Approving a release does not replace a required per-run intent approval. An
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
identity. A recreated Secret record requires rebinding.

The result distinguishes creation, replay and the resource's current state.
Receipt recovery does not imply that a case remains open or unchanged. Other
callers or analysts may subsequently modify it.

## Turn adapters off or on

`adapter.disable@1` and `adapter.enable@1` change the enabled setting of one
cloud adapter in the bound organization through `lc@1`. Use the exact record
name as both the intent target and its `name` argument. Each deliberate action
has its own operation key. The identity needs `cloudsensor.get.mtd` and
`cloudsensor.set.mtd`, alongside the workflow's normal policy grants.

These are separate actions. You choose whether to put an approval, a durable
delay or another check between them. Canceling a workflow after it turns an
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

## Request a sensor quota increase

Use `quota.sensor_plan@1` to check whether the organization needs more
sensor capacity. Planning requires `sensor.list` and makes no billing change.
An increase can affect your bill. Grant `billing.ctrl` only to an identity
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

## Connections

Keep credential values in [Secrets](../../7-administration/config-hive/secrets.md).
A profile selects named resources; the policy grants approved references.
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
