---
description: Use exact intent approvals and authenticated durable waits without granting external responses authority.
---

# People and external decisions

A workflow can wait for a person or an authenticated event without keeping a
Python process running. Keep the decision being requested concrete and separate
from the authority to apply it.

## Questions to people

Use an approval for a proposed external effect. Present the exact destination,
arguments and business key. The decision binds the pending intent and occurrence;
it does not approve all future actions that happen to share a step name.

Where the workflow needs a typed external answer rather than approval, use an
explicit signal contract and validate the answer. A signal cannot replace an
approval for a privileged write. See [Approvals and signals](operations.md#approvals).

### Notifications

A notification can direct a reviewer to the pending decision. Receiving a message
or replying in chat is not proof that the decision API accepted an approval.
Only an explicitly supported, authenticated integration can submit that decision.
Do not embed credentials or reusable decision authority in ordinary message text.

## AI answers

Treat a model's answer as an observation or proposed decision. Validate its schema,
constrain its budget and test the resulting branches. A recommendation cannot
grant itself permission to execute an effect.

An `ai_agents` policy field or an existing AI Sessions configuration does not
by itself certify a package operation. Use only a registered adapter exposed by
the regional [catalog](connectors.md). The earlier inline `ai.ask` grammar is not
a package-based operation contract.

## Private actions

Access to a private service requires an explicitly supported adapter and deployment
arrangement. Isolated Python activities do not have unrestricted access to private
networks. Do not put a private-network credential in an activity or use its broker
read channel as a generic proxy.

The earlier inline private-runner commands do not establish support for a package
operation. Confirm the adapter, authentication, network path, quotas and receipt
behavior before designing the workflow around it.

## Durable callbacks

For an operation that supports callbacks, the runtime records the expected issuer
and correlation before dispatch. A delivery must authenticate as that issuer and
match the pending callback, delivery identity, deadline and schema.

Identical redelivery is idempotent. Changed content under the same delivery
identity conflicts. Cancellation and revocation remain relevant. The generic
callback endpoint does not make synchronous native operations callback-capable.

Do not use an unauthenticated callback as a substitute for a human approval or
accept a caller-supplied success flag as a destination receipt.
