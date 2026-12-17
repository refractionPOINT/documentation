---
description: Separate durable orchestration from isolated Python computation, with stable step identities and typed values.
---

# Write a workflow

A project has two kinds of code. Supported orchestration syntax in `flow.py`
compiles statically into a durable plan. Ordinary Python activity code runs only
inside a pinned, bounded runtime. The compiler does not import the project or
execute activity code while building the plan.

Use the installed toolchain's templates and generated type stubs for the exact
supported syntax. Arbitrary Python control flow is not automatically durable
or compilable. Unsupported syntax is an error at its source location.

## Stable identities and values

Give steps explicit, stable IDs. Tests, approvals, history and replay identify an
occurrence by its step ID, branch or iteration path and attempt. Changing a label
must not accidentally redefine which business operation a step represents.

Compiled plans use version 2 with an entry node, nodes and a return value.
Operands distinguish literal JSON, references with explicit JSON pointers, and
catalogued operators. They do not use the earlier `$step.field` string grammar.
Generated source maps bind locations to the exact packaged source bytes.

Schema validation rejects duplicate JSON keys, malformed Unicode and unsupported
numeric values. Represent identifiers beyond the interoperable JSON integer
range as strings. A value from a provider remains untrusted input even if its
shape is valid.

## Choose the right step

| Node | Purpose |
| --- | --- |
| `value`, `branch`, `return` | Compute bounded values, choose an edge and return a result |
| `python` | Run a declared isolated activity with typed input and a deadline |
| `read` | Fetch a declared, projected observation through the broker |
| `intent` | Construct a concrete proposed external operation |
| `approval` | Wait for decisions bound to that exact intent |
| `effect` | Submit the permitted intent through its operation adapter |
| `signal`, `sleep_until` | Wait durably for an authorized signal or time |
| `map`, `spawn`, `join` | Run bounded child work and join its outcomes |
| `subflow` | Call an independently approved, exactly pinned child workflow |
| `on_cancel`, `restore` | Track supported cleanup obligations |

The catalog defines each node's required operands and supported operators.
A node's existence does not make every external operation available: the package,
regional adapter and policy must all permit it.

## Python activities

An activity has the interface `activity(ctx, inputs)` and returns JSON. Its input
root is an object. Put ordinary computation and reusable helper functions here;
keep credentials and long-lived waits out of the activity.

A declared `ctx.read(alias, args, key=...)` asks the broker for a bounded read.
The alias fixes the permitted operation, binding, projection and call limit.
Use a stable call key for the same logical read. The activity cannot use that
channel to issue writes or arbitrary HTTP requests.

The runtime applies input, result, live-value, CPU, memory and time limits. Large
object handles, where supported, remain scoped and bounded; they are not public
URLs or a way around authority checks. Activity logs are captured only when
explicitly authorized.

## Fanout and joins

Use `map` for an array with unique stable item keys. Choose an explicit join
mode: all results, settled outcomes, or a quorum. Set concurrency within the
catalog and policy limits. The run shares its parallel-work budget across
nested scopes and children.

A `spawn` produces a handle that must reach a `join`. Define what partial
completion, timeout and cancellation mean for the business decision. A child
with an unresolved write cannot be treated as safely undone merely because its
parent stopped waiting.

## Subflow

Declare child aliases and package pins in the project. Release preparation
resolves their independently approved releases and binds the recursive closure.
Hosted tests must qualify those exact child releases. A changed descendant can
require new proof and preparation even when the parent's source is unchanged.

The child's own policy must allow a subflow start. Parent cancellation, deadlines,
current authority and required evidence constraints still apply. Subflows are
bounded by the catalog's depth and operation limits.

## Errors and retry

A retry belongs to a specific operation and outcome. Pure computation and reads
have different recovery rules from a submitted external write. Do not wrap a
write in a generic retry that creates a new business key on every attempt.

Use [destination receipts](actions.md#business-keys-and-receipts) to resolve an
uncertain write. Keep cancellation and restore obligations visible until their
outcomes are known. Test denied approvals, missing observations, partial joins
and lost replies in the same versioned suite as the normal path.
