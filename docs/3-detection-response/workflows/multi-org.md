---
description: Distribute immutable Workflow packages with organization-specific bindings and durable staged promotion.
---

# Multiple organizations

Reuse a package across customers while keeping configuration, credentials,
permissions and operational state separate. A package digest is portable; a
resolved release and binding identity belongs to the organization and workflow
for which the service prepared it.

## Distribution and target bindings

Package export is explicitly bound to an authorized destination organization.
Import requires that destination's own authority and the issued transfer identity.
It verifies the content again. Distribution does not copy grants, activate a
policy or start a run.

A workflow that acts across organizations additionally needs declared target
aliases and policy grants. The target organization and its Secret-backed identity
must match the operation's destination checks. Declaring a target is not a bypass
of the target's own permissions or adapter requirements.

For customer fleets, prefer deploying the same package with each organization's
own profiles and limits. Keep Secret values outside source, manifests and rollout
checkpoints.

## Plan a fleet rollout

Freeze the target set and assign a stable operation identity. For each target,
read the current release and policy etag, record the predecessor and inspect the
desired bindings. An incomplete discovery is not an empty successful plan.

Stage the package and dependencies, then prepare releases across the intended
stage before activation. A failed preparation must stop that stage's promotion.
A source update by itself grants no authority.

Store a durable checkpoint before and after mutation boundaries. Reuse the same
operation identity and checkpoint on resume, health checks and rollback. Rebuilding
a fresh plan after a lost reply can discard the evidence needed to establish who
changed the policy.

## Promote and observe

Activate each target with its recorded etag and exact prepared release. Verify
current selection and collect health against that release. Define the required
sample count and observation criteria explicitly; no observations is not a
healthy result.

Health observations use a bounded creation interval for the exact workflow and
release, with one server snapshot across all pages. Fleet health sends the chosen
window duration; the server selects its start and end, so client clock skew does
not shift the observation interval. The entire interval must follow policy
promotion. Direct observation calls may instead supply an explicit start and end.
Only the final page supplies
complete coverage through the requested end time. Child outcomes contribute
through their parent runs. Missing pages or coverage cannot authorize the next
stage, even when a health rule explicitly permits zero runs.

The Infrastructure rollout keeps a resumable health pass and exposes the oldest
coverage time. It checks freshness again immediately before sending each new
policy write. An expired pass needs refreshed observations; a capacity refusal
requires changing the rollout pace or size rather than retrying indefinitely.

Rollouts are resumable, not atomic across organizations. Some targets can have
advanced while others remain blocked. Report those states separately rather than
claiming fleet success from a single pilot or a matching package hash.

## Interrupted changes and rollback

After an uncertain policy write, reconcile the exact selection and command.
Observing the desired release later does not prove that this rollout owns the
change. Another operator may have made it.

Recovery of already attempted writes remains possible when predecessor health
fails. Recovery reads and reconciles those attempts; it does not authorize a new
write to that target or to an untouched sibling. Owner-only status metadata can
recover the current generation without revealing a tenant whose permissions
have been removed. Reading tenant rows still requires current tenant access.

Only roll back changes attributable to the rollout and still matching its
conditional expectations. Prepare the predecessor against current authority and
verify the exact intended identity and proof. Do not overwrite unrelated edits,
new revocations, current limits or a replaced workflow record.

Recreated records, disabled or inaccessible policies, changed child releases and
changed gates require fresh evaluation. A stored checkpoint is evidence of
progress, not permanent permission to modify a tenant.

## Infrastructure as code

[Infrastructure as Code](../../5-integrations/extensions/limacharlie/infrastructure.md) and
[Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md) already manage
Hive-backed organization configuration. Keep that source of truth and use the
package release protocol for the staged operations that cannot be represented
as a blind record copy.

Desired configuration, a dry-run plan, an execution checkpoint and a release
receipt are different artifacts. Keep the latter two durable and private. Never
store credential bytes in any of them.

## Scale and cost

Page through targets rather than loading an unbounded fleet. Bound concurrent
transfers, preparation and activation; honor retry hints and tenant limits.
Avoid polling every run or tenant at a short fixed interval. Reuse immutable
package content while independently validating each organization's bindings.

Monthly starts and per-run resource limits remain organization-specific. A fleet
allocation must not silently overwrite a concurrent budget change or assume that
one customer's unused allowance authorizes another customer's work.
