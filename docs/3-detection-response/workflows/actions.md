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
