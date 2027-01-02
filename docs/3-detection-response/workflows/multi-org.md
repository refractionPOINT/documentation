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
Repeat `--target` for every recipient. Publishing to other organizations
needs a user API key or a login with `workflow.set` in every target, and
`workflow.get` and `workflow.set` in the calling organization.

```bash
rm -f batch-usa-*
split -l 2048 orgs-usa.txt batch-usa-
for batch in batch-usa-*; do
  TARGETS=()
  while read -r oid || [ -n "$oid" ]; do TARGETS+=(--target "$oid"); done < "$batch"
  HASH=$(sha256sum "$batch" | cut -c1-16)
  limacharlie --oid "$CONTROL_OID" workflow publish --project score-entity \
    --idempotency-key "score-entity-$GIT_SHA-$HASH-$JOB_RUN" "${TARGETS[@]}" --wait 600 || exit 1
done
```

The job stops at the first batch that fails, or that is not ready when the
[wait ends](releases.md#publish-the-package). Run the whole job again to retry:
it is safe to publish to an organization that already has the package.

An idempotency key covers its list of targets, so each batch needs its own.
Set `JOB_RUN` to a value that is new each time the job runs, such as the run and
attempt number of your CI. An upload ends 15 minutes after it was created:
from then on its key is refused with `STATE_CHANGED`.

The region builds and tests the package once and reuses the build for the other
batches. Publish again for each region. A target in another region is refused
before anything is uploaded. The CI job needs only `pip install limacharlie`; see
[Set up](projects.md#set-up).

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

`deploy/profile.json` maps the package's table aliases to the
`workflow_table` records:

```json
{"tables": {"runtime_config": "score-entity-flags", "entity_scores": "score-entity-scores"}}
```

`deploy/grants.json` holds the grants and the live controls:

```json
{
  "dr_rules": ["general.score-detections"],
  "activity_classes": ["small"],
  "tables": {"score-entity-flags": "read", "score-entity-scores": "write"},
  "max_active": 2000
}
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
        └── workflow-score-entity.yaml
```

`global/hives/workflow-tables.yaml` defines the tables the profile binds:

```yaml
version: 3
hives:
  workflow_table:
    score-entity-flags:
      data:
        columns: {shadow: boolean}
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

Keep one shared file as long as you can. When organizations need different
Feedback destinations, give the channel the same name in each organization
and point it to a different destination in each: the shared policy names the
channel, and each organization sends where its own channel says.

When one organization needs values of its own, render a file for it, and
include that file in place of the shared one. The rendered file holds whole
records, `package_sha256` and `profile_sha256` included. So render every
such file in the same CI step and the same commit as the shared one. A copy
that you do not render again keeps its organization on the old release. The
policy write reports no error for it: `render --check` in CI and
`fleet status --expect` after the rollout find it.

Keep only the differences, one small JSON file per organization in
`deploy/orgs/`, named by its ID:

```json
{"max_active": 50, "max_starts_per_hour": 500}
```

When the package's config schema has settings, change one with `profile`, such
as `"profile": {"config": {"threshold": 80}}`. When the shared policy has a
`monitor`, `"monitor": {"channel": "soc-emea"}` changes only its channel.

One command renders the shared file and the file of each organization:

```bash
limacharlie workflow render score-entity --project score-entity --profile default \
  --profile-file deploy/profile.json --policy-file deploy/grants.json \
  --out global/hives/workflow-score-entity.yaml \
  --org-values deploy/orgs/ --org-out 'orgs/{oid}/workflow-score-entity.yaml'
```

- An object is merged with the shared policy's, and a list or a value
  replaces it. `null` removes it. `profile` is merged with `--profile-file`
  the same way.
- All files get the same package. When one of them is wrong, nothing is
  written. Leave out `--out` when every organization has values of its own.
- The command warns with `other_package` when a folder that `--org-out`
  names holds a policy of this workflow on another package, such as a copy,
  or the file of an organization whose values you removed.
- In CI, run the same command with `--check`. It writes nothing, and fails
  when a file is not what the command would write (`not_rendered`) or such
  a policy is there. Add `--strict` to make every warning an error.
- `sync push` says so when a file has a draft and a policy of one workflow
  on different packages. The policy is the one that runs.

Live controls, such as `max_active`, `paused` or `monitor`, never make a new
release. A different `config` in an organization's profile does, and with
`require_review` each such release waits for its own review.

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

An organization that subscribed to Git Sync before it carried the Workflows
hives needs a new key once. An Owner runs
`limacharlie extension rekey --name ext-git-sync`. Without it, the sync
reports a missing permission, such as `workflow.get.mtd`, and applies only
part of the records.

Give repository writers policy access only if they should be able to grant
what the policy grants. A policy that sets `require_review` waits, in each
organization, until somebody with `workflow.approve` approves it, which can be
the person who wrote it; see [Optional review](releases.md#optional-review).

### Add a tenant

Do these steps in this order. CI can run all of them with a user API key that has
these permissions:

| Organization | Permissions |
| --- | --- |
| Control | `workflow.get`, `workflow.set` |
| New, for every step | `workflow.set`, `workflow_policy.get`, `ext.request` |
| New, to subscribe to extensions | `billing.ctrl`, `user.ctrl` |
| New, to create Secrets | `secret.set` |
| New, to configure Git Sync | `ext.conf.set` |
| New, to push without Git Sync | Read and write access to each hive you push, here `dr.list`, `dr.set`, `workflow.get`, `workflow_policy.set`, and `workflow.exec` for a D&R rule that starts a workflow |
| New, with a rule that starts a workflow in a [home organization](#send-detections-to-a-home-organization) | `dr.list`, `dr.set`, `workflow.exec`, with Git Sync too |
| Home, for such a rule | `workflow.exec` |

1. Prepare the organization. Subscribe it to `ext-infrastructure` and
   `ext-git-sync`, which uses the first one. Create every Secret that the
   shared records and `gitsync.yaml` name, including the deploy key of the
   repository, with the same record names as in your other organizations.
2. Check out the commit whose package the shared records name, publish it to
   the new organization and wait until it is delivered:

    ```bash
    limacharlie --oid "$CONTROL_OID" workflow publish --project score-entity \
      --idempotency-key "score-entity-$GIT_SHA-$NEW_OID-$JOB_RUN" --target "$NEW_OID" --wait 600
    ```

    The command succeeds only when the new organization holds the package.
    If the output has the `reason` `wait_timeout` or `unavailable`, the build goes
    on. Continue with
    `limacharlie --oid "$CONTROL_OID" workflow builds get --build-id ID --wait 600`.
    Repeat this for every package that the included files name, child
    workflows first. To add several tenants, publish once with one `--target`
    for each: a publish uses 2 of the
    [1,200 requests per hour](api.md#request-limits).
3. Commit the new `orgs/<OID>/index.yaml`, and add the organization to
   `orgs-usa.txt` so later releases reach it.
4. Turn on Git Sync in the organization and pull at once. `gitsync.yaml` is
   its [Git Sync configuration](../../5-integrations/extensions/limacharlie/git-sync.md#workflows),
   with the hives above turned on:

    ```bash
    limacharlie extension config-set --name ext-git-sync --input-file gitsync.yaml --oid "$NEW_OID"
    limacharlie extension request --name ext-git-sync --action apply --oid "$NEW_OID"
    ```

    Without Git Sync, push the same files instead:

    ```bash
    limacharlie --oid "$NEW_OID" sync push --config-file "orgs/$NEW_OID/index.yaml" \
      --hive-dr-general --hive-workflow-table --hive-workflow --hive-workflow-policy
    ```

5. Check that the workflow is `ready`:

    ```bash
    limacharlie workflow fleet status --workflow score-entity --oid "$NEW_OID"
    ```

If the records arrive before the package, the policy is refused with
`PACKAGE_NOT_SUBMITTED` and nothing runs. Publish, then pull again.

For a [home organization](#send-detections-to-a-home-organization), a new
tenant needs only two changes: its ID in `source_orgs` of the home policy, and
the D&R rule in the tenant. [Push that rule](#save-the-rule-in-each-tenant)
before step 4: Git Sync cannot create it.

When you delete an organization, take it out of `orgs-usa.txt`. A publish that
names a deleted organization is refused as a whole.

An organization does not hold a package forever; see
[How long an organization holds a package](releases.md#how-long-an-organization-holds-a-package).
In practice, every organization keeps the package its records name. You need
to publish again only to go back to a version it has not run for months.

### Release a new version

1. Merge the project change. CI computes the new `package_sha256` with
   `limacharlie workflow package-sha256`.
2. CI publishes the package to every target in each region and waits for it
   to be ready.
3. CI renders the records and commits them. Git Sync applies them on its
   schedule, or right away with
   `limacharlie extension request --name ext-git-sync --action apply --oid "$OID"`.
4. [Check the fleet](#check-the-fleet) with `--expect` and the new package.

Publish before the records reach an organization. A policy that names a
package the organization does not hold is refused, and the organization
keeps running its current release.

### Parent and child workflows in one sync

A parent's policy is refused with `CHILD_NOT_READY` (field `children.<alias>`)
while its child is not active with the package the parent pins. Git Sync and
`limacharlie sync push` write the `workflow` drafts first, then the policies,
and they activate children first: when the configuration has the parent's
`workflow` record, a child's policy is written before its parent's, at any
depth. So one push can carry a new child and its parent: the child comes
first, and the parent follows in the same push.

A Hive batch (`POST /hive`) is different: every entry is checked before any of
it is written. Write the records that a policy uses, and a child's policy, in
an earlier request.

A configuration that has the policies without the `workflow` records is
written in the order of the record names. If a new parent's name comes before
its child's, the parent is refused. Write the child's policy first with
`limacharlie hive set`, then sync again.

If the child's policy requires review, a parent that pins the child's new
package stays refused until someone approves the child's release. The versions
that ran before [go on](releases.md#while-an-update-waits-for-its-review) until
then.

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
or up to 10,000 explicit `--oid` values. You can combine a group and explicit
IDs, and without either you get every organization you can read. `--tag`
keeps the workflows whose record has that one tag, in upper or lower case,
and doesn't go with `--expect`. It needs `workflow.get` too, and leaves out
the organizations where you lack it. Filtering
happens on the server, and a policy write shows up on the next call. In the
JSON and YAML output, a row of an organization where you hold `workflow.get`
also has the `description` and `tags` of the workflow record: up to 16 tags,
and `tags_more: true` when the record has more. `--tag` looks at all of them.
They are absent for a record that an access tag hides.
Look for `blocked`,
`awaiting_review`, `unknown` and organizations still on the previous package.
A release that waits for its review because a connection, Secret or AI agent
changed has [`renewed`](releases.md#who-may-approve-an-update). Stderr names
the records, with one line for all organizations where the same records
changed.

To check a rollout, add `--expect` with the package you released:

```bash
limacharlie workflow fleet status --workflow score-entity --expect "$PACKAGE_SHA256" --all
```

Each row on another package has `behind: true`, `behind_count` counts them,
stderr names them, and the exit status is 4. An organization without the
workflow has no row. To find it, name the organizations that should have the
workflow, with `--oids FILE` or `--oid` and without `--group`. Those without
it are then in `missing` and on stderr, and the exit status is 4 too.
Otherwise stderr only says how many of those asked these are.

An organization also counts as `behind` while the update to the expected
package [waits for its review](releases.md#while-an-update-waits-for-its-review)
and `standing` names another package, because new starts there still use that
one. After the approval it is no longer behind.

The first page says which organizations the list is about. `asked` counts the
organizations of the selection where you hold the permission, also those that
did not answer. 0 means that nothing was asked, so an empty list says nothing
about any organization. `not_allowed` names the others by ID, at most 1,000,
and `not_allowed_count` counts them all. The permission is
`workflow_policy.get` for fleet status, and `workflow.run.get` for
`fleet attention` and `fleet stop-changes`.

- An ID that you name is in `not_allowed` whether it exists or not. An
  organization of a group that you cannot access at all is neither named nor
  counted.
- Later pages do not repeat the three fields. `--all` keeps those of the
  first page.
- The command says on stderr how many organizations it left out. With
  `asked: 0` it says that nothing was asked, and prints no totals.
- The lists exit with status 4 when nothing was asked, or when you named
  organizations or a group and some were left out. Over every organization
  you can access, left-out ones alone keep it at 0. `fleet stop-changes`
  exits with status 4 whenever some are left out.
- Against an older service the three fields are missing, and the command says
  that it cannot tell.
- In go-limacharlie, the three pages have `Asked`, `NotAllowed` and
  `NotAllowedCount` (`WorkflowFleetReach`).

Each row also has the `profile`, its `profile_sha256` and a `policy_sha256`.
Two organizations have the same `policy_sha256` when their policies grant the
same. It leaves out what each organization sets for itself, such as `paused`,
`max_active`, `queue`, `owner` and `monitor`. Use it only to compare: a
difference does not mean that an organization needs a write. When a child
workflow keeps this one `blocked` or `revoked`, `blocking_child` names it by
its alias. Check that child's activation next. A blocked row has
[`remedy`](releases.md#check-activation-status) when the platform can tell
what a person has to do, such as restore a Secret, correct a connection or
save the policy. stderr says it in words, once for each workflow and repair,
with the number of organizations.

While an update waits for its review in an organization, the row's `state` and
package are those of the update. `waiting_since_ms` says since when it waits, and
[`standing`](releases.md#check-activation-status) is the version that new starts
use there until the approval. Without `standing`, nothing starts there.

With `--all`, an organization whose datacenter does not answer is asked again
up to three times, then listed as `unknown` with `SITE_UNAVAILABLE`. Such an
organization is never missing from the list. If a later page fails, the
command prints the organizations it has with a `cursor` to continue from.
For the exit status, see
[Why an organization is unknown](#why-an-organization-is-unknown).

#### Why an organization is unknown

Fleet status, `fleet attention`, `fleet stop`, `fleet lift` and
`fleet stop-changes` give each organization that they could not ask the
state `unknown` with one of these reasons:

| Reason | Meaning | Send again? | Exit status of the lists | Exit status of `fleet stop`, `fleet lift` |
| --- | --- | --- | --- | --- |
| `SITE_UNAVAILABLE` | Its region did not answer, or gave no usable answer | Yes, the same request | 3 | 3 |
| `NOT_SUPPORTED` | Workflows is open there, but its region cannot answer this call yet. It may have workflows that nobody read, so never take it as all clear. After a stop, what runs there goes on. | Not right away: after the region was updated | 3 | 4 |
| `ORG_NOT_IN_REGION` | The region does not have the organization, or its deletion began | No | 3 | 4 |
| `NOT_OPEN` | Workflows is not open in its region, so nothing is missing and there is nothing to stop | No | 0 | 0 |

The lists are fleet status, `fleet attention` and `fleet stop-changes`. Status
3 says that nobody read an organization, so the list is not complete. The
lists also exit with status 4 when a list is not about what you asked for: a
later page failed, nothing was asked, or you lack the permission in some of
the organizations or the group that you named.

`fleet stop` and `fleet lift` exit with status 3 also when an organization
has no reason: nobody knows whether it worked, so send the same again. They
exit with status 4 also for `KEY_REUSED`, `LIMIT_REACHED` and where you lack
`workflow.revoke`.

When both apply, 3 wins. The command names each unknown organization on
stderr, `NOT_OPEN` ones too, also with `--quiet`.

A call for one organization answers as before: `404` in a region where
Workflows is not open, and `503` with `error_code` `unavailable` and
`reason_code` `NOT_SUPPORTED` where the region cannot do it yet. See
[Errors](api.md#errors).

In the console, the **Workflows fleet** page shows the same list. Open it with
**Workflows** in the top navigation or, if it is not there, in your profile
menu.

### Roll out from the console

Without Git, you can copy a release from one organization to others in the
console. If Git holds the records, change them there instead: the next sync
writes the version in Git over a rollout.

1. On the **Workflows fleet** page, select **Roll out to other
   organizations**. The same link is on a workflow and on a release.
2. Choose the source organization, the workflow and the release. Choose the
   destinations by organization group, by name, or with **Import a saved
   selection**.
3. Select **Compare**. Nothing is written yet. The page reads each
   destination and shows what would change, and which organizations are
   blocked or out of your reach.
4. Under **Start with**, set the size of the pilot (5 by default) and select
   **Roll out to**. This publishes the package where it is needed and writes the
   records. An enabled policy can start running at once.
5. Check the activation and health of the pilot, then select **Continue
   with**. The second step brings the total to 10% of the changes, when that is
   more than the pilot, and the last one does the rest.

The rollout runs in your browser, so keep the tab open. **Stop** starts no new
write, a request already sent can still finish, and what was saved stays. To
resume, select **Compare again**: organizations that already match are not
written again.

What is copied depends on the destination:

- **A new destination** gets the profile, the grants and the run limits of the
  release, and of the [live controls](governance.md#live-controls) only
  `max_active`, `queue` and `keep_releases`. `source_orgs`, `owner`, `monitor`
  with its `channel`, `paused` and the hourly limits are never copied: set them
  in the destination.
- **A destination that has the workflow** keeps all its own live controls, and
  `require_review` if it is set. The release replaces its package, grants and run
  limits, and the profile of the same name in its draft. Other profiles in the
  draft stay. If the destination has values of its own, read **What changes**
  before you apply. A disabled record stays disabled and shows as **Blocked**.

The records name Secrets, connections and tables, and do not contain them.
Create them in the destination first, under the same names. Otherwise the
policy is refused and the row shows **Draft only** or **Refused**.

To compare, you need `workflow.get` and `workflow_policy.get` in the source and
in each destination. To apply, you also need `workflow_policy.set` in each
destination, `workflow.set` where the package or the draft is new, and the
access that [a policy write](index.md#permissions) needs.

**Copy as configuration** copies the two records as JSON, to put in a
repository instead. The button is there only while the source's draft still holds
the release.

To roll back this way, choose the older release. When the source's draft has
moved on to another version, only organizations that ran the older release
before can return to it. The others show as **Blocked**.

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

### Stop a bad release everywhere

Git Sync writes what Git holds whenever the live record differs. So a change
made by hand to a record that Git holds lasts only until the next pull: a
pause set with `limacharlie --oid "$OID" workflow policy update NAME --paused`
(`--no-paused` ends it), or a `workflow rollback`.
An [emergency stop](governance.md#emergency-stop) is not a record in Git, so a
pull leaves it alone. Stop a bad release in this order:

1. **Stop the bad version everywhere.** `--package-sha256` covers only the
   workflows made from that package. Runs under way end at once, and new ones
   are refused.

    ```bash
    limacharlie workflow fleet stop --package-sha256 "$BAD_PACKAGE" --group "$GROUP" \
      --reason "INC-42 bad release" --dry-run
    limacharlie workflow fleet stop --package-sha256 "$BAD_PACKAGE" --group "$GROUP" \
      --reason "INC-42 bad release"
    ```

    The command prints the stop ID before it sends anything. If it fails in
    some organizations, send it again with `--stop-id` and that ID: it does
    nothing twice.

2. **Put the previous version back in Git**, with `git revert`, and let Git
   Sync apply it, or apply it at once in every organization:

    ```bash
    while read -r oid; do
      limacharlie extension request --name ext-git-sync --action apply --oid "$oid" \
        || echo "$oid" >> failed.txt
    done < orgs-usa.txt
    ```

    The previous package has another digest, so the stop does not cover it,
    and it runs again as soon as its policy is live.

3. **[Check the fleet](#check-the-fleet)** with `--expect` and the previous
   package until no organization is `behind` and every one is `ready`
   (**Active** in the console).
4. **Clean up after the bad version.** The stop takes nothing back: what the
   bad version did stays done, and hosts that it isolated stay isolated until
   someone reconnects them. With the stop ID from step 1, list what stays
   behind, the isolated hosts of all organizations first, and reconcile the
   runs in `needs_resolution`:

    ```bash
    limacharlie workflow fleet stop-changes --stop-id "$STOP_ID" --group "$GROUP" --all
    ```

The stop can stay: it covers only the bad version. Lift it with
[`fleet lift`](governance.md#lift-a-stop) once you no longer need it.

To stop new runs without a fix ready, put `paused: true` in the policy in Git
and apply it. The running ones finish. A pause set by hand with
`workflow policy update` lasts only until the next pull writes the policy from
Git again. Stop with `--workflow` instead when the running ones must end too.
A lift needs no policy write.

### After you change a shared record

A new value in a Secret needs nothing else, in any organization. The next read
or write uses it.

A changed connection, Secret or AI agent needs no policy write either, for
example a new `host` in a shared connection. In each organization, the next
start or status read makes a new release with the record as it is now. With
`require_review`, approve that release in each organization.

A few changes still stop the workflow with `STALE_REFERENCES` until each
organization's policy is written again, such as a table that was deleted and
made again. See [the full list](releases.md#when-to-write-the-policy-again). A
new column in a table is not one of them: the workflows go on. Git Sync writes
your change but skips the policy, because the policy did not change. Once the
change has reached every organization, write the policies again:

```bash
limacharlie workflow fleet save-policies --workflow score-entity --group "$GROUP" --results saved.csv
```

`fleet save-policies` writes the policy of the workflow back as it is, then
those of the workflows that start it. It shows first what it would write, and
asks; add `--yes` in a script. Run it once for each workflow that uses the
record.

- A policy with `require_review` waits for a review again. When a child waits
  for its review, its parent fails with `CHILD_NOT_READY`, or is saved with the
  warning [`child_update_waits`](releases.md#warnings-on-a-policy-that-is-taken)
  and still uses the child's version before. In both cases, approve the child,
  then run the command again with a new `--results` file.
- `--results` keeps the result of each organization in a CSV file. The same
  command with the same file goes on with those that are not `done`.
- It exits with status 0 when all is done, 3 when the result is unknown in
  some organization, and 4 when it was refused or failed in some.
- It needs `workflow.get`, `workflow_policy.get` and `workflow_policy.set` in
  each organization. An organization whose release was not affected keeps it.

At the end, [check the fleet](#check-the-fleet) for `blocked` and
`awaiting_review`.

### Rotate a shared credential

A connection reads its credential from a Secret in each organization. A new
value needs no release and no policy write: the next read or write uses it,
also in runs that already started. Over many organizations the change takes a
while, so the old and the new credential must both work until the last one is
done:

1. At the service, create the new credential. Keep the old one valid.
2. Write the new value into the Secret of each organization:

    ```bash
    limacharlie workflow fleet set-secret --name ticket-token --value-file token.txt \
      --group "$GROUP" --results rotated.csv
    ```

    `--value-file` holds one value for all organizations. `--values keys.csv`
    has one organization ID and its value on each line instead. The value is
    never an option and never printed. Write the file where only you can read
    it, and delete it when you are done. `--value-file -` reads the value from
    stdin, but then `--results` cannot go on later, because it cannot tell the
    value from another one.

    - A Secret that is not there is `not_found`, unless you add `--create`.
      One that somebody changed in the meantime is `conflict`, and is left
      alone.
    - `--results` keeps the result of each organization. The same command with
      the same file goes on with those that are not `done`.
    - It needs `secret.get.mtd` and `secret.set` in each organization.

3. [Check the connection](actions.md#check-a-connection) in a few
   organizations.
4. Once every organization is `done` in `rotated.csv`, revoke the old
   credential at the service.

Recreating the Secret or the connection record, rather than writing a new
value, makes a new release in each organization at the next start, which waits
for its approval where the policy requires review; see
[After you change a shared record](#after-you-change-a-shared-record).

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
Pushing the same records again is safe: a record that has not changed is
skipped. To write a policy again on purpose, see
[After you change a shared record](#after-you-change-a-shared-record).

## A view over all organizations

`fleet attention` lists the runs that need a person, in every organization you
can read:

```bash
limacharlie workflow fleet attention --all
limacharlie workflow fleet attention --kind waiting --workflow contain-host --group "$GROUP"
limacharlie workflow fleet attention --since 7d --all --output json
limacharlie workflow fleet attention --kind waiting_for_sandbox --all
limacharlie workflow fleet attention --kind start_limit --all
limacharlie workflow fleet attention --kind rule_fault --all
```

- `failed` are the runs that ended as a failure in the last 24 hours, or
  since `--since`, up to 30 days. A longer `--since` is refused. A run that a
  person denied is [no failure](operations.md#a-run-that-a-person-denied) and
  is not listed. `waiting` are the runs that wait for an
  approval or an answer, and `unclear` those with a change that nobody knows
  happened. These two are listed however old they are.
- A workflow whose policy was deleted or has expired is in no row and no
  count, and neither are its runs. They stay in `workflow run list`. The
  exception is `unclear`: a person must still settle such an action, and can
  without the policy. A workflow that is only turned off stays in the list.
  With a new policy of the same name, everything of the old one is back.
- A run is in one of these three kinds at a time. While a person has to settle its outcome it
  is `unclear`, not `failed`. Then it goes by how it ends: a run that
  completes is in none.
- `waiting_for_sandbox` are the runs with a Python step that has
  [waited for a sandbox](operations.md#steps-that-wait-for-a-sandbox) for more
  than 5 minutes. They go on by themselves, so they are listed and counted
  only when you ask for them with `--kind waiting_for_sandbox`. Such a run can
  also be `waiting` or `unclear`, and then has a row in both, so don't add up
  the kinds to a number of runs. The row is the top-level run, also when the
  step is in a child run. Its `waiting_since_ms` is since when its step that
  has waited longest waits. `--longest-wait` lists the run that has waited
  longest first. An organization with more waiting steps than one
  list reads is in `incomplete`, as for the two lists below.
- `start_limit` lists workflows, not runs: their alerts, or their
  [starts that wait for a place](triggers.md#starts-that-wait-for-a-place),
  wait to start a run, or were lost in this clock hour or the one before and
  never will. Such a
  row has `limits`, with the same entries as `starts_waiting_for_limit` in
  [health](operations.md#numbers), which say what holds or held them; the
  [table of causes](triggers.md#alerts-above-an-hourly-limit) says what to do.
  It has no `run_id`, `release_sha256` or `state`. `at_ms` is the earliest
  `since_ms` of its entries, about since when the first start waits. When
  nothing waits any more, it is when the last one was lost. A limit itself
  need not be reached. These rows too are listed
  and counted only when you ask for them with `--kind start_limit`. Beside
  that count, `start_limit_lost` says how many of these workflows lost starts
  in this clock hour or the one before. The others only have starts that
  wait, which can still begin.
- `rule_fault` lists workflows too: starts of D&R rules that
  [didn't fit them](triggers.md#fields-that-can-be-missing) began no run, in
  this clock hour or the one before. Such a row has `rule_faults`, as in
  [health](operations.md#numbers), and otherwise the fields of a
  `start_limit` row. `at_ms` is when the first of these starts came, so the
  row keeps its place while the rule goes on failing. It goes by itself one
  to two hours after the last such start. These rows too are listed and
  counted only when you ask for them with `--kind rule_fault`.
- Counts stop at 100 for each kind and organization. `at_least` says that
  there may be more than the count, also with a count of 0.
- Each row has the organization, the workflow, the top-level run and its
  `subject`, or else its host. A run whose child failed or waits is listed
  too. A `failed` row has `reason`, the code of why the run ended, its
  `detail_code` when there is one, and the run's
  [`failed_at`](operations.md#run-states), the step where it failed, also
  where `reason` is left out. For a
  `waiting` run, `expires_at_ms` is when the first of its waits
  ends without an answer, and `waiting_since_ms` when the oldest of its waits
  that still go on began.
- A `waiting` or `unclear` row has `waits_for`: everything that its run waits
  for a person with, each once. It has one of `approval_on_caller` (you may
  decide one of its approvals), `approval_on_others` (you may decide none)
  and `approval` (nobody can tell), then `answer`, `signal`, `outcome` and
  `unknown`. Show a row with `approval` to yourself too: the counts below
  count it in `approval_on_caller`. A `waiting` row always has it. An `unclear` row can lack the
  whole field, when its other waits could not be read in time. When there,
  `waits_for` is never empty, and that of an `unclear` row always has
  `outcome`. The row's `state` names only one of the waits, and stays
  `signal` for an answer.
- Where you have `workflow.approve` and may see the content of the run, a
  `waiting` or `unclear` row also has `deciders` and `deciders_more`, as in
  the `pending_approvals` of `workflow run list`: who may decide the approval
  of the run that ends first. They are absent when
  no policy lists who may decide, or none could be read. Rows have both
  fields also without the counts.
- With the counts, `waiting_for` says what the `waiting` runs wait for:
  `approval`, `answer` (a question to a person, named in the policy's
  `monitor.questions`), `signal` (which another system may send) and, when
  there are any, `unknown`. Each stops at 100. A run with two kinds of wait
  counts in both, so they can add up to more than `waiting`. Nobody can tell
  what an `unknown` wait is for, so it may need a person: count it when you
  show how many runs need one. `approval_on_caller` and `approval_on_others`
  split `approval` as
  [`--waits-on`](operations.md#runs-that-failed-or-wait-for-a-person) does: an
  approval of which nobody can tell whether it is yours counts as yours.
  Together they are `approval`, except where a count stopped at 100.
- `unclear_waiting_for`, beside the count of `unclear`, says the same about
  those runs: what they wait for beside their outcome. A run is never in
  both, so `approval` of the two together is how many runs wait for an
  approval. It is absent when it could not be read.
- When the region of an organization does not answer, the command asks again
  for some seconds. Then it names the organization in `unknown` and exits
  with status 3, because its rows are missing. For the other reasons, see
  [Why an organization is unknown](#why-an-organization-is-unknown).
- `--ends-first` lists what waits, the wait that ends first at the top.
  `--by-workflow` lists one row for each workflow that failed in an
  organization: its newest failed run, with their number in `runs`, which
  stops at 100 (`runs_at_least`). For these lists a region reads a bounded
  number of runs. An organization with more is in `incomplete`: its rows
  are right, but others may be missing, also one that belongs at the top.
  stderr names it, and the exit status is 4. The same list with `--oid` for
  that organization alone reads more.
- It needs `workflow.run.get` in each organization. Name the organizations
  with `--group`, `--oid` or `--oids FILE`. Without them it covers every
  organization you can access. `--all` follows every page.
- An organization where you lack `workflow.run.get` is in `not_allowed`, not
  left out. Check `asked` before you read an empty list as all clear; see
  [Check the fleet](#check-the-fleet).

`fleet status --health` adds to each row the workflow's last run
(`last_run_ms`, `last_state`, and when it ended without succeeding,
`last_reason` and `last_failed_at`, the step where it failed), its `open_alerts`,
and `connection_problems` when
connections to outside services
[can't sign in](operations.md#numbers). It also adds
`day_counted_since_ms`, `starts_last_day` and `failures_last_day`, the same
numbers as in [health](operations.md#numbers). Zero means that nothing started
or failed. A page reads a fixed number of hourly counters. Where busy
workflows with hourly limits have more, a row has `last_day_at_least`: there
may be more of both than it says, also with a 0. For the exact numbers, ask
for fewer workflows at once, or read the workflow's health. A row without
these numbers has `health_withheld`, has the state
[`unknown`](#why-an-organization-is-unknown), was read without `--health`, or
its counters could not be read: show no number then. Without
`workflow.run.get` in an organization, the row has `health_withheld`.
`health_unsupported` means that the region cannot tell yet, so a missing last
run does not mean that the workflow never ran. A row with `stop` is a workflow
that an [emergency stop](governance.md#emergency-stop) holds.

<!-- Screenshot: the Needs attention list of all organizations in the console, once the console page is final. -->

A workflow can point people to this view with
[`notify.fleet@1`](actions.md#notify-a-person).

- Each organization writes [health events](operations.md#health-events), such
  as `workflow_run_failed` and `workflow_run_unclear`, into its `deployment`
  stream. Deploy an [output](../../5-integrations/outputs/index.md) with `stream: deployment` to
  every organization with the rest of your IaC, and send them all to one
  place, such as your SIEM or a webhook. This is the way to see failures,
  runs that wait for a person (`needs_resolution`) and refused starts of
  every organization in one place, as they happen.
- A workflow that never starts sends no event. Set `monitor.silence_seconds`
  in its policy when it should start regularly. For a workflow that waits for
  a rare event, compare `starts_last_hour` of `health list` across
  organizations instead.

## Send detections to a home organization

A tenant organization's D&R rule can start a workflow in a home
organization in the same region. The home workflow batches and scores
detections from every tenant, with the tenant recorded on each run.

In each tenant organization, add `org` to the action:

```yaml
detect:
  target: detection
  op: exists
  path: priority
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

The rule matches only detections with a `priority`, which the action reads.
A detection without a hostname still fails this action, because `key` has
nothing to use. See [Fields that can be missing](triggers.md#fields-that-can-be-missing).

In the home organization, list the tenants and the rule name in the policy:

```yaml
version: 3
package_sha256: <package_sha256>
profile: default
profile_sha256: <profile_sha256>
dr_rules: [general.score-detections]
activity_classes: [small]
tables: {score-entity-flags: read, score-entity-scores: write}
source_orgs:
  - 7e41e07b-c44c-43a3-b78d-41f34204789d
  - a326700d-3cd7-49d1-ad08-20b396d8549d
max_events_per_source_hour: 50000
max_active: 20000
```

- `org` is a literal organization ID, never a template, so the save can be
  checked. Whoever saves the rule needs `workflow.exec` in the home
  organization as well as in the tenant. See
  [Save the rule in each tenant](#save-the-rule-in-each-tenant).
- `source_orgs` holds up to 10,000 organization IDs and never the home
  organization itself. It is a live control: adding a tenant is one list edit
  and creates no new release or review. Whoever adds one needs read access
  to the Secrets, connections and tables the policy names.
- The platform stamps the source organization from the rule's own
  organization, never from rule content. The flow reads it as
  `trigger.get("source_oid")`, and each run records it.
- A key is scoped to its source organization, so `ws1` in two tenants makes
  two batches.
- `max_events_per_source_hour` caps the events of each source organization
  per hour, so one tenant cannot use up the workflow's whole
  `max_events_per_hour`. A tenant's alerts above it wait for room, up to
  `max_start_delay_seconds`, and the other tenants go on; see
  [Alerts above an hourly limit](triggers.md#alerts-above-an-hourly-limit).

**Same region only.** Home and tenant must be in the same region. The home
organization's datacenter refuses any other with `ORG_NOT_IN_REGION`, so the
start and its runs stay in the region. What the steps send elsewhere depends on the
steps: Cases and notifications run in the United States. See
[Where data runs](index.md#where-data-runs). Keep one home
organization per region. A separate staging home organization keeps staging
runs out of the limits, queues and history of production.

When the home side refuses a start (the tenant is not in `source_orgs`, the
rule is not in `dr_rules`, the wrong region, a paused workflow, a limit that
refuses, or an alert that waited above an hourly limit until it expired),
the tenant organization receives a `workflow_trigger_refused` event in its
`deployment` stream with `home_oid`, `workflow`, `rule` and `reason`, at most
once per rule and reason per minute. `reason` is `SOURCE_NOT_ALLOWED`,
`RULE_NOT_ALLOWED`, `ORG_NOT_IN_REGION` or `QUEUE_FULL` when it is about the
rule, its organization or the queue, and `START_TOO_OLD` for an alert that
expired while it waited. A start that lacks an input the workflow requires,
or its `key`, gets `INPUT_INVALID` with `inputs_missing` or `key_missing`, as
in [Fields that can be missing](triggers.md#fields-that-can-be-missing). Expired alerts come in one event per workflow, rule
and reason, with `count`. Anything else, such as a paused
workflow, shows only the error code, for example `denied` or
`budget_exceeded`: the tenant does not see the home organization's policy.
Limit refusals also produce a `workflow_limit_reached` event in the home
organization.

For chargeback, list one tenant's runs with
`limacharlie workflow run list --workflow score-entity --source-oid OID`, and
read the runs and events of every tenant for a month with
[`workflow usage --by source`](governance.md#usage-by-source-organization).

### Save the rule in each tenant

Save a rule that has `org` with `limacharlie` 5.27.0 or later, signed in with
`limacharlie auth login` or with a
[user API key](../../7-administration/access/api-keys.md#user-api-keys). The
person needs these permissions:

| Organization | Permissions |
| --- | --- |
| Tenant | `ext.request`, `dr.list`, `dr.set`, `workflow.exec` |
| Home | `workflow.exec` |

The check stops an administrator of a tenant from sending events to your home
workflow by editing a rule. An organization API key works in one organization
only, so it can never save such a rule. Neither can Git Sync, which writes with
a key of the tenant, or the D&R rule editor in the console. The Python SDK can,
from the same version on.

Push the rule from CI, for one tenant:

```bash
limacharlie --oid "$NEW_OID" sync push --config-file "orgs/$NEW_OID/index.yaml" --hive-dr-general
```

Or for all of them, after you change the rule:

```bash
rm -f failed.txt
while read -r oid || [ -n "$oid" ]; do
  limacharlie --oid "$oid" sync push --config-file "orgs/$oid/index.yaml" \
    --hive-dr-general < /dev/null || echo "$oid" >> failed.txt
done < orgs-usa.txt
[ ! -s failed.txt ]
```

The last line fails the job when a push failed. `failed.txt` lists those
organizations. You can run the job again: a push skips the rules that have not
changed.

Git Sync can manage the same files, this rule included. It skips a rule that is
already saved with the same content, and applies everything else. Push before
Git Sync pulls the commit. If Git Sync comes first, it refuses the new or
changed rule, sends an `apply_failed` event that names it, and applies the
other records. After your push, the next sync succeeds.

## Limits

| Limit | Value |
| --- | --- |
| Targets per publish | 2,048, same region |
| Organizations per fleet status call | 10,000 explicit OIDs, a group, or both; 2,048 per page |
| Stops in force per organization | 200 |
| Stops of different targets per organization within 120 days, lifted ones included | 1,000 (a stop of everything is never refused) |
| `source_orgs` per policy | 10,000 |
| Active runs per workflow | 50,000 |
| Starts per hour | 1,000,000 |
| Keyed events per hour | 5,000,000 |
| Keyed events per source organization per hour | 1,000,000 |

Monthly run budgets stay per organization and per workflow; see
[Monthly run limits](governance.md#monthly-run-limits).
