---
description: Discover the exact versioned provider operations supported by a Workflows region and package.
---

# Operation catalog

Use `GET /catalog` to inspect the operations and limits supported by the
package-based service. The SDK and toolchain expose the same contract for
validation. A provider integration also needs the trusted regional adapter,
package pin, binding and current grants.

## Native operations

| Operation | Kind | Purpose |
| --- | --- | --- |
| `sensor.get@1` | Read | Fetch the permitted sensor observation through `lc@1` |
| `adapter.disable@1` | Effect | Turn off a named cloud adapter through `lc@1` |
| `adapter.enable@1` | Effect | Turn on a named cloud adapter through `lc@1` |
| `cases.create@1` | Effect | Create a case with a business key and atomic receipt |
| `cases.receipt@1` | Read | Look up a prior keyed case creation through `cases@1` |

These are the native operations in the current package catalog. The older
inline-workflow connector list is not a list of available package operations.
A provider name in a policy or a usable API credential does not enable an
unregistered adapter.

Adapter on/off actions change configuration independently. They have no receipt
lookup or automatic restoration. See [Turn adapters off or on](actions.md#turn-adapters-off-or-on)
for permissions, composition and uncertain outcomes.

## Read an operation descriptor

The descriptor identifies the adapter and version, input and output schemas,
read or effect kind, approval requirements and receipt behavior. An effect can
name a separate lookup operation. Check all of these before relying on recovery.

Use declared aliases in source. Organization-specific resource selection stays
in the binding profile and policy. Native aliases do not require shared
connection records; other adapters can have their own binding requirements.

## Integrating another provider

Define the provider interaction before implementing workflow logic:

- What is the exact destination and credential scope?
- Which fields can a read return and which may be retained?
- What identifies the business operation across reruns?
- Can the destination atomically return or look up a receipt?
- Which failures prove that nothing was sent, and which are uncertain?
- Does it support callbacks, preconditions or conditional restore?
- What quotas, timeouts and request costs apply?

A synthetic fixture validates decisions against assumed responses. It does not
certify a provider's real idempotency, callback or restore semantics. Test the
actual adapter separately before granting it to a release. Do not route an
unsupported write through a Python activity's read channel.
