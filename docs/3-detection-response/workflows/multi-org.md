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

Use **Tools** and then **Fleet** in Workflows, or call the Infrastructure
extension's `workflow_rollout` action. You need `ext.request` in the
organization where you call the extension and access to the resources in
each target. The rollout updates existing deployments. For a new target,
[activate its first release](releases.md) before including it in a rollout.

1. **Plan** the target list and stages. Specify the workflow, desired artifact,
   each target's profile and the artifact you expect to replace. Keep the
   operation ID. Check every page for missing packages, permission errors
   and unexpected changes.
2. **Stage** the package and candidates. If you distribute the package from
   another organization, authorize the transfer on both sides. Staging leaves
   the active policy in place.
3. Test, prepare and review the release for each target. Check its bindings
   and grants. Record each policy's etag and `sys_mtd.write_version` together.
4. Select **Freeze reviewed approvals** for each page. Supply the approved
   profile, release digest, proof digest, revision, policy etag and
   `expected_version` for each target on that page. Check every frozen page
   before promoting. A discovery plan alone cannot authorize writes.

Keep the operation ID, generation, rollout and plan digests, and write receipts
with your deployment records. Use **Status** to check progress and **Resume**
to continue the same operation after an interruption.

## Promote and observe

Select **Promote** for the first stage. Each write checks the recorded etag
and write version. Keep the returned `record_id`, `etag` and `write_version`.
Check each target's current release. Use **Health** to evaluate a configured
observation window before advancing. Set a positive minimum run count when
you need evidence of actual runs.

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

Use [Infrastructure](../../5-integrations/extensions/limacharlie/infrastructure.md#workflows-packages)
for package candidates, shared resources and reviewed policies. Keep
`workflow_policy` out of ordinary pushes when a fleet rollout owns promotion.

[Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#workflows-packages)
can manage other settings alongside your project. Leave its inline workflow
switches off for packages. Keep approvals, checkpoints and write receipts
private and separate from the desired configuration.

## Rollout limits

Page through targets rather than loading an unbounded fleet. Bound concurrent
transfers, preparation and activation; honor retry hints and tenant limits.
Avoid polling every run or tenant at a short fixed interval. Reuse immutable
package content while independently validating each organization's bindings.

Monthly starts and per-run resource limits remain organization-specific. A fleet
allocation must not silently overwrite a concurrent budget change or assume that
one customer's unused allowance authorizes another customer's work.
