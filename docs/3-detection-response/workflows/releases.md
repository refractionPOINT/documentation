---
description: Publish a package once per region, activate it by writing two plain Hive records, check activation status, review optionally and roll back with one write.
---

# Publish and activate

Deploying a workflow takes two steps:

1. **Publish** the project once per region. The region builds and tests it
   and grants the package to the organizations you name.
2. **Write** two Hive records, `workflow/<name>` and `workflow_policy/<name>`,
   with any tool that writes Hive records. Writing the enabled policy is the
   activation.

There is no prepare, apply or confirmation call. Review is optional and off
by default.

## Publish the package

```bash
limacharlie --oid "$OID" workflow publish --project score-entity \
  --idempotency-key "$KEY" --wait 600
```

`publish` needs `workflow.get` and `workflow.set`. It uploads the project
bytes and every locked wheel once, then waits until the region has built the
package, run its JSON suite and granted it. It prints `package_sha256`, which
the records use, and `artifact_sha256`, which names one built package.

Run `limacharlie workflow test` before you publish. The region's build starts
at most 64 activities across the whole suite, and `workflow test` counts them
on your machine; see [The regional build gate](testing.md#the-regional-build-gate).

- **Targets.** Without `--target`, only your organization receives the
  package. To publish to several organizations in one upload, repeat
  `--target OID` for **every** recipient, including your own organization if
  it needs the package. A publish takes up to 2,048 targets in the same
  region, and the caller needs `workflow.set` in each. Publishing to other
  organizations needs a user API key or a login. Publish once per region for
  organizations in other regions.
- **Build once per region.** The region keys the build and test result by
  package digest. When another organization already published the same
  bytes, the region verifies your upload and reuses the result without
  building again.
- **Waiting.** `--wait 0` returns the build receipt at once. While it waits,
  the CLI asks again when an answer is lost, and asks less often the longer
  it waits. If the wait ends before the build, the command exits with status
  4 and prints the `build_id` and a `reason`: `wait_timeout` (the time is
  up), `unavailable` (the last requests got no answer) or `limit_reached`
  (the limit for reads was still reached at the end, with the service's text
  in `message`). The build goes on: read the same build again later, and do
  not publish again. Continue with
  `limacharlie --oid "$OID" workflow builds get --build-id ID --wait 600`.
  A build that did not succeed also exits with status 4, but its `state` is
  `failed` or `cancelled`.
- **Builds the platform runs again.** If a build loses its sandbox, or its
  package can't be stored, because of a problem on the platform's side, the
  build runs again by itself, at most three times in all, within the build's
  deadline. The build stays `building` while it waits. A compile error or a
  failed test is the build's result and is not run again. A compiler that
  runs over its 15 seconds says nothing about the source, since the host may
  be busy: the build tries 3 times in all, a minute or two apart, then fails
  with `timed_out` and a message that says so.
- **Interrupted uploads.** Repeat the identical command, with the same
  project, targets and idempotency key, while the upload slots are valid.
  The service checks the size and digest of every uploaded object.
- **Children.** Publish locked child workflows first, to the submitting
  organization and every recipient.
- **A new key for a new request.** The key covers the project and the list of
  targets. Use a new key when either changes, and when you publish the same
  package again after an organization [stopped holding it](#how-long-an-organization-holds-a-package).
  A key is 1 to 128 characters.

Publishing needs no settings and no toolchain. The CLI uploads only to
`https://storage.googleapis.com` and does not use a proxy for it, so the
machine needs direct access to that host and to the API. The upload carries no
API credentials.

Publishing leaves Hive unchanged. Nothing runs until a policy selects the
package.

### How long an organization holds a package

An organization holds a delivered package while one of these is true:

- Its `workflow` record names the package.
- A release uses it: a release in the policy's history (`keep_releases`), or
  one that a run used in about the last 2 months.
- Something else needed it in the last 31 days, such as a publish of it or
  of a parent, a test run or a read of the drafts.

After that, a policy that selects it is refused with `PACKAGE_NOT_SUBMITTED`,
which says that the package may have been removed. A test or a download is
refused with `NOT_FOUND`, and its sentence says that nothing had used the
package for at least 31 days and no draft named it. Publish the same commit again with a **new** idempotency
key. The old key is refused with `STATE_CHANGED`.

### Publish many packages at once

An organization can publish many packages at the same time, for example from
a CI job. Its requests take turns. A request that finds no turn is refused
with 503 `unavailable`, `CAPACITY_BUSY` and a `retry_after_ms`, and nothing
is built. Send the same request again after `retry_after_ms`, with the same
idempotency key.

- At most 16 builds of an organization are queued or running at a time.
- A build can wait up to 12 hours for its turn, and the wait takes nothing
  from its own time. After 12 hours it fails with `queue_expired`, and its
  message says whether it ever started: publish again with a new key.
  `timed_out` is a build that ran and did not end in its time.
- When the source does not compile, the build names each mistake with its
  `code`, a `message`, a `hint` and the place in the file or the suite, as
  `limacharlie workflow validate` does; see
  [Compile diagnostics](language.md#compile-diagnostics). The sentences are
  fixed, so where `validate` names a value of your code, the build leaves it
  out. Run `validate` to see it.
- An upload ends 15 minutes after it was created, also when it was built.
  Its key is then refused with `STATE_CHANGED`: publish again with a new key.
- The builds of one hour have an allowance. Once it is used, queued builds
  wait for the next hour. A suite that uses up the rest fails its build with
  `budget_exceeded`, and then the upload and test requests can answer the
  same. Publish again in the next hour.
- Publish a child package before its parents. A parent is refused with
  `CHILD_PACKAGE_MISSING` until its child is published.

## The two records

```yaml
version: 3
hives:
  workflow:
    score-entity:
      data:
        version: 3
        package_sha256: <package_sha256 from publish>
        profiles:
          default:
            tables:
              runtime_config: score-entity-flags
              entity_scores: score-entity-scores
      usr_mtd:
        enabled: true
  workflow_policy:
    score-entity:
      data:
        version: 3
        package_sha256: <package_sha256 from publish>
        profile: default
        profile_sha256: <digest of the default profile>
        allow_manual: true
        dr_rules: [general.score-detections]
        activity_classes: [small]
        tables: {score-entity-flags: read, score-entity-scores: write}
        max_active: 2000
        queue: {max_per_key: 1000, max_total: 100000, ttl_seconds: 86400}
      usr_mtd:
        enabled: true
```

**`workflow/<name>`** is the draft. It names the package and up to 32
named profiles. A profile holds non-secret `config` (checked against the
package's config schema), and maps the package's aliases to this
organization's resources: `connections`, `tables`, `targets` and
`children`. Credentials stay in Secrets and are referenced by name.
Editing the draft alone never changes what runs. A profile is at most
64 KiB, and the whole record at most 3 MiB.

A `config` key cannot have the name of a policy field, such as `identity`,
`owner`, `limits` or `source`, and neither a key nor a value can look like a
credential. The write is refused.

**`workflow_policy/<name>`** selects the package and one profile, grants
what the workflow may do, and sets live controls. `package_sha256` must
match the draft's, and `profile_sha256` must be the digest of the selected
profile. The policy's `tables` names the `workflow_table` records, not the
aliases of the profile. `activity_classes` lists the `class` of every
activity in the package: without it, a package with activities is refused
with `GRANT_EXCEEDED`. See [Governance](governance.md#policy-fields) for
every field.

Both records use `version: 3`. Older versions are refused with
`UNSUPPORTED_VERSION`.

### Compute the digests offline

`profile_sha256` is a SHA-256 over the profile, after removing top-level
members whose value is `{}`. The CLI and SDK compute both digests with no
credentials and no installed compiler, so CI can render the records:

```bash
limacharlie workflow package-sha256 --project score-entity
limacharlie workflow profile-sha256 --file profile.json
limacharlie workflow render score-entity --project score-entity --profile default \
  --profile-file profile.json --policy-file grants.json --out deploy.yaml
```

`render` writes one sync file with both enabled records. `grants.json`
holds only the grants and live controls; the renderer adds `version`,
`package_sha256`, `profile` and `profile_sha256`. Omit `--policy-file` to
grant nothing. In Python, `limacharlie.sdk.workflows.render` returns the
same document as a dictionary for `Configs.push`.

### Check the policy and the rules offline

The platform refuses a policy that grants less than the package uses. To
know before you push:

```bash
limacharlie workflow policy draft --project score-entity --profile-file profile.json --rules rules --out grants.json
limacharlie workflow validate --project score-entity --profile-file profile.json --policy-file grants.json --rules rules
```

- `policy draft` writes the smallest policy that the package needs: the
  operations, extensions, activity classes and tables it declares. On stderr
  it lists what only you know, such as the secret for `identity`. It never
  writes over a file. `render` and `validate` refuse its `change-me`
  placeholders until you fill them in. It doesn't turn on
  [step values](data.md#step-values): add `inspect_step_values: true` and
  `inspect_seconds` yourself.
- `validate` prints `ok` and the `diagnostics`, and on stderr the rules in the
  project or in `--rules` that start the workflow, or that none does. The plan
  is in [`workflow graph`](testing.md#render-the-plan).
- `validate` exits with code 4 when the policy does not grant an operation,
  extension, activity class, table, connection or target that the package
  uses (`grant_exceeded`), when the profile's config does not fit the config
  schema (`config_invalid`), or when the profile does not name a table of the
  package (`reference_invalid`). `render` writes its file and reports the
  same as warnings in `diagnostics`.
- Both read the YAML files of the project, and of each `--rules PATH`, for
  D&R rules whose `start workflow` names this workflow (`name` in
  `workflow.toml`, or the name that `render` takes). A rule in a sync file,
  under `hives: dr-general: my-rule`, goes into the draft's `dr_rules` as
  `general.my-rule`. They warn when the rule's `inputs` do not fit the input
  schema (`rule_inputs`), when the policy's `dr_rules` lacks the rule
  (`rule_not_granted`), and when nothing starts the workflow (`never_starts`).
  A template such as `"{{ .detect_id }}"` always gives a text. The value of
  `{$path: priority}` is known only when an event comes, so it is not
  compared.
- `validate` warns about code of your activities that a sandbox stops
  (`sandbox_limit`), with the file and the line: a call that opens a
  connection, such as `requests.get`, one that starts a thread or a process,
  and a search with `search.query@1`, which in an activity waits 2 minutes at
  most for its turn. An import alone gives no warning. `--strict` doesn't
  count these.
- To see what one operation needs, run `limacharlie workflow schema cases.create@1`.
  None of these commands needs an account.

## Write the policy

Push the records with the CLI, [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#workflows),
the [Infrastructure extension](../../5-integrations/extensions/limacharlie/infrastructure.md#workflows),
the SDKs or the Hive API. They are ordinary records; Workflows needs no
special sync option.

```bash
limacharlie --oid "$OID" sync push --config-file deploy.yaml --hive-workflow --hive-workflow-policy
```

`sync push` uses the Infrastructure extension. The organization must be
subscribed to it, and the key needs `ext.request` as well as read and write
access to the hives it pushes.

Write the draft before the policy, or both in one push. When an enabled
policy's package, profile or grants change, the platform checks the write
before storing it:

- the draft exists and names the same package,
- the profile digest matches,
- the organization holds the package and its suite passed,
- the configuration fits the schema,
- every referenced Secret, connection, table and child exists and the
  writer can use it,
- the grants fit what the package declares.

It then freezes the release, with the writer as its author, and the record
is stored. If a check fails, the write is refused and the record is not
stored. Every refused write of a Workflows record, not only a policy, names
the field and what is allowed there:

| Refused write | Message |
| --- | --- |
| A number out of range | `queue.ttl_seconds must be a whole number from 300 to 604800` |
| A misspelled field | `max_actve is not a known field; did you mean max_active?` |
| A table that never expires, without a bound | `max_records is required when ttl_seconds is 0: a table whose rows never expire must be bounded, from 1 to 10000` |
| A package this organization does not hold | `package_sha256: this package was not submitted for this organization; submit it, then write the policy again (PACKAGE_NOT_SUBMITTED)` |

The message never repeats a value you sent, so a credential pasted into the
wrong field does not end up in an error. A field name that looks like a
credential is not shown either: the message then names its parent.

These are the reasons for a policy that is well formed but cannot be
activated:

| Reason | HTTP | Meaning and fix |
| --- | --- | --- |
| `PACKAGE_NOT_SUBMITTED` | 422 | This organization does not hold the package, or [no longer does](#how-long-an-organization-holds-a-package). Publish it here, or add this organization as a `--target`. |
| `PACKAGE_PENDING` | 409 | The region is still building or testing the package. Retry after `publish` reports it ready. |
| `TEST_FAILED` | 422 | The package's JSON suite failed in the regional build. Fix the project and publish again. |
| `PACKAGE_MISMATCH` | 422 | The policy names a package that is neither the draft's nor a [retained release](#roll-back). |
| `PROFILE_MISMATCH` | 422 | `profile_sha256` does not match the draft's profile. Render the records again. |
| `CANDIDATE_NOT_FOUND` | 422 | No enabled `workflow` draft with this name exists. Write it first. |
| `CANDIDATE_RECREATED` | 422 | The draft was deleted and recreated since the release was frozen. [Write the policy again](#when-to-write-the-policy-again). |
| `CONFIG_INVALID` | 422 | The profile `config` does not fit the package's config schema. |
| `REFERENCE_INVALID` | 422 | A referenced Secret, connection, table or target is missing or not usable by the writer, or a step writes a column that its table lacks; see [Table writes checked on save](#table-writes-checked-on-save). |
| `GRANT_EXCEEDED` | 422 | The package or the profile uses something the policy does not grant, or `capture.fields` lists a field the package does not declare. The message names it. |
| `CHILD_NOT_READY` | 422 | New starts of a child don't use the pinned package, for example because the child's update to it still [waits for its review](#while-an-update-waits-for-its-review). Or the child does not allow subflows, or it is paused. |
| `UNSUPPORTED_VERSION` | 422 | The record is not version 3, or the release was made in a format that is no longer supported. `review list` leaves such releases out, and a review of one is refused. Write the policy again to make a new release. |
| `denied` | 403 | The writer lacks a permission the policy needs. |
| `unavailable` | 503 | Workflows could not check the write. Retry. |

`limacharlie hive set`, `hive validate`, `sync push` and the `workflow`
commands show the message. [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#records-the-platform-refuses)
and the [Infrastructure extension](../../5-integrations/extensions/limacharlie/infrastructure.md#workflows)
report each refused record with its reason, field and message. In your own
client, see [Errors](api.md#errors).

### Warnings on a policy that is taken

A policy write can be taken and still come with `warnings`. Each has a
`code`, a `field` and a `message`, a sentence that starts with the field. A
paused policy gets only the warnings about its `monitor` messages, which the
runs under way still send. A policy with `inspect_seconds: 0` gets no
`inspect_fields` warnings.

| Code | Field | Meaning and fix |
| --- | --- | --- |
| `update_waits` | `require_review` | An update that somebody else wrote still waits for its review. This write replaces it, and the approval then covers both. |
| `channel_not_found` | `monitor.channel`, `monitor.approval_channel` or `monitor.approval_escalation.channel` | Feedback has no channel of that name in the organization. It may be added a moment later. |
| `channel_unusable` | The same | The channel is a web channel, which delivers no messages. |
| `messages_not_granted` | `identity` or `extensions` | The `monitor` names a channel, but the policy lacks `identity`, or `ext-feedback/send_notification` in `extensions`, so none of those messages goes out. Health is `alerting` until you add it. Not when the monitor sends nothing to that channel anyway. |
| `secret_unreadable` | `identity`, `webhook_secret`, `targets`, `shared_connections`, or the target or connection by name | The workflow cannot read this Secret: it has an access tag (`acl:` or `segment:`), or it is missing, disabled or expired. The message names all of these causes. What needs the Secret is refused in each run. The policy write is taken with this warning for any of these causes. A release that binds the Secret, as a target's key, a shared connection or the `identity` of its native steps, is refused with `REFERENCE_INVALID` when the Secret is missing, disabled, expired or has an `acl:` tag. A Secret with a `segment:` tag is bound, and the steps that use it are refused. To fix it, remove the access tag, or point the field at a Secret without one that is enabled and not expired. |
| `highlight_in_group` | `inspect_fields` | The step is inside a `w.group` or a `w.map`. Its value shows only when you inspect the job of that group or item, not the run. To show it for the run, return it from the group, and select the step outside that uses it. |
| `highlight_unknown_step` | `inspect_fields` | The package has no such step. |
| `highlight_never_shown` | `inspect_fields` | The name is a [credential's](http.md#fields-that-hold-credentials), such as `token` or `client_secret`, or it is `activity.log`, which only a recording holds. Inspecting the run never shows it. Return the value under another name if it isn't a credential, or remove the field. |
| `lookup_not_found` | `operations` | A step reads a [Lookup](../../7-administration/config-hive/lookups.md) that does not exist, has expired or has an access tag. The message does not say which of these it is. The step [fails in each run](actions.md#detections-events-and-searches) until the Lookup is there. Only a name that is fixed in the flow or comes from the profile's `config` is checked, not one that a run computes or that an activity or a child workflow reads. |
| `running_version_loses` | The field that changes, such as `operations`, `shared_connections.crm`, `identity` or `dr_rules` | The policy requires a review, and it takes away something that [the version that runs until then](#while-an-update-waits-for-its-review) uses. The message says whether that version stops, or loses a way to start. |
| `child_update_waits` | `children.<alias>` | An update of this child workflow is not approved yet, so the policy pins the child's version that runs now. After the approval, write this policy again. |

One warning names at most four fields, and counts the others. A client that
does not know a code shows its message. No warning does not prove that a
channel exists: the service cannot always look. The channel and
`messages_not_granted` warnings show later in the workflow's
[health](operations.md#numbers) too, as `monitor_warnings`.

The answer of the write, and of a validation, has them in `warnings`.
`limacharlie hive set` and `hive validate` print that answer, and the exit
status stays 0.

Disabling, deleting or pausing a policy, and changing only live controls or
metadata, need no check and work even while Workflows is unavailable.

The check is not the only gate. If a policy reaches Hive without it, the
platform freezes the release when it next reads the policy, and runs every
check again. A failure then shows as `blocked` with the reason.

### Writing the same policy again selects the same release

Writing the same package, profile and grants again selects the same
release, with the same author and review state. Only a release whose author
is unknown changes: whoever writes the policy becomes its author. Live controls (`paused`,
`max_active`, `max_starts_per_hour`, `max_events_per_hour`,
`max_events_per_source_hour`, `queue`, `source_orgs`, `keep_releases`,
`owner`, `monitor`, `approvers`) are not part of the release. Changing them applies at
once and never creates a new release or a new review.

### Update a policy with `hive set`

A write over a `workflow_policy` record that exists must carry the record's
current etag. `sync push` sends it for you. With `hive set`, a file without
it is refused with `ETAG_MISMATCH`, so the command that created the policy
fails the second time. Put your policy under `data` and add the etag that
`hive get` prints:

```bash
limacharlie --oid "$OID" --output json hive get --hive-name workflow_policy --key score-entity > live.json
jq --slurpfile live live.json '{data: ., etag: $live[0].sys_mtd.etag}' policy.json > update.json
limacharlie --oid "$OID" hive set --hive-name workflow_policy --key score-entity --input-file update.json
```

If somebody changed the policy between the two commands, the write is refused
again: run both again. To go back to an earlier release, use
[`workflow rollback`](#roll-back) instead.

### When to write the policy again

A release is bound to the exact records it was checked against: the
connections, Secrets, AI agents and tables it uses. When one of them changes,
Workflows does by itself what a write of the unchanged policy does. It runs
the same checks and makes a new release with the record as it is now. Runs
that start from then on use it.

**With `require_review`, it doesn't.** The workflow is `blocked` with
`STALE_REFERENCES` until somebody writes the policy again, unchanged, and
another person approves the release that this makes. Or change the record
back: the earlier release then runs again, with its approval. So nothing
that a reviewer didn't see runs. The status (`change_refusal`) and a refused
start name the record and say what to do. The organization also gets
[`workflow_activation_changed`](operations.md#health-events) with state
`blocked`, reason `STALE_REFERENCES` and a `message` that names the record,
who changed it last and what to do. It comes at the next look at the
records, usually within about 10 minutes.

| Change | Without `require_review` |
| --- | --- |
| A connection's `host`, `kind`, `header`, Secret, token settings or idempotency header, and for AWS and Google Cloud its region, service, role, external ID, scope and the user it acts for | New release |
| A connection or Secret deleted and made again | New release |
| An AI agent's prompt, model, limits and most other fields | New release |
| Where an AI agent's questions go and who pays: `provider`, `credentials`, `anthropic_secret`, `bedrock`, `vertex`, or a model in another region | `blocked` until somebody writes the policy, also without `require_review` |
| A tag or the comment of any of them, or a new value in a Secret | Nothing. The next read or write uses the new value, also in runs that already started. |
| A new column in a table, or a change to a column that the workflow doesn't use | Nothing |
| A column that the workflow uses is removed, or has another type | `blocked` until the column is [back](data.md#change-the-columns-of-a-table), or somebody writes the policy |
| A table deleted and made again | `blocked` until somebody writes the policy, because the new table is empty |
| A record turned off, expired or deleted | `blocked` until the record is back |

With `require_review`, every "New release" row is `blocked` instead, until the
policy is written and the release approved.

- **When.** A start checks the records first, then begins, so no start is
  lost. A status read, a schedule and a look at each live workflow about
  every 10 minutes check them too. When a check takes too long, the start is
  refused with `CAPACITY_BUSY`, and a D&R rule's start is sent again.
- **Only the same workflow.** The new release has the package, profile and
  policy that were saved. When the policy doesn't allow what the record is
  now, such as a host outside `http_hosts`, the workflow is `blocked`, and
  `change_refusal` says why.
- **Children first.** A parent takes the new release of a child only when the
  child still has the package, profile and policy that the parent pinned.
  When the child was updated too, write the parent's policy, as after any
  update of a child. A parent with `require_review` needs a write and an
  approval for a changed record of its child too.
- **Two workflows that call each other**, each an earlier version of the
  other, can't take over a change of a record that the earlier version uses.
  Both are `blocked`, and `change_refusal` names both and what to do.
- **Put back.** A record that is again what it was brings the earlier release
  back, with its approval, also after the release in between was denied.
- **At most 60 new releases of a workflow an hour.** Past that, the workflow
  and those that call it are `blocked` until the next hour or a write of its
  policy, and [`workflow_limit_reached`](operations.md#health-events) has
  `limit: record_changes_per_hour`. Starts are refused with `CAPACITY_BUSY`.
- **A revoked release stays revoked.** No new release replaces it by itself.

When a record is blocked until somebody writes the policy, and a child
workflow uses it, the parent is blocked too. Write the child's policy first,
then the policy of each parent. With nested children, start at the deepest
one. If a child's policy requires review, approve its new release before you
write the parent's policy.

#### Runs that began before the change

A run goes on for as long as it needs none of the changed records.

- **The step that uses the record ends**: `blocked` with
  `authorization_revoked`, a question to an AI agent with `agent_changed`, and
  a table step with `reference_invalid`. `detail` names the record. What the
  run did before stays done. A new start uses the record as it is now and runs
  every step again. The same goes for a record that is turned off or deleted.
- **A child run needs only its own records.** When a record of a run above it
  changes, the child goes on, and the step above it that uses the record ends
  when the run gets there.
- **An open approval is closed** when the connection or Secret that its action
  goes through is another one now, or is deleted: no approval would send the
  action any more. Whoever was asked in a channel is told there. While the
  record is only turned off, the approval stays open: approving is refused,
  and denying works.

#### Write the unchanged policy

Git Sync, the Infrastructure extension and `sync push` skip a record that has
not changed, so they do not write the policy again. Changing only a live
control, a tag or the comment does not do it either. Read the record and write
it back:

```bash
limacharlie --oid "$OID" hive get --hive-name workflow_policy --key score-entity > policy.json
limacharlie --oid "$OID" hive set --hive-name workflow_policy --key score-entity --input-file policy.json
```

The record keeps its content, tags and comment. If someone changed it between
the two commands, the write is refused: run both again. For many
organizations, see
[After you change a shared record](multi-org.md#after-you-change-a-shared-record).

If the connection or its Secret is what changed, an
[operation key](actions.md#business-keys-and-receipts) used before that ends as
`operation_conflict`, and the change is not sent again.

## Check activation status

```bash
limacharlie --oid "$OID" workflow status get score-entity
limacharlie --oid "$OID" workflow status list --limit 50
```

Status needs `workflow_policy.get`. Read it to observe activation, never to
complete it.

| State | Meaning |
| --- | --- |
| `ready` | New runs start on the selected release |
| `awaiting_review` | The policy requires review and nobody has approved this release yet. `standing` says what runs until then. |
| `paused` | The policy sets `paused` |
| `disabled` | The policy record is disabled, or its expiry passed. `disabled_because` says which: `turned_off`, or `expired` with the time in `expired_at_ms`. When both hold, it is `turned_off`. Hive hides an expired record and deletes it soon after, so `expired` comes from the expiry that Workflows saw last, also of a policy that was turned off, and only in the status of that one workflow: the list of all workflows leaves it out. A start is refused with `NOT_ACTIVE`, and the sentence says that the expiry passed. A policy deleted before its expiry is not found. |
| `denied` | A reviewer denied this release |
| `revoked` | The release was revoked, a [revocation](governance.md#revocation) covers it, or an [emergency stop](governance.md#emergency-stop) holds it. A stop also adds `stop`: read it first. |
| `blocked` | A check failed after the write; read `reason` |

A policy that is paused and also waits for review shows `awaiting_review`.
The console shows `ready` as **Active**.

`expires_at_ms` says when the policy expires, while the policy is on and has
an expiry. The status, `fleet status`, health and the release it runs have it.
From that time on, the workflow starts nothing. Workflows sends
[`workflow_policy_expiring`](operations.md#health-events) 7 days before.

A workflow that is turned off or expired keeps its last release in the status:
`release_sha256`, `package_sha256`, `author` and `revision` are those of the
release it ran last, although nothing runs it now. `history` still lists its
releases, also once Hive has deleted the expired record. Only the current
release is gone: asking for it answers `POLICY_DISABLED`.

When the workflow or its policy record is missing, `status get` answers
`NOT_FOUND`, and names the missing record in `record`, with its `kind`
(`workflow` or `workflow_policy`) and `name`. Only a caller who may read
records of that kind sees `record`.

When an update [waits for its review](#while-an-update-waits-for-its-review),
`waiting_since_ms` says since when. While it waits, and after a denial,
`standing` is the version that new starts use:

| Field of `standing` | Meaning |
| --- | --- |
| `release_sha256`, `package_sha256` | That version |
| `since_ms` | Since when new starts use it |
| `state`, `reason` | Its own state. `ready` means that it can start. |
| `lost_triggers` | The policy fields whose ways to start it ended with the update, such as `allow_schedule` or `dr_rules` |

With `standing`, [`rebuild_required` and `rebuild_by_ms`](operations.md#numbers)
are about that version, because it is the one that would stop at that date. When there is no `standing`,
nothing starts until the approval.

A blocked release carries `lift`, what brings it back:

| `lift` | Do this |
| --- | --- |
| `approve` | Another person approves the release |
| `save` | Write the policy again, which authorizes it again |
| `release` | A record that it uses changed, or the region no longer runs its package. For `STALE_REFERENCES`, enable the record if it is disabled, or [write the policy again](#when-to-write-the-policy-again), which makes a new release that another person approves when the policy requires review; [`fleet save-policies`](multi-org.md#after-you-change-a-shared-record) does it in many organizations. A package that the region no longer runs needs a new build: publish and release a new version. |

With `blocking_child`, `lift` is about that child workflow. `lift` is absent
when nothing blocks, while a revocation or a stop is in force (clear or lift
it first), and when the policy is only paused or disabled.

With the reason `POLICY_PAUSED`, somebody paused the child workflow in
`blocking_child`, or a child of it. There is no `lift`: the workflow is ready
again when the pause ends, with no write and no review. See
[Subflow](language.md#subflow).

With the reason `STALE_REFERENCES`, `stale_reference` names the record that
changed in a way that needs a write of the policy, was removed or was
disabled since the release was prepared, and `change_refusal` says why
Workflows didn't take over the change: `kind`
is `connection`, `table`, `secret` or `ai_agent`, and `name` is the record's
name. A run under way that asks a changed AI agent ends at the question with
`agent_changed`. A
target's API key is a Secret, so a target reports `secret`. Only the policy's
own records are named. When a child's record went stale, the parent names the
child in `blocking_child`, and the child's status names the record.
`status get`, `status list`, `fleet status` and `release get` have the field.

A start of such a release is refused with `STALE_REFERENCES`, `field`
`<kind>s.<name>`, such as `tables.notes`, and a message such as "The table
`notes` changed, was removed or was disabled since this release was prepared.
Enable or restore it, or save the policy again to accept the change."
`field` and the message need `workflow_policy.get`.

Each status carries the release, intent and package digests and the
release author. Existing runs keep the release they started with. New runs
use the release the live policy selects, or the one in `standing` as long as
the selected one is not approved.

Schedules arm as soon as the release is ready, with no further call.

## Optional review

Set `require_review: true` in the policy to hold a new release in
`awaiting_review` until a second person approves it. Until then, the workflow
[goes on with the version before](#while-an-update-waits-for-its-review), if
there is one. Any user or API key
with `workflow.approve` can review, except the author of the policy and those
named in [Who may approve an update](#who-may-approve-an-update).
`review target` and the decisions need only `workflow.approve`; `review list`
also needs `workflow.get` and `workflow_policy.get`.

As with [run approvals](operations.md#who-can-decide), Workflows compares
people. The author cannot review the release with any of their API keys. An
organization API key is its own person, so when CI writes the policy with an
organization key, any person or another organization key with
`workflow.approve` can review it, unless
[Who may approve an update](#who-may-approve-an-update) rules them out.

Whoever may write the policy (`workflow_policy.set`) can also set
`require_review: false`, or name themselves in `approvers`. Give
`workflow_policy.set` only to those who may decide that.

### Who may approve an update

- **The author can't approve.** The author is whoever last saved a change to
  the content of the workflow's policy, or saved it while its author was
  unknown. Somebody else has to approve that update.
- **Pausing, resuming or turning a policy on again** makes nobody the author.
- **Whoever changed a record can't approve.** Nobody may approve a release
  that uses a connection, Secret, table or AI agent that they changed, until
  somebody else has approved that change. An API key of theirs can't either.
  They may still deny it. When two people changed a record one after the
  other, neither of them can.
  - For a connection or a table, that is whoever changed it, whatever part of
    it they changed. For a Secret or an AI agent, only who wrote it last is
    known, even if only a tag, and `last_writer` says it may have been
    somebody else.
  - **The change is approved** once somebody approves a release that uses the
    record as it is after the change: a release that a write made after it,
    one that the policy went back to, or one of another version of the
    package. Whoever changed the record back counts too. When that release is
    revoked or denied later, the change is open again.
  - **A change that ran while no review was required** isn't approved by
    that. Whoever made it is out too, and the reviewer sees who it was and who
    turned the review off and on (`unreviewed`).
  - **A record that the workflow never used before** excludes nobody: whoever
    names it in the policy is the author. The reviewer sees who made it and who
    changed it last (`new_records`). From then on, each change counts.
  - **A cleared revocation** needs a new approval, but doesn't open the
    changes that were approved before it. The reviewer sees why it was made and
    who cleared it (`cleared_stops`).
- **The author may approve somebody else's change of a record.** That holds
  when the update holds nothing else, and the same package, profile and policy,
  and those of each child, were approved before and that approval still counts.
- **When nobody knows who changed something,** nobody can approve until a user
  or an API key saves the policy again. Whoever saves it answers for the
  change, so they can't approve it either. The same goes for a policy whose
  author is unknown: `can_review` is `false` for everyone until somebody
  saves it, also unchanged.

Two cases are allowed, so look at the whole update before you save on top of
it:

- Somebody who saved an earlier version that was never approved may approve,
  once somebody else saved on top of it. Their own changes can still be in
  what they approve.
- Somebody who saved the policy of a child workflow may approve the update of
  the parent.

`can_review` says whether you may approve the release, and `can_deny`
whether you may deny or revoke it. The person who last changed a
[revocation](governance.md#revocation) that covers the release may not
approve it, but may still deny it.

`can_review` goes by what Workflows saw at its last look at the records. An
approval looks again first, so it can be refused although `can_review` was
`true`: with `DECIDER_NOT_ALLOWED` when you changed a record, with
`REVIEW_REQUIRED` when nobody knows who did, or with `STATE_CHANGED` when a
record changed again since the policy was written. Then write the policy
once more, and approve the release that this makes. Show the message and read
the review again. When everybody who could approve changed something, it
takes one more person: the refusal says who is out, and for which record.

Workflows notes who changed a record at each status read and save, when a
start finds a record changed, and otherwise about every 10 minutes, also
while the workflow is `blocked`. When two people change the same record in
between, only the last one is known, and nobody is when the record holds
again what it held at the look before. It doesn't look while the policy is
paused, turned off, expired or revoked, while a cleared revocation waits for
its new approval, while no release of the policy can be made for another
reason, such as a child that isn't ready, or while the policy uses another
record.

```bash
limacharlie --oid "$OID" workflow review list
limacharlie --oid "$OID" workflow review target --release-sha256 "$RELEASE"
limacharlie --oid "$OID" workflow review approve --release-sha256 "$RELEASE" \
  --proof-sha256 "$PROOF" --expected-revision "$REVISION" --idempotency-key "$REVIEW_KEY"
```

`review list` is the queue of releases awaiting review. Its `grant_changes`
counts the grants that a release adds and removes compared with the last
release its workflow ran with, and `other` counts the other fields that differ,
such as a limit. `review target`
shows the package, profile, grants, author and `can_review`, plus the proof
and revision to send with the decision. When the package tags sensors with
`sensor.tag@1`, `constant_tags` lists the tags its steps write as constants,
and `dynamic_tags: true` says that a step computes its tags. `http_calls`
lists each [call to an outside service](http.md#what-a-reviewer-sees) the
release can make. Use `review deny` or
`review revoke` with the same flags and a different key for another
decision.

When a changed record made the release, `cause` says what changed since the
last approved release (`since_sha256`). `records` lists each changed record
with its fields before and after, who changed it (`by`) and when (`at_ms`,
its last write, which may have been a tag). No Secret value is ever shown.
Of an AI agent only `provider`, `model`, `location` and `prompt_bytes` have
values, and of other fields only the name (`hidden`); the same goes for a
connection's `external_id`. `notes` are sentences to read, such as that the
place of the questions changed. `editors` lists everybody who may not approve
because of a record. `review target` and `release get` have all of it. The
inbox, the status, the history and `workflow_activation_changed` have a short
form, without `editors`.

`review target` also says who changed the policy since the last approved
release, so you can see whose work you approve:

- `policy_saves`: each save of the policy, newest first, with who saved it
  (`by`, `by_label`), when (`at_ms`) and the release it selected. `fields`
  names the policy fields that the save changed, never their values, and
  `added` and `removed` count grants as `grant_changes` does. `child` names
  the child workflow when the save was to its policy, and `yours` marks your
  own saves. It lists at most 32: `policy_saves_more` says there were more,
  and saves that only changed a live control such as a pause are left out
  first.
- `approval_taken_back`: the last approval that somebody took back since
  then, with its release, who took it back and when.
- `new_records`: records that no approved release of the workflow used
  before, with who made each (`made_by`, `made_ms`) and who changed it last.
- `unreviewed`: who changed a record while the policy asked for no review,
  and who turned the review off and on.
- `cleared_stops`: revocations that cover the release and were cleared since
  the last approval, with their scope, reason, and who made and cleared them.
- `expires_at_ms`: when the policy expires, if it does.

When you save the policy while somebody else's update waits for its review,
the write warns with [`update_waits`](#warnings-on-a-policy-that-is-taken):
your save replaces that update, and the approval then covers both. A
validation of the policy shows the warning before you save. In the console, the queue is **Releases to review** under
**Approvals**.

Approval activates the release and arms its schedules; no second write is
needed. A denial or revocation sticks to the release: writing the same
policy again cannot clear it. A denied release that is made once more, after
nothing used it for a long time or after a
[restore](operations.md#after-a-restore), is denied until somebody approves
it. When a revocation is cleared, an approved
release it covered goes back to `awaiting_review` and needs a new review.
`reviewer` still names who approved it before. This shows when you clear
the revocation or read the activation status, and otherwise within 10
minutes. A new package, profile or grant is a new
release with its own review.

A denial or a revocation takes effect at the first try: Workflows accepts it
with an old `--expected-revision` too. An approval needs the current one. A
second denial of the same release with an old revision is refused with
`STATE_CHANGED`, so the name of the person who stopped it stays.

### While an update waits for its review

While an update waits for its review, or after somebody denied it, new starts
go on with the version before it. That holds for starts by hand, by a D&R
rule, a webhook, a schedule or a parent workflow, and for queued events. The
approval moves new starts to the update. Runs in progress keep the version
they started with.

**What the update takes away is gone at once. What it adds waits.** The version
before may do only what its own policy and the saved policy both allow:

- Of a list, such as `operations`, it has what is in both. Of a limit, it has
  the lower one.
- A way to start that the update removes or replaces ends at once. A new one
  begins with the approval. Until then, a start by it is refused with
  `REVIEW_REQUIRED`.
- When the update takes away or replaces something that the version before
  needs, such as an operation, a connection, a host or the `identity`, that
  version stops too: its starts are refused with `GRANT_EXCEEDED` and the
  `field`. The policy write warns you with
  [`running_version_loses`](#warnings-on-a-policy-that-is-taken). To keep the
  workflow running, make that change in a later write, after the approval.
- With another `identity`, the alerts of the policy's `monitor` don't go out
  until the approval.
- [Live controls](governance.md#live-controls) need no review and apply at
  once, so a pause works as always.

**Nothing runs until the approval** in these cases:

- It is the first release of the workflow, or the policy or the draft was
  deleted and created again.
- The update was written while the workflow was paused or turned off, also
  when the same write turns it on. A pause that begins and ends while an
  update already waits changes nothing.
- The version before was denied or revoked. An even older version never takes
  its place.

**After the approval, there is no way back by itself.** The approval ends the
version before for good. When somebody denies or revokes the update later,
nothing runs. To go back, [roll back](#roll-back) or write the policy of the
version before again.

Turning `require_review` on is such an update too: the version that ran
without a review goes on until the new one is approved. An update that turns
it off runs at once.

The [activation status](#check-activation-status) shows both versions. Its
`state` is that of the update, and `standing` is the version that new starts
use until the approval.

To look at the package of the update before anybody approves it, find it by the
`package_sha256` that the `workflow` record or its policy names. This needs
`workflow.get`:

```bash
limacharlie --oid "$OID" workflow package find --package-sha256 "$PACKAGE_SHA256"
```

Pass the `artifact_sha256` of the answer to `workflow package plan` or
`workflow package download`.

### See who decided

The release lists its decisions:

```bash
limacharlie --oid "$OID" workflow release get --release-sha256 "$RELEASE"
```

Its `reviews` lists the newest 20 decisions, newest first, each with
`decision` (`approve`, `deny` or `revoke`), `reviewer`, `revision` and
`decided_ms`. For a user, `reviewer_label` is the user's email. An API key has
no label. `submitted_ms` is when the release was frozen and, if it needs a
review, sent for one. `connections` lists each connection alias of the
package, with its adapter and the operations the package calls through it. In `history`, each release has `review`, its review state
(`awaiting_review`, `approved`, `denied` or `revoked`), and `reviewer`, who
decided last. A release that needs no review and has none has neither.

A release review approves a deployment. An [action approval](operations.md#approvals)
covers one proposed change during a run. They are separate.

## Roll back

Each policy keeps its last `keep_releases` (default 10, at most 100)
releases. Rolling back is one policy write that selects an older release:
its package, profile and grants, with today's live controls. Nothing is
uploaded or rebuilt, and the draft can stay on the newer package.

```bash
limacharlie --oid "$OID" workflow history score-entity
limacharlie --oid "$OID" workflow rollback score-entity --back 1
limacharlie --oid "$OID" workflow rollback score-entity --to "$RELEASE"
```

`history` lists the retained releases, newest first, with the author, the
package, the profile, when each was selected and its policy fields. `rollback`
writes the policy conditionally on the live record and prints the activation
status. In the console, open the workflow's **Releases** tab and
select **Roll back to this**.

If the write fails, the error names the release it chose. Try again with
`--to` and that release, not with `--back`: when the first write did land,
`--back 1` would go one release further. A status of `unknown` means that the
policy was written but its status could not be read.

- The release keeps its review state. A denied release stays denied. One whose
  approval ended with a revocation needs a new review, and the workflow
  [goes on with the version before](#while-an-update-waits-for-its-review)
  until then.
- Revocations still apply.
- A release older than `keep_releases` is gone. Publish that commit again
  and write both of its records.
- With Git-managed records, revert both records in Git instead. The next
  sync writes the older policy, which selects the retained release the same
  way.
- Roll back with a recent CLI when the policy has `approvers`. An older one
  can drop the list; see [Choose who may approve](requests.md#choose-who-may-approve).

### Table writes checked on save

A policy write is refused with `REFERENCE_INVALID`, `field`
`steps.<step>.ops[<i>]`, when a table write of the workflow fails in every
run: a `put` or `merge` that names a column the table does not have, or gives
a column a literal of the wrong type or over 8,192 bytes, and an `incr` of a
column that is missing or does not hold numbers. The message names the step,
the column and the table:

```text
Step `note_restart` writes the column `restarted_at_ms`, which the table
`demo-adapter-restarts` does not have. Add the column to the table first; in a
batch, write the table in an earlier request.
```

Git Sync, `limacharlie sync push`, a dry run and a single write all show it.
Only a write that every run reaches is checked: a step of the workflow's own
function on every way from the start to the end, with no `except Failed` of
its own. A branch that reads only the profile's `config` follows the config.
A value from data or an activity is left to the run, as are writes in a
function that `w.map`, `w.spawn` or a child workflow runs. A paused policy,
one with no triggers, a policy that is already live, and a rollback to a
retained release whose package or profile no longer matches the draft are not
checked. A write that the check leaves
fails at its step with `table_invalid`, and the job's `detail` names the table
and the column.

When a name may be a credential, the message leaves it out, and `field` is
`steps` when the step's name is hidden.

### When a rollback is refused

A release only works with the exact records it was frozen with. The rollback
is refused, and the current release stays live, when one of them changed
since:

| Since the older release | Reason |
| --- | --- |
| A Secret, connection or table it uses was deleted, or deleted and recreated | `REFERENCE_INVALID` |
| The `host`, `kind`, `header` or `secret` of a shared connection it uses changed | `REFERENCE_INVALID` |
| A column that it uses was removed from a table, or came back with another type | `REFERENCE_INVALID` |
| The draft was deleted and recreated | `CANDIDATE_RECREATED` |

A new value in a Secret does not block a rollback.

When going back to an earlier package is refused with `REFERENCE_INVALID`
because a connection changed since, put that package back into the workflow
record too, and save the policy again. That makes a new release of the earlier
package with the connection as it is now.

To go back to an older version anyway, write **both** records of that version,
the draft and the policy. That freezes a new release with the records as they
are now, and a reviewer approves it when the policy sets `require_review`. A
Git revert of both records does the same. If the organization no longer holds
the package, publish it again first.

The current release takes over the changed record by itself, or is `blocked`
until somebody writes its policy again and another person approves; see
[When to write the policy again](#when-to-write-the-policy-again).

Rolling back changes the release for new runs. It does not cancel runs
already in progress or undo their external effects.

## Delete a workflow

Delete the policy first, then the draft. Each delete needs the record's
current `etag` and `write_version`, which `get` prints under `sys_mtd`.
Deleting the policy needs `workflow_policy.del`, and deleting the draft needs
`workflow.del`:

```bash
limacharlie --oid "$OID" --output json workflow policy get my-workflow > policy.json
limacharlie --oid "$OID" workflow policy delete my-workflow \
  --etag "$(jq -r .sys_mtd.etag policy.json)" \
  --expected-version "$(jq -r .sys_mtd.write_version policy.json)"

limacharlie --oid "$OID" --output json workflow get my-workflow > draft.json
limacharlie --oid "$OID" workflow delete my-workflow \
  --etag "$(jq -r .sys_mtd.etag draft.json)" \
  --expected-version "$(jq -r .sys_mtd.write_version draft.json)"
```

A delete is refused when somebody changed the record since you read it: read
it again. If Git Sync or another tool writes the records, delete them there
instead, or its next push writes them back.

Once the policy is gone:

- Runs in progress stop at their next step as `blocked` with
  `authorization_revoked`. A run that waits for an approval keeps waiting
  until somebody denies it, cancels it or it expires; see
  [When the policy changed while the run waited](operations.md#when-the-policy-changed-while-the-run-waited).
- The schedule starts no more runs.
- Every other start is refused with `NOT_ACTIVE`. A D&R rule that still
  starts the workflow sends
  [`workflow_trigger_refused`](operations.md#health-events) to its
  organization each time: remove the action from the rule.
- Runs and their history stay readable for
  [30 days after each run ended](operations.md#runs-that-failed-or-wait-for-a-person).
  Connections, tables and secrets are records of their own and stay.

## Retry without duplicating work

An idempotency key names one request. Keep it with the exact request it
identifies, and send both again to recover that request after a lost reply:
the work is done only once. A new key is a new operation.
A timeout after sending a mutation does not prove it failed: read the build,
the activation status or the run before deciding what to do next.
