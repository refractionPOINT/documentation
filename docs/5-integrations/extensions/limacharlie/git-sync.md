# Git Sync

The Git Sync extension keeps an organization's configuration in a Git repository. It can **pull** a repository into an organization (apply the configuration in Git) and **push** an organization into a repository (export what the organization has now). Either can run on a schedule or on demand.

One repository can serve many organizations, and organizations can share files. That makes it the natural way to run an MSSP: write a detection rule once in the repository, and every customer gets it.

For a step-by-step walkthrough, follow the [MSSP Git Sync tutorial](../../../1-getting-started/mssp-iac-tutorial.md). This page is the reference.

**What Git Sync does:**

- **Recurring pull.** Applies the repository to the organization every hour, 3, 6, 12 or 24 hours, or every week.
- **Recurring push.** Exports the organization to the repository on the same set of intervals.
- **On-demand pull and push.** Buttons in the web app, or an extension request from the CLI or API.
- **Shared configuration.** One repository holds a configuration per organization, and the organizations can include common files.
- **Operation log.** Each operation, successful or failed, is recorded as an event on the extension's sensor. A failed one is an `apply_failed` or `export_failed` event that a D&R rule can alert on.

Git Sync lists the [Infrastructure](infrastructure.md) extension as a requirement, so subscribe to both.

## Pull and push

### Pull: Git to the organization

The repository holds a file for each organization. A pull reads it and creates or updates the matching records in the organization.

![d2 (1).png "pull config(1).png"](../../../assets/images/d2-(1).png "pull_config(1).png")

!!! warning "A pull never deletes"
    Pull adds new records and updates existing ones. It does not remove a record that is no longer in Git. If you delete a rule from the repository, the rule keeps running in the organization until you delete it there. See [Removing things](#removing-things).

### Push: the organization to Git

A push writes the organization's current configuration to the repository, under `exports/`. Use it to bootstrap a repository from an organization you configured by hand, and to record changes someone made in the web app.

![d2 (2).png "push config(1).png"](../../../assets/images/d2-(2).png "push_config(1).png")

A push:

- writes to `exports/orgs/<OID>/` and never touches `orgs/`, so it cannot overwrite what you pull from;
- replaces the whole `exports/orgs/<OID>/` folder each time, so records you deleted in the organization disappear from Git;
- makes no commit when nothing changed, and otherwise commits as `LC Git Sync` directly to the configured branch;
- works on an empty repository.

If the branch requires pull requests, a push is rejected (`protected branch hook declined`). Either allow the deploy key to bypass the rule, or leave push off.

## What is synced

Git Sync handles these types:

| Type | In the configuration file | Switch |
| --- | --- | --- |
| Outputs | `outputs:` | `sync_outputs`, `export_outputs` |
| Resources | `resources:` | `sync_resources`, `export_resources` |
| Extension subscriptions | `extensions:` | `sync_extensions`, `export_extensions` |
| Organization values (including `retention_months`, see [Extended data retention](../../../7-administration/extended-retention.md#infrastructure-as-code)) | `org-value:` | `sync_org_values`, `export_org_values` |
| Installation keys | `installation_keys:` | `sync_installation_keys`, `export_installation_keys` |
| Hive records | `hives: <hive>:` | `sync_hives.<hive>`, `export_hives.<hive>` |

Detection rules, false-positive rules, lookups, saved queries, YARA rules, AI agents and the settings of extensions such as Exfil, Integrity and Artifact are all hive records: `dr-general`, `fp`, `lookup`, `query`, `yara`, `ai_agent` and `extension_config` (one record per extension, named after it, for example `ext-exfil`). So is the configuration of Email Security, Cloud Security and Host Posture; see [Email Security, Cloud Security and Host Posture](#email-security-cloud-security-and-host-posture). The hives you can enable are listed by `limacharlie extension schema --name ext-git-sync`.

A pull applies `secret`, `yara` and `lookup` first, so records that reference them find them. The other hives follow in a fixed order, with each product's connection records before its other records.

The older top-level sections `rules`, `fps`, `integrity`, `exfil`, `artifact` and `yara` that the `limacharlie sync` command can write are **ignored** by Git Sync, without an error. Write them as `hives:` records.

A few types need care:

- **`secret` hive.** Offered under *Sensitive Data Options*. Enabling it exports secret values to Git and lets Git overwrite them. Leave it off, and refer to secrets as `hive://secret/<name>`.
- **`acl` hive.** Refused. Resource ACL membership stays out of Git.
- **`dr-managed` hive.** Extensions own these rules, including Git Sync's own schedule rules.
- **Installation keys.** The name of each key in the file is its description in the organization, and how a later pull finds it again.
- **Outputs and organization values.** An export writes them as stored. A credential typed into an output, or an API key stored as an organization value, is written to the repository in clear text. Use `hive://secret/<name>` references in outputs and leave `export_org_values` off.

## Repository structure

A pull needs this file for each organization:

```text
orgs/<OID>/index.yaml
```

`<OID>` is the organization's ID. If the file is missing at the head of the configured branch, the pull fails with `organization not found in the repository`.

`index.yaml` lists the other files that make up the configuration:

```yaml
version: 3
include:
  - extensions.yaml
  - outputs.yaml
  - hives/dr-general.yaml
  - hives/fp.yaml
```

- `include:` paths are relative to the file that contains them, and included files can include others.
- List every file. Wildcards (`hives/*.yaml`) are not expanded by Git Sync. The `limacharlie sync` command does expand them, so a repository that works with the CLI can fail here.
- Every file starts with `version: 3`.
- When two files define the same record, the file included later wins, and an included file wins over the file that includes it.
- A type is applied only when its switch in the Git Sync configuration is on **and** an included file holds it. A file for a type whose switch is off is skipped silently.

A hive file looks like this. Put `enabled: true` in each record's `usr_mtd`, or the record is created disabled:

```yaml
version: 3
hives:
  dr-general:
    suspicious-encoded-powershell:
      data:
        detect:
          event: NEW_PROCESS
          op: contains
          path: event/COMMAND_LINE
          value: -EncodedCommand
        respond:
          - action: report
            name: suspicious-encoded-powershell
      usr_mtd:
        enabled: true
```

### One organization, all files local

When everything belongs to one organization, keep it in the organization's folder:

```text
.
└── orgs
    └── a326700d-3cd7-49d1-ad08-20b396d8549d
        ├── extensions.yaml
        ├── hives
        │   ├── cloud_sensor.yaml
        │   ├── dr-general.yaml
        │   ├── extension_config.yaml
        │   ├── fp.yaml
        │   ├── lookup.yaml
        │   ├── query.yaml
        │   └── yara.yaml
        ├── index.yaml
        ├── installation_keys.yaml
        ├── org_values.yaml
        ├── outputs.yaml
        └── resources.yaml
```

```yaml
version: 3
include:
  - extensions.yaml
  - outputs.yaml
  - resources.yaml
  - org_values.yaml
  - installation_keys.yaml
  - hives/cloud_sensor.yaml
  - hives/dr-general.yaml
  - hives/extension_config.yaml
  - hives/fp.yaml
  - hives/lookup.yaml
  - hives/query.yaml
  - hives/yara.yaml
```

### Sharing configuration across organizations

Put what is common in a shared folder, and have each organization include it:

```text
.
├── global
│   └── hives
│       ├── dr-general.yaml
│       └── yara.yaml
└── orgs
    ├── 7e41e07b-c44c-43a3-b78d-41f34204789d
    │   └── index.yaml
    ├── a326700d-3cd7-49d1-ad08-20b396d8549d
    │   └── index.yaml
    └── cb639126-e0bc-4563-a577-2e559c0610b2
        └── index.yaml
```

```yaml
version: 3
include:
  - ../../global/hives/yara.yaml
  - ../../global/hives/dr-general.yaml
```

Add an organization's own files after the shared ones, and list them in that organization's `index.yaml` only.

### Export layout

```text
.
└── exports
    └── orgs
        └── a326700d-3cd7-49d1-ad08-20b396d8549d
            ├── extensions.yaml
            ├── hives
            │   ├── dr-general.yaml
            │   ├── extension_config.yaml
            │   ├── fp.yaml
            │   └── query.yaml
            ├── index.yaml
            ├── installation_keys.yaml
            ├── org_values.yaml
            ├── outputs.yaml
            └── resources.yaml
```

Only the types whose export switch is on get a file, plus an `index.yaml` that includes them. To manage an organization from Git, copy what you want from `exports/` into `orgs/<OID>/` or a shared folder. A pull never reads `exports/`.

## Configuration

The configuration is stored in each organization, in the `extension_config` hive under the key `ext-git-sync`. Edit it in the web app (**Extensions** in the sidebar, then **Git Sync**), or with the CLI:

```bash
limacharlie extension config-set --name ext-git-sync --input-file gitsync.yaml --oid <OID>
limacharlie extension config-get --name ext-git-sync --oid <OID>
```

```yaml title="gitsync.yaml"
data:
  repo_url: git@github.com:example/iac.git
  branch: main
  user_name: git
  ssh_key: hive://secret/gitsync-deploy-key
  schedule: 6h
  schedule_export: "-"
  sync_outputs: true
  sync_extensions: true
  sync_hives:
    dr-general: true
    fp: true
usr_mtd:
  enabled: true
```

The record must be enabled (`usr_mtd: {enabled: true}`). A disabled or missing record is ignored and requests fail with `Git Sync is not configured for this organization, or its configuration is disabled`. The web app enables it for you.

| Field | Web app label | Description |
| --- | --- | --- |
| `repo_url` | Repository URL | SSH URL of the repository, such as `git@github.com:example/iac.git`. |
| `branch` | Branch | Branch to pull from and push to. Defaults to `main` if empty. The web app requires a value. |
| `user_name` | User Name | SSH user. `git` on GitHub, GitLab and Bitbucket. |
| `ssh_key` | SSH Key | Private key. Use `hive://secret/<name>`. |
| `schedule` | Pull Schedule | How often to pull. |
| `schedule_export` | Push Schedule | How often to push. |
| `sync_outputs`, `sync_resources`, `sync_extensions`, `sync_org_values`, `sync_installation_keys` | Pull checkboxes | Types a pull applies. |
| `sync_hives.<hive>` | Pull checkboxes | Hives a pull applies. |
| `export_outputs`, `export_resources`, `export_extensions`, `export_org_values`, `export_installation_keys` | Push checkboxes | Types a push writes. |
| `export_hives.<hive>` | Push checkboxes | Hives a push writes. |

`repo_url`, `ssh_key` and `user_name` accept a `hive://secret/<name>` reference. Every switch defaults to off, so nothing syncs until you turn it on.

### Schedules

`schedule` and `schedule_export` take one of `-` (off), `1h`, `3h`, `6h`, `12h`, `24h` or `168h`. Nothing shorter is available. For a change that cannot wait, run a pull by hand.

Saving the configuration installs or removes the schedule. Git Sync keeps two D&R rules in the organization's `dr-managed` hive: `ext-git-sync-sync` for pull and `ext-git-sync-export` for push. A schedule of `-` removes the rule. Saving a configuration identical to the stored one writes nothing and leaves the rules as they are.

Subscribing to the extension installs the pull rule at 12 hours, before any configuration exists. Until you save a configuration, each of its runs records an `apply_failed` event with `stage: config` (see [Seeing the results](#seeing-the-results)). Saving a configuration with `schedule: "-"` removes the rule.

Several organizations pushing to one repository at the same moment can lose the race for the branch (the error says `a concurrent push to the same repo can also cause this`). The loser tries again on its next run. Prefer scheduling push on one organization, or none.

## Running a pull or push by hand

In the web app, open **Extensions**, then **Git Sync**. **PULL FROM GIT** runs a pull and **PUSH TO GIT** runs a push. They use the saved configuration.

From the CLI or the API, send the extension request `apply` (pull) or `export` (push):

```bash
limacharlie extension request --name ext-git-sync --action apply --oid <OID>
limacharlie extension request --name ext-git-sync --action export --oid <OID>
```

Neither takes parameters.

## Seeing the results

A pull or push you run by hand returns its outcome to you: a toast in the web app, or the error text from the CLI. A scheduled run has no one waiting for the answer, so every run, successful or not, also records an event on the extension's sensor, the sensor tagged `ext:ext-git-sync`. In the web app it is the **ASSOCIATED SENSOR** link on the Git Sync page, then the Timeline.

| Event | Sent when | Fields |
| --- | --- | --- |
| `apply` | A pull succeeded. | `status`, `options`, `changed`, `unchanged` |
| `export` | A push succeeded. | `status`, `oid`, `options` |
| `apply_failed` | A pull failed, or applied only part of the repository. | `status`, `oid`, `stage`, `error`, `branch`, `options`; when partial, also `changed`, `unchanged`, `refused`, `skipped`, `refused_count`, `skipped_count` |
| `export_failed` | A push failed. | `status`, `oid`, `stage`, `error`, `branch`, `options` |

`status` is `ok` on `apply` and `export`, `failed` on a failure, and `partial` on an `apply_failed` whose pull applied every record it could but not all of them (see [Records the platform refuses](#records-the-platform-refuses)).

An `apply` event has two lists. `changed` holds the records that were added or updated, and `unchanged` the ones that already matched. Hive records are named `<hive>/<record>`. An `export` event records the options used.

A failure event carries the same error text a caller would get, plus where the run failed. It never contains the SSH key. `error` is the message, and `stage` is one of:

| `stage` | Where it failed |
| --- | --- |
| `config` | The configuration is missing, disabled or unreadable. |
| `lock` | Gave up waiting for another run on the same repository. |
| `clone` | Reaching the repository: the SSH key, the URL or the branch. |
| `load` | Pull only. The repository has no `orgs/<OID>/index.yaml` for this organization. |
| `sync` | Pull only. Reading the files (a YAML error, a missing `include:`) or applying them to the organization. |
| `fetch` | Push only. Reading the organization's configuration. |
| `generate` | Push only. Writing the files. |
| `commit`, `push` | Push only. Committing, then pushing. `push` is where a read-only deploy key or a protected branch fails. |
| `notify` | The pull or push worked, but its success event could not be recorded. |

For example, a pull whose `index.yaml` includes a file that does not exist records:

```json
{
  "event": "apply_failed",
  "oid": "a326700d-3cd7-49d1-ad08-20b396d8549d",
  "stage": "sync",
  "error": "failed to apply configuration: file not found: hives/missing.yaml",
  "branch": "main",
  "options": {"sync_hives": {"dr-general": true}}
}
```

(`options` also lists the switches that are off.) List them from the CLI:

```bash
SID=$(limacharlie sensor list --selector '"ext:ext-git-sync" in tags' --oid <OID> --output json | jq -r '.[0].sid')
limacharlie event list --sid "$SID" --event-type apply_failed --oid <OID> \
  --start "$(date -d '1 day ago' +%s)" --end "$(date +%s)" --output json
```

### Records the platform refuses

A pull applies the records of the repository one by one, and the platform checks each one as it is written. When it refuses a hive record, for example an investigation template still in a format it no longer accepts, the pull reports that record and goes on with the rest of the repository. One bad record no longer holds back every record after it.

A record that uses a refused one is not written either, so the organization never holds half of a change. It is listed as skipped, with the records it waits on. Git Sync knows these uses:

- an investigation template that calls a check (`use: template:<name>` or `check: template:<name>`) or uses a pack (`use: <pack>`);
- any hive record that names another one as `hive://<hive>/<record>`.

A refused record in the `secret`, `yara` or `lookup` hive still stops the pull where it is, as before: D&R rules, outputs and extensions use those records in ways Git Sync cannot see, so it does not go on without them.

A pull that refused records ends as a failure, never as a success: it records an `apply_failed` event with `status: partial` and `stage: sync`, so a rule alerting on `apply_failed` (below) fires as it did before. The request returns an error that names the records (the first 20, then how many more). The platform does not retry a partial pull, since the same record would be refused again, so it records one event. On top of the failure fields, the event lists what was applied (`changed`, `unchanged`, as in an `apply` event) and what was not:

| Field | What it holds |
| --- | --- |
| `refused` | Each refused record: `hive`, `key`, `operation` (`add` for a new record, `update` for an existing one), `code` and `error`, the platform's message. `code` is the most specific one the platform gave, such as `legacy_template_format`, else a general one such as `INVALID`. |
| `skipped` | Each record not written because it uses a refused or skipped record: `hive`, `key`, `operation` (as above) and `depends_on`, the records it waits on as `<hive>/<record>` (at most 10, then an `and N more` entry). |
| `refused_count`, `skipped_count` | How many records each list would hold. The lists hold at most 200 entries each. |

For example, a repository whose `old-check` template is in the old format, and whose `phishing` template calls it:

```json
{
  "event": "apply_failed",
  "status": "partial",
  "oid": "a326700d-3cd7-49d1-ad08-20b396d8549d",
  "stage": "sync",
  "error": "partial apply: 1 record(s) refused and 1 skipped: investigation_plan/old-check refused (legacy_template_format): ...; investigation_plan/phishing skipped (depends on investigation_plan/old-check)",
  "branch": "main",
  "options": {"sync_hives": {"investigation_plan": true}, "continue_past_refused_records": true},
  "changed": [{"type": "hives", "name": "investigation_plan/triage", "is_added": true, "is_removed": false}],
  "unchanged": [],
  "refused": [{"hive": "investigation_plan", "key": "old-check", "operation": "update", "code": "legacy_template_format", "error": "lc_error_code:INVALID - investigation_plan/old-check: [legacy_template_format] the template is in the old format (it has facts): ..."}],
  "skipped": [{"hive": "investigation_plan", "key": "phishing", "operation": "update", "depends_on": ["investigation_plan/old-check"]}],
  "refused_count": 1,
  "skipped_count": 1
}
```

This behaviour is always on; there is nothing to configure. The event's `options` show it as `continue_past_refused_records: true`.

Fix the refused record in the repository; the next pull applies it and the records that waited on it. A failure that is not about one record's content, such as the platform not answering, the key lacking a permission, or someone changing the same record at the same moment, still stops the pull with `status: failed`, as before.

### Alerting on failures

Because a failure is an event, a D&R rule can turn it into a detection, and from there into a notification through an output or any [response action](../../../8-reference/response-actions.md). This rule reports any failed pull or push of Git Sync:

```yaml
detect:
  target: edr
  events:
    - apply_failed
    - export_failed
  op: is tagged
  tag: ext:ext-git-sync
respond:
  - action: report
    name: git-sync-failed
```

The detection carries the whole event, so `detect/event/stage` and `detect/event/error` say what failed, and `detect/event/status` whether the pull applied part of the repository (`partial`). To watch only pulls, use `event: apply_failed` in place of `events:`.

Before Git Sync is configured, and while its configuration is disabled, the scheduled pull fails with `stage: config`. To alert only on a configured Git Sync, leave those out:

```yaml
detect:
  target: edr
  events:
    - apply_failed
    - export_failed
  op: and
  rules:
    - op: is tagged
      tag: ext:ext-git-sync
    - op: is
      not: true
      path: event/stage
      value: config
respond:
  - action: report
    name: git-sync-failed
```

A failed request, other than a partial pull, is retried by the platform a few times. Retries of one request that fail the same way record one event.

## Removing things

Because a pull only adds and updates, remove something in two steps. First remove it from the repository and merge, so the next pull does not put it back. Then delete it in the organization, in the web app or with the CLI:

```bash
limacharlie dr delete --key <rule> --confirm --oid <OID>
limacharlie hive delete --hive-name <hive> --key <record> --confirm --oid <OID>
limacharlie output delete --name <output> --confirm --oid <OID>
```

To make an organization match its files exactly, run `limacharlie sync push --force` with the same `index.yaml` and the same types. Force deletes every record of those types that is not in the files, including records created in the web app, so run it with `--dry-run` first. A hive with no records in the files is left alone, even with `--force`. So when you remove the last record of a hive from the files, `--force` does not delete it from the organization; delete it with `limacharlie hive delete`. See [the tutorial](../../../1-getting-started/mssp-iac-tutorial.md#step-11-delete-things).

## Email Security, Cloud Security and Host Posture

Git Sync carries the configuration of these products, so one repository configures them in every tenant along with everything else:

| Product | Hive | Holds |
| --- | --- | --- |
| Cloud Security | `cloudsec_provider` | one connection per cloud, identity or SaaS account |
| Cloud Security | `cloudsec_policy` | classification, coverage, exclusions, suppressions, compliance, custom posture rules, SLAs |
| Cloud Security | `cloudsec_query` | saved graph queries |
| Cloud Security | `cloudsec_code_rule` | Code Security static-analysis rules |
| Email Security | `mailsec_provider` | the mail connection (Microsoft 365, Google Workspace or IMAP) |
| Email Security | `mailsec_policy` | automations, exclusions, VIPs, thresholds, banners, retention |
| Email Security | `dr-mail` | custom mail rules |
| Host Posture (coming soon) | `host_posture_rule` | posture rules, one per record, named after the rule's `id` |

Each hive has its own `sync_hives` and `export_hives` switch, off by default. Records use the same `data` and `usr_mtd` wrapper as every other hive. A pull sends `usr_mtd.enabled` as written, so a record without `usr_mtd: {enabled: true}` is saved disabled.

**Credentials stay out of Git.** A `cloudsec_provider` or `mailsec_provider` record never holds a credential. Its `credentials` field (on an IMAP connection, each mailbox's) is a `hive://secret/<name>` reference, and Hive refuses anything else. Exporting these hives writes the reference and the connection settings, such as account IDs and mailbox scope, but no secret. The secrets themselves are in the `secret` hive, which keeps its own switch: leave it off, and write each tenant's secrets out of band (for example from your CI's secret store) before the first pull that includes the connection. Email Security refuses a connection whose secret does not exist yet.

**Email Security connections.** Hive tags each `mailsec_provider` record `mailsec:provider:<provider>` itself. Git Sync leaves that tag out of exports and comparisons, so you do not write it in the repository. Hive allows one enabled connection per provider type in an organization, and a pull that would enable a second one fails.

**Host Posture rules.** Host Posture is not generally available yet. Saving or enabling a rule makes the extension run it on the organization's sensors. Hive therefore requires `sensor.task` as well as `host_posture.set` for that write, and Git Sync has both.

The Host Posture extension also writes to this hive. While its `auto_deploy_new_rules` setting is on, it adds the rules LimaCharlie adds to the default pack and updates the pack rules it changes. If you manage an organization's rules in Git and push with `--force`, set `auto_deploy_new_rules` to `false` in the `ext-host-posture` record of `extension_config`. A forced push deletes the rules the extension added, and the extension does not add them again. An `extension_config` record for `ext-host-posture` without the field reads as on. See [Keeping the pack up to date](host-posture.md#keeping-the-pack-up-to-date).

**Older subscriptions need a rekey.** An organization's Git Sync key gets its permissions when the organization subscribes. If a pull or push of these hives fails with `UNAUTHORIZED - access to <OID> requires mailsec.get` (or `mailsec_provider.get`, `host_posture.get`), the subscription predates them. Rekey it once, as an Owner of the organization (the call needs `billing.ctrl` and `user.ctrl`):

```bash
limacharlie extension rekey --name ext-git-sync --oid <OID>
```

A rekey replaces the extension's key in that organization. It changes nothing in the Git Sync configuration and needs no other step.

## Investigation policies and plans

On versions with investigation hive synchronization, select `investigation_policy` and `investigation_plan` under `sync_hives` for apply and `export_hives` for export. A policy's `autonomy` section controls actions; a plan defines the investigation. See [Investigation Action Policies](../../../7-administration/config-hive/investigation-policy.md) for modes, limits, emergency pause, engine performance stats and permissions.

!!! note "Check version support"
    These hive selections require a Git Sync version that includes them in its catalog. If absent, upgrade support is needed. SDK and CLI capabilities depend on their installed release; this YAML example does not imply that new CLI flags or SDK helpers are already released.

For a fictional organization, add `hives/investigation_policy.yaml` to the existing `index.yaml` include list. This example creates a separate `review-sensitive-mail` policy scoped to the `mail-triage` template, leaving the existing `default` record intact. Use an unused record name when adding it. The file contains a native Hive record wrapper:

```yaml
version: 3
hives:
  investigation_policy:
    review-sensitive-mail:
      data:
        match:
          run: template == "mail-triage"
        autonomy:
          close.false_positive:
            mode: suggest
            min_confidence: 0.90
            max_targets_per_run: 3
            max_targets_per_hour: 50
            lease: 2h
            approval_timeout: 15m
          eradicate.*:
            mode: approve
          tag.remove:
            mode: approve
      usr_mtd:
        enabled: true
        tags: [fictional-iac]
```

The named policy adds restrictions for matching investigations; it cannot loosen matching default restrictions. When editing an existing record, export it first and preserve its complete `data`, including identity, budgets, triggers, intake and other fields. Preserve `usr_mtd` such as tags, enabled state, expiry and comments. Do not commit `sys_mtd`, authentication tokens or resolved secret values. New records need `usr_mtd.enabled: true` to participate.

Plans use `hives.investigation_plan.<record-name>` with the same `data` / `usr_mtd` wrapper. Export an existing valid plan into `hives/investigation_plan.yaml` and include it too. Empty `data: {}` is not a runnable plan. Selecting one hive does not select the other.

### Review, apply and verify

1. Export selected records and review the full diff, keeping unrelated fields and existing includes.
2. Start new policies in `suggest`. Inspect the would-do proposals before changing a governing entry to `auto`. A named auto record cannot loosen a matching default restriction.
3. Use credentials with native Hive grants, including `investigation_policy.get` and `investigation_policy.set` for policy management, and `investigation_policy.del` for deletion. Git Sync does not bypass permissions or grant product execution access.
4. Apply, re-export and compare data and user metadata. Native versions are read at apply time for compare-and-swap; a version in git does not authorize an unconditional overwrite. On a conflict, reload, reconcile and retry.
5. Read the record back through the Hive to confirm it saved, then watch the [engine performance report](../../../7-administration/config-hive/investigation-policy.md#engine-performance) to see what the engine does under it.

Force deletion through configuration sync remains limited to selected hives and existing tag selection; unselected hives are untouched and existing ACL exclusions remain. The extension's ordinary pull still adds and updates without deleting. See [Removing things](#removing-things) before using a deletion-enabled sync workflow.

### Preserve emergency pauses

The emergency pause is an enabled `investigation_policy` record named `autonomy-manual-pause` with `data` equal to `autonomy: {"*": {mode: approve}}`. Records written by consoles before 2026-11-21 hold `mode: suggest` and still pause, with a stricter cap (see [Emergency pause and resume](../../../7-administration/config-hive/investigation-policy.md#emergency-pause-and-resume)). Keep it in the authoritative git configuration for as long as the pause is intended, or adjust sync selection so it is preserved. A force-deleting sync could remove a console-created pause absent from git.

To resume, remove the pause from git and delete the record with normal Hive deletion permission. An ordinary extension pull will not delete it for you. If left in git, a later pull can recreate it. Other policy restrictions still apply, and previously held suggestions never automatically execute on resume.

## Setting up Git Sync

The [tutorial](../../../1-getting-started/mssp-iac-tutorial.md) does this for a whole MSSP. For a single organization:

1. **Create a private repository** on any Git host that serves SSH and supports deploy keys.
2. **Create an SSH key** used only for Git Sync:

    ```bash
    mkdir -p ~/.ssh/gitsync && chmod 700 ~/.ssh/gitsync
    ssh-keygen -t ed25519 -N "" -C "limacharlie-gitsync" -f ~/.ssh/gitsync/id_ed25519
    ```

3. **Add the public key to the repository as a deploy key.** On GitHub: **Settings**, **Deploy keys**, **Add deploy key**. Check **Allow write access** if you will push. A read-only key is enough for pull only. Use one key per repository.
4. **Store the private key as a secret.** In the web app, **Organization Settings**, **Secrets Manager**. Or:

    ```bash
    jq -Rs '{secret: .}' ~/.ssh/gitsync/id_ed25519 \
      | limacharlie secret set --key gitsync-deploy-key --enabled --oid <OID>
    ```

5. **Subscribe** to Git Sync from the [Marketplace](https://app.limacharlie.io/add-ons/extension-detail/ext-git-sync), or with the CLI. Git Sync requires Infrastructure, so subscribe to both:

    ```bash
    limacharlie extension subscribe --name ext-infrastructure --oid <OID>
    limacharlie extension subscribe --name ext-git-sync --oid <OID>
    ```

6. **Configure it.** Open **Extensions**, then **Git Sync**. Set the Repository URL, Branch, User Name (`git`) and SSH Key (pick the secret), tick the types to push and pull, choose schedules if you want them, and press **SAVE SETTINGS**. Or use `config-set` as shown above.
7. **Check for literal credentials before the first push.** A push writes outputs and extension settings as stored. Follow the audit in [Step 6 of the tutorial](../../../1-getting-started/mssp-iac-tutorial.md#step-6-export-once-to-bootstrap-the-repository), or leave outputs and `extension_config` off until you have checked them.
8. **Try it.** Press **PUSH TO GIT** and check that `exports/orgs/<OID>/` appears in the repository.

## Troubleshooting

Each error below is also the `error` of the failure event, see [Seeing the results](#seeing-the-results).

| Error text | Cause |
| --- | --- |
| `Git Sync is not configured for this organization, or its configuration is disabled` | There is no `ext-git-sync` configuration record, or it is disabled (`usr_mtd: {enabled: true}` is needed). |
| `ssh key is required` | The configuration is enabled but has no `ssh_key`. |
| `organization not found in the repository: no orgs/<OID>/index.yaml on branch <branch>` | No `orgs/<OID>/index.yaml` on the configured branch. |
| `failed to apply configuration: file not found: <path>` | An `include:` path does not exist, or it is a wildcard. |
| `failed to apply configuration: yaml: ...` | A YAML syntax error in an included file. |
| `invalid version found` | An included file has no `version: 3`. |
| `failed using secret ssh_key ... RECORD_NOT_FOUND` | The secret named in `ssh_key` does not exist in the organization. |
| `ssh: no key found` | `ssh_key` holds a literal value that is not a private key. |
| `failed to clone repo: repository not found` | Wrong URL, or the deploy key is not on that repository. |
| `couldn't find remote ref "refs/heads/<branch>"` | The branch does not exist. |
| `failed to push (the SSH key needs write access ...): ... marked as read only` | The deploy key has no write access. |
| `failed to push (...): ... protected branch hook declined` | A push to a branch that requires pull requests. |
| `requires <permission>` | The extension was subscribed before it needed that permission. Run `limacharlie extension rekey --name ext-git-sync --oid <OID>`. |

The tutorial's [troubleshooting section](../../../1-getting-started/mssp-iac-tutorial.md#troubleshooting) explains each one.

[Infrastructure](infrastructure.md)
