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
- A build whose time ended because no sandbox was free, for the build or for
  one of its hosted tests, fails with `no_sandbox`. That says nothing about
  the source: publish again with a new key.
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
organization's resources: `connections`, `tables`, `targets`, `children` and
`agents`. Credentials stay in Secrets and are referenced by name.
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

### Describe and tag your workflows

The description of a workflow is the comment of its `workflow` record
(`usr_mtd.comment`), and its tags are that record's `usr_mtd.tags`. Use the
tags to group workflows, for example by team or by the kind of alert they
handle. Neither is part of a release: changing them makes no new release and
needs no review.

In Git Sync or another tool that writes Hive records, put both in the
record's `usr_mtd`:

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
        comment: Scores entities from detections and raises a case above 80
        tags: [triage, tier-1]
```

A `usr_mtd` that you write replaces all of it: tags it does not list are
removed, and so is a comment it leaves out. Keep the description and the tags
in Git with the record, so that the next pull writes them again instead of
removing them.

With the CLI, read the record with `hive get` right before each write, and
pass that file to `hive set` with the flags for what you change:

```bash
limacharlie --oid "$OID" hive get --hive-name workflow --key score-entity --output json > workflow.json
limacharlie --oid "$OID" hive set --hive-name workflow --key score-entity --input-file workflow.json \
  --comment "Scores entities from detections and raises a case above 80" \
  --tag-add triage --tag-add tier-1
```

The file has the current comment and tags, and the flags change only what
they name. `--tag-add` and `--tag-rm` can be repeated and keep the other
tags. To remove a tag later, read the record again first:

```bash
limacharlie --oid "$OID" hive get --hive-name workflow --key score-entity --output json > workflow.json
limacharlie --oid "$OID" hive set --hive-name workflow --key score-entity --input-file workflow.json \
  --tag-rm tier-1
```

The file also holds the record's etag. If the record changed after you read
it, also by your own last write, `hive set` refuses the file: read the record
again and repeat. Don't edit `usr_mtd` in the file by hand: like a Git file,
it would replace all of the comment and the tags.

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
- They warn with `field_not_live` when `inputs`, `key`, `delay` or `flush`
  read a field at the top that a live alert or event doesn't have. `ts` is
  the usual one: storing adds it, so a rule that you try on stored alerts
  passes, and live it starts nothing, or for an input that the workflow does
  not require, a run without that input. Use `gen_time` or
  `routing/event_time`.
- They warn with `rule_refused` when the service would refuse the rule on
  save because it doesn't name its events. A rule without a `target`, or with
  `target: edr`, needs `event` or `events` at the top of `detect`, such as
  `event: json` for the events of a webhook adapter. It may also start with
  `op: is tagged` or `path: routing/investigation_id`, alone or as the first
  of the `rules` of an `and` or an `or`. The service checks the whole rule
  when you save it, so a rule without a warning can still be refused.
- With `--strict`, `field_not_live` and `rule_refused` are errors.
- `validate` warns about code of your activities that a sandbox stops
  (`sandbox_limit`), with the file and the line: a call that opens a
  connection, such as `requests.get`, one that starts a thread or a process,
  and a search with `search.query@2`, which in an activity waits 2 minutes at
  most for its turn. An import alone gives no warning. `--strict` doesn't
  count these.
- To see what one operation needs, run `limacharlie workflow schema cases.create@2`.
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
| `PROFILE_MISMATCH` | 422 | The workflow record of this name has no such profile, or changed it since the policy was written. Write the policy again from the current workflow record: render the records again. A status blocked for this reason has `remedy` `save_policy`. |
| `CANDIDATE_NOT_FOUND` | 422 | The `workflow` record of this name can't be used. When it is missing, write it first. When it is turned off or expired, `version_because` says so; see [Why a saved version can't be used](#why-a-saved-version-cant-be-used). When an `acl:` or `segment:` tag on the workflow's record is the cause, `remedy` is `remove_access_tag`: remove the tag. |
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

A refusal with `GRANT_EXCEEDED` on `shared_connections.<alias>` also has a
`detail_code`, which says which of four causes it is:

| `detail_code` | Cause |
| --- | --- |
| `profile_names_no_record` | The profile names no `workflow_connection` record for the connection |
| `connection_not_granted` | The profile names one, and the policy grants none under that name |
| `other_connection_granted` | The policy grants another record than the profile names |
| `connection_inline` | The policy describes the connection itself, under `connections`, and the package takes only a record |

At a terminal the CLI shows it in the line `Code:`, and the SDK in
`WorkflowsError.detail_code`.

### Warnings on a policy that is taken

A policy write can be taken and still come with `warnings`. Each has a
`code`, a `field` and a `message`, a sentence that starts with the field.
A
paused policy gets only the warnings about its `monitor` messages, which the
runs under way still send. A policy with `inspect_seconds: 0` gets no
`inspect_fields` warnings.

| Code | Field | Meaning and fix |
| --- | --- | --- |
| `update_waits` | `require_review` | An update that somebody else wrote still waits for its review. This write replaces it, and the approval then covers both. |
| `channel_not_found` | `monitor.channel`, `monitor.approval_channel` or `monitor.approval_escalation.channel` | Feedback has no channel of that name in the organization. It may be added a moment later. |
| `channel_unusable` | The same | The channel is a web channel, which delivers no messages. |
| `messages_not_granted` | `identity` or `extensions` | The `monitor` names a channel, but the policy lacks `identity`, or `ext-feedback/send_notification` in `extensions`, so none of those messages goes out. Health is `alerting` until you add it. Not when the monitor sends nothing to that channel anyway. |
| `secret_unreadable` | `identity`, `webhook_secret`, `targets`, `shared_connections`, `extensions`, or the target or connection by name | The workflow cannot read this Secret: it has an access tag (`acl:` or `segment:`), or it is missing, disabled or expired. The message names all of these causes, and `secrets` names the Secrets. What needs the Secret is refused in each run. The policy write is taken with this warning for any of these causes. A release that binds the Secret, as a target's key, a shared connection or the `identity` of its native steps, is refused with `REFERENCE_INVALID` when the Secret is missing, disabled, expired or has an `acl:` tag. A Secret with a `segment:` tag is bound, and the steps that use it are refused. To fix it, remove the access tag, or point the field at a Secret without one that is enabled and not expired. With `field` `extensions`, a [call of an extension](extensions.md#secrets) names a Secret that is missing, disabled or expired. An access tag gives no warning there, because the extension reads the Secret and not the workflow; such a call ends `access_denied` when it runs. |
| `highlight_in_group` | `inspect_fields` | The step is inside a `w.group` or a `w.map`. Its value shows only when you inspect the job of that group or item, not the run. To show it for the run, return it from the group, and select the step outside that uses it. |
| `highlight_unknown_step` | `inspect_fields` | The package has no such step. |
| `highlight_never_shown` | `inspect_fields` | The name is a [credential's](http.md#fields-that-hold-credentials), such as `token` or `client_secret`, or it is `activity.log`, which only a recording holds. Inspecting the run never shows it. Return the value under another name if it isn't a credential, or remove the field. |
| `lookup_not_found` | `operations` | A step reads a [Lookup](../../7-administration/config-hive/lookups.md) that does not exist, has expired or has an access tag. The message does not say which of these it is. The step [fails in each run](actions.md#detections-events-and-searches) until the Lookup is there. Only a name that is fixed in the flow or comes from the profile's `config` is checked, not one that a run computes or that an activity or a child workflow reads. |
| `running_version_loses` | The field that changes, such as `operations`, `shared_connections.crm`, `identity` or `dr_rules` | The policy requires a review, and it takes away something that [the version that runs until then](#while-an-update-waits-for-its-review) uses. The message says whether that version stops, or loses a way to start. |
| `child_update_waits` | `children.<alias>` | An update of this child workflow is not approved yet, so the policy pins the child's version that runs now. After the approval, write this policy again. |
| `wait_outlives_run` | `limits.run_seconds` | An approval, a signal, a sleep, a `collect`, a child or a poll may wait as long as a run may take, or longer: `run_seconds`, or 24 hours when it is not set. The run then ends first, without the steps that follow, and an `except NoAnswer` does not run. The message names the longest waits first. The time of `w.sleep` is checked when it is fixed in the code or comes from the profile's `config`. Give the wait a shorter timeout, or [raise `run_seconds`](requests.md). |

`workflow status get` has the same warnings about the saved policy as they
are now, since a Secret can expire, or a channel go, long after the save. The
CLI prints each one on stderr. It doesn't have those about what a save
changes (`update_waits`, `running_version_loses`), and `status list` doesn't
have any. They are absent for a policy that is turned off or has expired, and
when they could not be read in time, so their absence proves nothing.

So whoever holds `workflow_policy.get` learns through these warnings whether
Feedback has a channel of a name in the policy, whether a Lookup of a name in
the package exists, and which Secrets of the workflow can't be read, by name,
also without a permission for extensions, Lookups or Secrets. The same is
true for whoever writes a policy. No warning holds the value of a Secret.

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
release, with the same author and review state. When nobody knows who wrote
the policy, the author reads `unknown`, and anybody with `workflow.approve`
can still approve the release. Live controls (`paused`,
`max_active`, `max_starts_per_hour`, `max_events_per_hour`,
`max_events_per_source_hour`, `queue`, `source_orgs`, `keep_releases`,
`max_start_delay_seconds`, `owner`, `monitor`, `approvers`) are not part of the
release. Changing them applies at once and never creates a new release or a new review.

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

A release is bound to the exact records it was checked against: the settings
of each connection, which record each Secret is, the version of each AI agent,
and the tables.

When a connection, a Secret or an AI agent changes, you don't have to save the
policy again. The next time the workflow starts, or somebody reads its status,
LimaCharlie makes a new release of the same policy with the records as they are
now.

- Without `require_review`, the new release runs at once, also for the start
  that found the change. Runs that already started keep the release they
  started with: their next call through a changed connection ends them with
  `authorization_revoked`, and a question to a changed AI agent with
  `agent_changed`.
- With `require_review`, the new release waits for an approval
  (`awaiting_review`), and the workflow starts nothing until then: the version
  before uses a record that is no longer as it was approved. This is one of the
  cases where [nothing runs until the approval](#while-an-update-waits-for-its-review). An approval is
  always for exactly the records that the release uses. If a record changes all
  the time, the workflow keeps waiting, so use records that rarely change.
  [`renewed`](#who-may-approve-an-update) in the review and in the status names the
  records that changed.
- When another record changes while that release waits, the next start or
  status read makes a new release with the records as they are then, and it
  waits in its place. One approval is enough, and `renewed` lists the
  records that changed since the last approval or save, within
  [its limits](#who-may-approve-an-update). The release it
  replaced leaves the queue of releases to review. It can still be denied,
  but an approval of it is refused with `STATE_CHANGED`: its review target
  has `can_review: false`, and `can_deny` stays as it was.
- An approval looks at the records first. When one changed that the waiting
  release uses, the approval is refused with `STATE_CHANGED`, and a new
  release waits in its place: approve that one. `renewed` lists what changed.
  When the records can't be read within 5 seconds, the approval counts. If
  one had changed after all, the approved release starts nothing, and a new
  one waits for its own review. That also ends the version before an update,
  so nothing runs until the second approval. Once a changed record is found,
  the answer can take longer, because it waits for the new release. A denial
  never waits for this.
- An update that waits while the version before it runs is made again in the
  same way, when a record changed that only the update uses: at the next
  status read, at a look at the update, or at the approval. A start doesn't
  do it, because starts use the version before, which goes on meanwhile. One
  approval is enough. When a record changed that the version before uses
  too, nothing runs until the approval: see the cases in
  [While an update waits for its review](#while-an-update-waits-for-its-review).
- If you put a record back as it was, the earlier release comes back, and
  nobody has to review the change that is gone. Its approval still counts for
  at least a day; after that you may have to approve it again. A denial or a
  revocation always stays, also one of the release that waited meanwhile.
- A release that somebody denied or revoked is not replaced, and neither is one
  whose revocation was cleared without a new approval. Its status and a start
  say so, with `RELEASE_DENIED`, `RELEASE_REVOKED` or `REVIEW_REQUIRED`, and
  not that a record changed. A changed record never starts a workflow that
  somebody stopped.
- A paused workflow gets its new release at the first start after the pause.
- When a child workflow uses the changed record, the child gets its new release
  first, then each workflow that starts it. When the child waits for its
  approval, the workflows that start it wait too.
- If the record was deleted or disabled, the workflow is `blocked` with
  `STALE_REFERENCES` and its status [names the record](#check-activation-status).
  Restore or enable it, and the workflow goes on.

| Change | Save the policy again |
| --- | --- |
| A new value in any Secret, including the Secret of a shared connection | No. The next read or write uses the new value, also in runs that already started. |
| Tags or the comment of a shared connection | No |
| The `host`, `kind`, `header` or `secret` of a shared connection | No. The next start makes a new release; with `require_review`, approve it. |
| A Secret, connection or `ai_agent` record deleted and recreated under the same name | No. The next start makes a new release; with `require_review`, approve it. |
| Any change to an `ai_agent` record that a question names, tags and comment included | No. The next start makes a new release; with `require_review`, approve it. |
| A Secret, connection, table or `ai_agent` record disabled or expired | No. Enable it again or renew its expiry: until then the workflow is `blocked`. |
| A table deleted and recreated under the same name | Yes. The new table is empty. |
| The draft deleted and recreated under the same name | Yes |
| A new column in a table | No |
| A column removed from a table | No. A workflow that uses the column is `blocked` until you [add it again](data.md#change-the-columns-of-a-table), or change the workflow and release it. If it only has the same word for something else, save the policy again. |
| A column removed from a table and added again with another type | Yes, for each workflow that uses the column |
| A table's `ttl_seconds`, `ttl_from` or `max_records` | No |
| A new policy or new code of a child workflow | Yes, for each workflow that starts it. Start at the deepest child. If a child's policy requires review, approve its new release before you save the parent's policy. |
| A record changed while the workflow runs a version you [rolled back](#roll-back) to | Yes. A new release is made only for the package that the draft names: publish that version again, or save the policy with the published one. |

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
limacharlie --oid "$OID" workflow status list --expired
```

Status needs `workflow_policy.get`. A read changes nothing, with one
exception: when a connection, Secret or AI agent changed, it makes the
[new release](#when-to-write-the-policy-again) that the next start would make.

| State | Meaning |
| --- | --- |
| `ready` | New runs start on the selected release |
| `awaiting_review` | The policy requires review and nobody has approved this release yet. `standing` says what runs until then. |
| `paused` | The policy sets `paused` |
| `disabled` | The policy record is disabled, or its expiry passed. `disabled_because` says which: `turned_off`, or `expired` with the time in `expired_at_ms`. When both hold, it is `turned_off`. Hive hides an expired record and deletes it soon after, so `expired` comes from the expiry that Workflows saw last, also of a policy that was turned off, and only in the status of that one workflow: the list of all workflows leaves it out, and `status list --expired` has it. A start is refused with `NOT_ACTIVE`, and the sentence says that the expiry passed. A policy deleted before its expiry is not found. |
| `denied` | A reviewer denied this release |
| `revoked` | The release was revoked, a [revocation](governance.md#revocation) covers it, or an [emergency stop](governance.md#emergency-stop) holds it. A stop also adds `stop`: read it first. |
| `blocked` | A check failed after the write; read `reason` |

A policy that is paused and also waits for review shows `awaiting_review`.
The console shows `ready` as **Active**.

With state `ready`, `live_since_ms` says since when new starts use this
release. Show it as "live since", not `selected_ms`: a version saved at 6:03
and approved at 8:48 is live since 8:48. It is the latest of these times:

- when a save or a rollback selected the release
- when a decision let it run: an approval, or the save after a revocation was
  cleared, of the release or of a child that it pins. Another approval of a
  release that can already run changes nothing.
- when somebody lifted a stop that held it, for as long as the region keeps
  that lift (120 days)
- when Workflows found the policy on again after it was paused or turned off.
  Nothing records when somebody did that, so this time can be some minutes
  late, and a pause that ended before anything read the policy doesn't count.

It is absent when new starts don't use the release, also while an update
waits and the version before it goes on, and when the platform can't tell.
`fleet status` and the live entry of `workflow history` have it too.

`expires_at_ms` says when the policy expires, while the policy is on and has
an expiry. The status, `fleet status`, health and the release it runs have it.
From that time on, the workflow starts nothing. Workflows sends
[`workflow_policy_expiring`](operations.md#health-events) 7 days before.

A workflow that is turned off or expired keeps its last release in the status:
`release_sha256`, `package_sha256`, `author` and `revision` are those of the
release it ran last, although nothing runs it now. `history` still lists its
releases, also once Hive has deleted the expired record. Only the current
release is gone: asking for it answers `POLICY_DISABLED`.

`status list` leaves out the workflows whose policy expired. `status list
--expired` lists only those, the last one that expired first, each as
`status get` shows it. It takes no `--workflow`. A workflow is in it from the
moment its policy expires until it has a policy again, so a policy that you
meant to expire stays there too. A page can hold fewer workflows than its
limit, even none, and still have a cursor: go on until the cursor is empty.

When the workflow or its policy record is missing, `status get` answers
`NOT_FOUND`, and names the missing record in `record`, with its `kind`
(`workflow` or `workflow_policy`) and `name`. Only a caller who may read
records of that kind sees `record`. `release current`, `workflow history` and
`schedule get` answer the same for a missing policy. They answer exactly the same for a
policy that an access tag hides, and the message names both possibilities:
nothing tells you that a hidden policy is there. Only somebody who may see the
tag is told of it, with `remove_access_tag`. `health get` answers for a hidden
policy as it does after the policy was deleted.

When the policy is good and its saved version can't be used,
`release current` answers `CANDIDATE_NOT_FOUND`, with the cause in
`version_because`; see
[Why a saved version can't be used](#why-a-saved-version-cant-be-used).

When an update [waits for its review](#while-an-update-waits-for-its-review),
`waiting_since_ms` says since when. While it waits, and after a denial,
`standing` is the version that new starts use:

| Field of `standing` | Meaning |
| --- | --- |
| `release_sha256`, `package_sha256` | That version |
| `since_ms` | Since when new starts use it, by the rules of `live_since_ms` |
| `state`, `reason` | Its own state. `ready` means that it can start. |
| `lost_triggers` | The policy fields whose ways to start it ended with the update, such as `allow_schedule` or `dr_rules` |

With `standing`, [`rebuild_required` and `rebuild_by_ms`](operations.md#numbers)
are about that version, because it is the one that would stop at that date. When there is no `standing`,
nothing starts until the approval.

A blocked release carries `lift`, what brings it back:

| `lift` | Do this |
| --- | --- |
| `approve` | Somebody with the permission approves the release |
| `save` | Write the policy again, which authorizes it again |
| `release` | A record that it uses changed, or the region no longer runs its package. For `STALE_REFERENCES`, restore or enable the record if it was deleted or disabled. For a table or another change that [still needs a save](#when-to-write-the-policy-again), write the policy again, which makes a new release; [`fleet save-policies`](multi-org.md#after-you-change-a-shared-record) does it in many organizations. A package that the region no longer runs needs a new build: publish and release a new version. |

With `blocking_child`, `lift` is about that child workflow, except with the
`remedy` `save_policy`. `lift` is absent
when nothing blocks, while a revocation or a stop is in force (clear or lift
it first), and when the policy is only paused or disabled.

`lift` says what kind of event ends the block. `remedy`, beside it, says what
a person has to do when that is not a review:

| `remedy` | What makes the workflow run again |
| --- | --- |
| `restore_record` | The record of `stale_reference` was removed, disabled or can't be read: restore it, or enable it. For a table, enabling it is enough. A table that was deleted and made again is another table, which starts empty: save the policy after that. |
| `correct_record` | That record is there, but can't be used as it is: correct it |
| `save_policy` | Save the policy again, which accepts the change, or change what the policy allows |
| `publish_version` | The policy names another package than the published one, after a [rollback](#roll-back): publish that version again, or save the policy with the published one |
| `fix_child` | The workflow of `blocking_child` can't be started: look at its status first, and at `allow_subflow` of its policy. The parent may need a save after that. |
| `remove_access_tag` | The workflow's own record or its policy has an `acl:` or `segment:` tag, and Workflows uses no tagged workflow record or policy: remove the tag. The reason says which: `CANDIDATE_NOT_FOUND` for the workflow record, and for the policy `NOT_ALLOWED`, or `NOT_FOUND` with the policy in `record`. Only somebody who holds the scopes of all its `acl:` tags sees this `remedy`. For others a tagged workflow record reads as missing, and a tagged policy is `NOT_FOUND`, in the same words as a missing one, and is not in the lists. |

- Except for `fix_child`, `remedy` is about the workflow of the status, also
  when it has a `blocking_child`. With `save_policy`, `blocking_child` is the
  child workflow that somebody changed, and the message names it; see the
  message table below. The child itself may
  be able to start. Of several children it is the one that needs the save,
  and `lift` is `release`. There is no `stale_reference` then, also when a
  record of the workflow itself changed: the same save accepts that.
- It comes from the platform's own try to make the next release, so it names
  what stopped that. A start of the workflow, `status get` and `release get`
  try again when the last try is 5 seconds old, so a repair shows at the
  next one. `status list` and `fleet status` try again after a minute, so
  they can show a repaired workflow as blocked for that long when nobody looks
  at it or starts it.
- It is absent when the platform can't tell, when another reason than a
  changed record blocks the release, and while a stop holds. Go by `lift` and
  `reason` then. `remove_access_tag` is the exception: it is there for an access
  tag on the workflow's record or its policy.
- A workflow that never had a release, because its policy was saved but the
  release could not be made, has it too, with the record in
  `stale_reference`.
- `status get`, `status list`, `release get` and `fleet status` have it, and
  say it on stderr in words.
- For somebody who may see an access tag on the policy, the state is
  `blocked` with the reason `NOT_ALLOWED`, and the other fields of the policy
  are absent, in `status get` and in the lists. `health get` answers as for
  any blocked workflow. `release current` and `workflow history` answer
  `NOT_FOUND` with the policy in `record`, the tag in the message, and the
  `remedy`.

With the reason `POLICY_PAUSED`, somebody paused the child workflow in
`blocking_child`, or a child of it. There is no `lift`: the workflow is ready
again when the pause ends, with no write and no review. See
[Subflow](language.md#subflow).

With the reason `STALE_REFERENCES`, `stale_reference` names the record that
changed, was removed or was disabled since the release was prepared: `kind`
is `connection`, `table`, `secret` or `ai_agent`, and `name` is the record's
name. A run under way that asks a changed AI agent ends at the question with
`agent_changed`. A
target's API key is a Secret, so a target reports `secret`. Only the policy's
own records are named. When a child's record went stale, the parent names the
child in `blocking_child`, and the child's status names the record. When
several records changed, it is the one that `remedy` is about, and none when
`remedy` is about a child workflow.
`status get`, `status list`, `fleet status` and `release get` have the field.
A connection, Secret or AI agent that changed but is still there is not named:
reading the status or the live release already makes the new release.

A start of such a release is refused with `STALE_REFERENCES`, `field`
`<kind>s.<name>` with the name that the package gives the record, such as
`tables.notes`, or `secrets` alone when the name does not fit a field, the
same `remedy`, and a message that says what helps, as in the table below. The exception is a start that
uses the version before an update while the update waits for its first
decision: it is refused with `REVIEW_REQUIRED`; see
[While an update waits for its review](#while-an-update-waits-for-its-review).

| `remedy` | Message, for example |
| --- | --- |
| `restore_record` | "The Secret `crm-key` was removed, was disabled or cannot be read. Restore it or enable it." For a table: "The table `notes` was removed, was disabled or cannot be read. Enable it. If it was removed, make it again and save the policy: it is a new table then, and starts empty." |
| `correct_record` | "The connection `crm` changed and cannot be used as it is. Correct it." |
| `save_policy` | "The table `notes` changed since this release was prepared. Save the policy again to accept the change." When somebody changed a child workflow, for example one named `lookup`: "`lookup` changed. Save the policy again to accept the change.", with the field `children.lookup`. |
| `publish_version` | "The connection `crm` changed since this release was prepared, and the policy selects another package than the published one. Publish that version again, or save the policy with the published one." |
| `fix_child` | "The child workflow `lookup` cannot be started from this one now. Its own status says why, or its policy does not allow it (allow_subflow)." The field is `children.<name>`. |
| none | "The table `notes` changed, was removed or was disabled since this release was prepared. Enable or restore it, or save the policy again to accept the change." |

A refused start, and every other refusal about such a record, has the same
`remedy` in the error, and the record in `stale_reference`. `field` has the
name that the package gives it, such as `connections.api` or `tables.scores`.
`stale_reference` has the kind and the name of the record itself; for a
connection whose Secret can't be used, that is the Secret. `field`, the
message, `remedy` and `stale_reference` need `workflow_policy.get`. A refused
save of a policy has neither: its message says what to change.

Each status carries the release, intent and package digests and the
release author. Existing runs keep the release they started with. New runs
use the release the live policy selects, or the one in `standing` as long as
the selected one is not approved.

Schedules arm as soon as the release is ready, with no further call.

### Why a saved version can't be used

A policy works with the `workflow` record of its name. When Workflows can't
use that record, the reason is `CANDIDATE_NOT_FOUND`: with state `blocked` in
`status get`, the lists and `fleet status`, from `release current`, and as
the refusal of a save of the policy. `version_because` beside it says why:

| `version_because` | Do this |
| --- | --- |
| `turned_off` | The record is disabled: turn it on. This wins when an access tag blocks the record too, and the tag is told once the record is on. |
| `expired` | Its expiry passed, at `version_expired_at_ms`: write it again, with a later expiry or without one. |

- It is absent when the record was never there or was deleted, and when an
  access tag hides it from you. To somebody who may not see the tag, these
  give the same answer in every field, and the message names all of them.
  Somebody who may see it gets the `remedy` `remove_access_tag`.
- A `segment:` tag hides the record from nobody, so a turned-off record with
  only `segment:` tags shows `turned_off` to everybody. One with an `acl:`
  tag shows it only to those who hold the scopes of all its `acl:` tags.
- An expired record reads as missing, so Workflows says `expired` from the
  expiry it saw at its last look at the workflow, at most about ten minutes
  ago. A record that was deleted or got an access tag after that look, and
  then reached its expiry, still says `expired`.
- The first save of a policy never says `expired`, because Workflows has not
  looked at the workflow before. A record that was turned off when it expired
  doesn't say it either.
- `workflow history` still lists the releases of a workflow whose record is
  turned off or expired, without a live one. Without a known cause it answers
  as `release current` does.

## Optional review

Set `require_review: true` in the policy to hold a new release in
`awaiting_review` until somebody approves it. Until then, the workflow
[goes on with the version before](#while-an-update-waits-for-its-review), if
there is one. `review target` and the decisions need only
`workflow.approve`; `review list` also needs `workflow.get` and
`workflow_policy.get`.

Whoever may write the policy (`workflow_policy.set`) can also set
`require_review: false`, or name themselves in `approvers`. Give
`workflow_policy.set` only to those who may decide that.

### Who may approve an update

Anybody with the permission `workflow.approve` can approve a version, also
the person who made the change. The history shows who made it and who
approved it.

If two people have to look at each change, give `workflow.approve` only to
people who don't edit workflows.

`can_review` says whether you may approve the release, and `can_deny`
whether you may deny or revoke it. Both are true for every user and API key,
except that nobody can approve a release that
[another one replaced](#when-to-write-the-policy-again). When `can_review` is
false, `review target` says so on stderr: run `workflow status get` to find
the release that waits now.
A call that the platform can't tie to a user or an organization API key is
refused with `DECIDER_NOT_ALLOWED`, because nobody could tell later who
approved.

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

`review deny` and `review revoke` take `--note`, one line of plain text of 1
to 512 characters that says why:

```bash
limacharlie --oid "$OID" workflow review deny --release-sha256 "$RELEASE" \
  --proof-sha256 "$PROOF" --expected-revision "$REVISION" --idempotency-key "$DENY_KEY" \
  --note "Adds sensor.isolate@1 without an approval"
```

The note shows as `review_note` beside `reviewer` in every view of the
release: `review target`, `review list` and `release get`. `status get` has it
while the release is `denied` or `revoked` by that decision. It shows until
the next decision about the release, and `reviews` of `release get` keeps the
earlier ones. An approval takes no note. No workflow can read a note.

`review target` also says who changed the policy since the last approved
release, so you can see whose work you approve:

- `policy_saves`: each save of the policy, newest first, with who saved it
  (`by`, `by_label`), when (`at_ms`) and the release it selected. `fields`
  names the policy fields that the save changed, never their values, and
  `added` and `removed` count grants as `grant_changes` does. `child` names
  the child workflow when the save was to its policy, `yours` marks your
  own saves, and `first` the save that made the policy. It lists at most 32: `policy_saves_more` counts the saves left out,
  and saves that only changed a live control such as a pause are left out
  first.
- `approval_taken_back`: the last approval that somebody took back since
  then, with its release, who took it back and when.
- `renewed`: nobody saved the policy for this release. Workflows made it
  because records changed that the release before it used; see
  [When to write the policy again](#when-to-write-the-policy-again).
  `records`, at most 32, names them, each with its `kind` (`connection`,
  `table`, `secret` or `ai_agent`), the `name` of the Hive record, and
  `child`, the child workflow whose policy names it, at any level. Without
  `child` it is a record of this workflow. When the release before it waited
  for a review too, `records` also has what changed for that one, so it may
  name a record that was put back since. `more` counts the records left out
  of `records`, also one whose name is longer than 256 bytes or holds a
  control character. After several changes in a row, `more` may be a few
  short, so a long list can lack a record that changed. A connection made
  again with the same settings, together
  with its Secret, shows as the Secret alone. `status get`, `status list`
  and `fleet status` have `renewed` too, while the release waits for its
  first decision. In `fleet status`, an item names at most 8 records and
  counts the others in `more`. `review list` and `history` keep `renewed`
  after the decision, and `history` has it also for a workflow without
  `require_review`. The CLI also says it in words on stderr, for example
  "made again because the Secret crm-key changed".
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
- A [start that waits for a place](triggers.md#starts-that-wait-for-a-place)
  and that only the update allows waits for the review, and the other
  waiting starts go on without it. It begins shortly after the approval.
  When somebody denies the update, it ends as `denied` in
  `workflow_events_dropped`, also when the update is approved later.
- Events with a [key](triggers.md#keyed-starts) wait for the review in the
  same way. An event that only the update allows stays in the queue of its
  key, in its order, and the key's other events pass it: the first that the
  version before allows starts the next run. After the approval, the waiting
  events start a run, or a `collect` of the run that has the key takes them.
  After a denial they end as `denied` once no run has the key. They keep the
  time of their queue (`queue.ttl_seconds`).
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
- A connection, Secret or AI agent that the version before uses
  [changed](#when-to-write-the-policy-again) since it was approved. Then
  `standing` is `blocked` with `STALE_REFERENCES`. The status of the workflow
  is about the update: `awaiting_review` with `lift: approve`, and `renewed`
  names the record. A start is refused with `REVIEW_REQUIRED`, without
  `field` or `remedy`. Approve the update, or put the record back as it was:
  then the version before runs again by itself. If somebody denies the
  update, the status is `denied` with `lift: approve`, and a start is refused
  with `STALE_REFERENCES`, with `field` and a message that name the record.

**After the approval, there is no way back by itself.** The approval ends the
version before for good. When somebody denies or revokes the update later,
nothing runs. To go back, [roll back](#roll-back) or write the policy of the
version before again.

Turning `require_review` on is such an update too: the version that ran
without a review goes on until the new one is approved. An update that turns
it off runs at once.

**With `require_review`, no run gets an event that no approved policy
allows,** whether or not an update waits. A `collect` leaves such an event in
the queue of its key and takes the allowed ones behind it. One that an
approved policy no longer allows ends as `denied` once no run has the key.
While the policy is off, or nothing approved may run, a `collect` takes
nothing and the events wait. Held events count in `queue.max_total`, but not
in `queue.max_per_key` once a `collect` looked at them, so they don't keep
allowed events out.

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
`decision` (`approve`, `deny` or `revoke`), `reviewer`, `revision`,
`decided_ms` and the `note` that the reviewer gave. For a user, `reviewer_label` is the user's email. An API key has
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
package, the profile, when each was selected and its policy fields. Of the
releases that differ only in their records, it keeps only the newest, so
records that change often push no earlier version out. A release that
Workflows made because records changed has
[`renewed`](#who-may-approve-an-update), and stderr names those records.
`rollback`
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

The current release can use the changed record too. Runs in progress that use
the record stop with `authorization_revoked`. When the current version is the
one the draft names, the next start makes a
[new release of it](#when-to-write-the-policy-again) with the record as it is
now. When it is a version you rolled back to, the workflow is `blocked` until
you publish that version again or save the policy with the published one.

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
