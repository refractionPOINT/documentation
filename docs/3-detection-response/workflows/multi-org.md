---
description: Deploy one workflow to thousands of organizations from Git, check which release each runs, and send detections from many organizations into one home organization.
---

# Multiple organizations

Workflows has two patterns for service providers. Use either or both.

- **Deploy everywhere.** The same workflow runs in every customer
  organization, each with its own configuration, credentials, limits and
  run history. You publish once per region and write the same two Hive
  records into each organization from Git.
- **Home organization.** Tenant organizations send their detections to one
  workflow in a home organization, which batches, scores and acts on them
  centrally. The home policy lists which organizations may send.

Both are plain Hive records, so they deploy with the tools you already use
for D&R rules and outputs.

## Deploy everywhere

### Publish once to every organization

One upload delivers a package to up to 2,048 organizations in a region.
Repeat `--target` for every recipient. The API key needs `workflow.get` in
the calling organization and `workflow.set` in each target.

```bash
TARGETS=()
while read -r oid; do TARGETS+=(--target "$oid"); done < orgs-usa.txt
limacharlie --oid "$CONTROL_OID" workflow publish --project score-entity \
  --idempotency-key "score-entity-$GIT_SHA-usa" "${TARGETS[@]}" --wait 600
```

The region builds and tests the package once. Publish again for each
region, and in batches of 2,048 for larger fleets: the region verifies the
bytes and reuses the build. A target in another region is refused before
anything is uploaded.

### Keep the records in Git

The records are identical in every organization that uses the same
profile: `package_sha256` and `profile_sha256` depend only on the project
and the profile, never on the organization. Render them once in CI and
include the file from every organization.

```bash
limacharlie workflow render score-entity --project score-entity --profile default \
  --profile-file deploy/profile.json --policy-file deploy/grants.json \
  --out global/hives/workflow-score-entity.yaml
```

```text
.
├── global
│   └── hives
│       ├── dr-general.yaml
│       ├── workflow-tables.yaml
│       └── workflow-score-entity.yaml
└── orgs
    ├── 7e41e07b-c44c-43a3-b78d-41f34204789d
    │   └── index.yaml
    └── a326700d-3cd7-49d1-ad08-20b396d8549d
        ├── index.yaml
        └── workflow-policy.yaml
```

`global/hives/workflow-tables.yaml` defines the tables the profile binds:

```yaml
version: 3
hives:
  workflow_table:
    score-entity-flags:
      data:
        columns: {shadow: boolean, threshold: number}
        ttl_seconds: 0
        max_records: 64
      usr_mtd:
        enabled: true
    score-entity-scores:
      data:
        columns: {score: number}
        ttl_seconds: 604800
      usr_mtd:
        enabled: true
```

Each organization's `index.yaml` includes the shared files. Tables come
before the workflow records that bind them:

```yaml
version: 3
include:
  - ../../global/hives/dr-general.yaml
  - ../../global/hives/workflow-tables.yaml
  - ../../global/hives/workflow-score-entity.yaml
```

To change one organization's live controls, include a file of its own after
the shared one. The later file wins for the whole record, so copy the full
policy and change only the live controls, for example a lower `max_active`
or `paused: true`. Live controls never create a new release.

Turn on the Workflows hives in each organization's Git Sync configuration:

```yaml
sync_hives:
  dr-general: true
  workflow_table: true
  workflow: true
  workflow_policy: true
```

The next pull writes the records. Writing the enabled policy activates the
release in that organization, with no other call. The API checks each
policy write, and Git Sync reports a refused record in an `apply_failed`
event with its reason, field and message (for example
`PACKAGE_NOT_SUBMITTED` on `package_sha256` when the package was not
published to that organization). Alert on `apply_failed` with a
D&R rule. See [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#workflows).

Give repository writers policy access only if they should be able to grant
what the policy grants. A policy that sets `require_review` waits, in each
organization, for a reviewer with `workflow.approve` who did not write it;
see [Optional review](releases.md#optional-review).

### Release a new version

1. Merge the project change. CI computes the new `package_sha256` with
   `limacharlie workflow package-sha256`.
2. CI publishes the package to every target in each region and waits for it
   to be ready.
3. CI renders the records and commits them. Git Sync applies them on its
   schedule, or right away with
   `limacharlie extension request --name ext-git-sync --action apply --oid "$OID"`.
4. Check the fleet.

Publish before the records reach an organization. A policy that names a
package the organization does not hold is refused, and the organization
keeps running its current release.

To stage a rollout, keep one rendered file per ring, such as
`global/hives/workflow-score-entity-canary.yaml` and
`global/hives/workflow-score-entity.yaml`, and include the canary file from
the canary organizations. Promote by updating the main file once the canary
looks healthy in fleet status and [health events](operations.md#health-events).

### Check the fleet

```bash
limacharlie workflow fleet status --workflow score-entity --all
limacharlie workflow fleet status --package "$PACKAGE_SHA256" --group "$GROUP_ID" --all
```

Fleet status lists, for each organization you can read with
`workflow_policy.get`, the workflow's state, release, package, author and
when it was selected. Filter by workflow, package, [organization group](../../7-administration/access/user-access.md)
or up to 256 explicit `--oid` values. Filtering happens on the server, and a
policy write shows up on the next call. Look for `blocked`,
`awaiting_review`, `unknown` and organizations still on the previous package.

With `--all`, an organization whose datacenter does not answer is asked again
up to three times, then listed as `unknown` with `SITE_UNAVAILABLE`. It is
never left out, and the command still exits with status 0. If a later page
fails, the command prints the organizations it has with a `cursor` to
continue from, and exits with status 4.

In the console, the Workflows fleet page shows the same list.

### Roll back the fleet

Revert the commit in Git. The next sync writes the previous policy in each
organization, which selects the retained release with no upload or build.
Each policy keeps its last `keep_releases` releases (default 10).

To roll back one organization, include a file of its own after the shared
one, as above, with both records as they were at the older version. Do not
rely on `limacharlie workflow rollback` here: it changes only the live
policy, and the next pull writes the version in Git back. In an emergency,
run it and commit the matching change to Git before the next pull. See
[Roll back](releases.md#roll-back).

### Infrastructure extension

The [Infrastructure extension](../../5-integrations/extensions/limacharlie/infrastructure.md#workflows)
pushes the same records without Git Sync. Select the Workflows hives in
`options.sync_hives`:

```json
{
  "action": "push",
  "config": "<the rendered YAML>",
  "options": {
    "sync_hives": {"workflow_table": true, "workflow": true, "workflow_policy": true}
  }
}
```

A push can fail after some records were written. Read the error, which
names each refused record, the reason, the field and what is allowed, then
fix the cause and push again.
Pushing the same records again is safe: an equal policy selects the same
release.

## Send detections to a home organization

A tenant organization's D&R rule can start a workflow in a home
organization in the same region. The home workflow batches and scores
detections from every tenant, with the tenant recorded on each run.

In each tenant organization, add `org` to the action:

```yaml
detect:
  target: detection
  op: exists
  path: cat
respond:
  - action: start workflow
    workflow: score-entity
    org: 3d9f0c1e-5b7a-4c2d-9e8f-1a2b3c4d5e6f
    key: '{{ .routing.hostname }}'
    delay: '{{ if ge .priority 4 }}0s{{ else }}15m{{ end }}'
    flush: '{{ if ge .priority 4 }}true{{ end }}'
    inputs:
      detect_id: '{{ .detect_id }}'
      priority: {$path: priority}
```

In the home organization, list the tenants and the rule name in the policy:

```yaml
version: 3
package_sha256: <package_sha256>
profile: default
profile_sha256: <profile_sha256>
dr_rules: [score-detections]
source_orgs:
  - 7e41e07b-c44c-43a3-b78d-41f34204789d
  - a326700d-3cd7-49d1-ad08-20b396d8549d
max_events_per_source_hour: 50000
max_active: 20000
```

- `org` is a literal organization ID, never a template, so the save can be
  checked. The rule's writer needs `workflow.exec` in the home organization
  as well as in the tenant. An MSSP key that covers both passes.
- `source_orgs` holds up to 10,000 organization IDs and never the home
  organization itself. It is a live control: adding a tenant is one list edit
  and creates no new release or review. Whoever adds one needs read access
  to the Secrets, connections and tables the policy names.
- The platform stamps the source organization from the rule's own
  organization, never from rule content. The flow reads it as
  `trigger.get("source_oid")`, and each run records it.
- A key is scoped to its source organization, so `ws1` in two tenants makes
  two batches.
- `max_events_per_source_hour` keeps one noisy tenant from starving the
  others.

**Same region only.** Home and tenant must be in the same region. The home
organization's datacenter refuses any other with `ORG_NOT_IN_REGION`, and
no data leaves the region. Keep one home organization per region. A separate
staging home organization keeps staging traffic from competing with
production.

When the home side refuses a start (the tenant is not in `source_orgs`, the
rule is not in `dr_rules`, the wrong region, a paused workflow or a limit),
the tenant organization receives a `workflow_trigger_refused` event in its
`deployment` stream with `home_oid`, `workflow`, `rule` and `reason`, at most
once per rule and reason per minute. `reason` is `SOURCE_NOT_ALLOWED`,
`RULE_NOT_ALLOWED`, `ORG_NOT_IN_REGION` or `QUEUE_FULL` when it is about the
rule, its organization or the queue. Anything else, such as a paused
workflow, shows only the error code, for example `denied` or
`budget_exceeded`: the tenant does not see the home organization's policy.
Limit refusals also produce a `workflow_limit_reached` event in the home
organization.

For chargeback, list one tenant's runs with
`limacharlie workflow run list --workflow score-entity --source-oid OID`, and
read the runs and events of every tenant for a month with
[`workflow usage --by source`](governance.md#usage-by-source-organization).

## Limits

| Limit | Value |
| --- | --- |
| Targets per publish | 2,048, same region |
| Organizations per fleet status call | 256 explicit OIDs, or a group |
| `source_orgs` per policy | 10,000 |
| Active runs per workflow | 50,000 |
| Starts per hour | 1,000,000 |
| Keyed events per hour | 5,000,000 |
| Keyed events per source organization per hour | 1,000,000 |

Monthly run budgets stay per organization and per workflow; see
[Monthly run limits](governance.md#monthly-run-limits).
