# Resource ACLs

Resource ACLs restrict who can read the content of specific sensors and Config Hive records inside an organization. Use them when part of an org holds sensitive data, such as a mail feed with PII, that only some users should see.

You restrict a resource by tagging it `acl:<scope>`, and you control who holds a scope with a record in the `acl` hive.

ACLs are opt-in. An organization with no `acl:` tags behaves exactly as before.

## How it works

- **Metadata stays visible, content is gated.** Everyone with normal org permissions still sees that a sensor or record exists, along with its name, hostname, tags and online status. Only what is inside is restricted.
- **ACLs only restrict.** A caller needs the normal permission first (for example `sensor.get` or `secret.get`), then membership in the scope. Scope membership never grants a permission.
- **Multiple scopes are AND.** A resource tagged `acl:hr` and `acl:finance` is readable only by members of both. Adding a tag can only narrow access.
- **Missing scopes lock.** An `acl:` tag with no matching scope record, or with a disabled or expired one, locks the resource for everyone. Deleting a scope record does not unlock anything.
- **Current tags apply.** Restriction follows the tags a sensor has now. Tagging a sensor hides its full history. Removing the tag exposes it again.

## What is restricted

| Visible to anyone with org permissions | Restricted to scope members |
| --- | --- |
| Sensor list: hostname, platform, tags, online status, last seen | Sensor telemetry: timeline, historical events, Replay results |
| Hive record name, `usr_mtd` (tags, enabled, expiry, comment), `sys_mtd` | Hive record `data` |
| Artifact metadata | Artifact content and original logs |
| Output names | Tasking the sensor, output samples |
| Sensor counts, dashboards, tag search | Detections from restricted sensors (hidden, not redacted) |

A few details:

- A restricted hive record comes back with its metadata intact and `data` replaced by `{"acl_restricted": true}`. Its `etag` is computed over that redacted view. Writing the marker back as data, or a conditional write using the redacted `etag`, is rejected, so a sync from a restricted view cannot erase the real content.
- Fetching a restricted record for execution, such as a playbook or AI agent, is refused instead of redacted. The same goes for a restricted lookup that a Replay request reads with [`use_org_lookups`](../../5-integrations/services/replay.md#reading-your-organizations-lookups). A `hive://secret/...` reference to a restricted secret is left unresolved for callers outside its scope. In an extension request parameter, such as the Playbook extension's `credentials`, the request is refused with `ACL_CONTENT_RESTRICTED`. The scopes checked are those of the user or key that made the request, or the `acl_scopes` of the D&R rule that sent it.
- Tasking a restricted sensor is refused for every command.
- A detection is hidden when its sensor, or any sensor that contributed to a stateful detection, is restricted for the caller.
- Restricted records are dropped from results rather than reported as an error, so searches, timelines and detection lists return fewer rows. Two analysts running the same query can legitimately get different totals.
- Enforcement on investigation expansion only starts once the org has at least one sensor carrying an `acl:` tag. What an extension is told about a request is enforced once the org has at least one sensor or Hive record carrying an `acl:` tag, so an organization that tags only Hive records, such as playbooks and secrets, is covered. Direct reads of a restricted hive record are gated either way.
- Never tag a record that sensors or adapters fetch through the public (unauthenticated) endpoint, such as an external adapter config. That path has no caller to resolve, so it refuses the record and the affected adapters keep running on their last known-good configuration.

## Permissions

| Permission | Allows |
| --- | --- |
| `acl.get` | Read scope records and list the resources tagged with a scope |
| `acl.set` | Create, change and delete scope records, and add or remove any `acl:` tag |

The `Owner` and `Administrator` roles include both. The user who creates a new organization gets both. Permissions are stored when a role is assigned, so users who got one of these roles before it included these permissions, and the creators of older organizations, do not have `acl.get` or `acl.set` until the role is assigned again or the permissions are granted directly. Both can be granted individually to users and API keys.

`acl.set` does **not** grant read access. An administrator who can edit scopes still sees nothing restricted until they add themselves as a member. Since an `acl.set` holder can add themselves to any scope, treat `acl.set` as equivalent to seeing everything and grant it accordingly.

## Setting up a scope

The steps below use the [CLI](../../6-developer-guide/sdks/index.md). The same operations are available through the REST API and the SDKs.

### 1. Create the scope record

The record name is the scope name. This record creates scope `mailsec`:

```yaml
# mailsec.yaml
data:
  members:
    - type: user
      id: "<user UID>"
    - type: api_key
      id: "mail-pipeline"
    - type: group
      id: "<organization group ID>"
  warn_only: true
```

```bash
limacharlie hive set --hive-name acl --key mailsec --input-file mailsec.yaml --enabled
```

Always pass `--enabled`. A disabled scope locks every resource tagged with it, including for its members.

Starting with `warn_only: true` is recommended. See [Warn-only mode](#warn-only-mode).

### 2. Tag the resources

Sensors:

```bash
limacharlie tag add --sid <SID> --tag acl:mailsec
limacharlie tag mass-add --selector 'hostname contains "mail"' --tag acl:mailsec
```

Installation keys, so every sensor or adapter enrolled with the key gets the tag:

```bash
limacharlie installation-key create --description "mail adapters" --tags acl:mailsec
```

Hive records, such as secrets and extension configs:

```bash
limacharlie hive set --hive-name secret --key mail-imap-password --tag-add acl:mailsec
```

Each of these requires `acl.set` in addition to the usual permission (`sensor.tag`, `ikey.set`, or the hive's own `set` or `set.mtd` permission).

### 3. Check the result, then enforce

While the scope is warn-only, watch the organization errors for `acl/mailsec` entries. Each one names a user or key that would have been denied. Add the ones who should have access, then set `warn_only: false` (or remove it) and apply the record again.

To list the hive records carrying a scope:

```bash
limacharlie api 'orgs/{oid}/acl/mailsec/resources'
```

This returns metadata only, grouped by hive, and requires `acl.get`. Use `limacharlie tag find --tag acl:mailsec` for sensors.

If some Hives cannot be read while the list is built, the list would be missing resources, so the call fails with the error code `INCOMPLETE_RESULT` and a `skipped_hives` map of Hive name to error code: HTTP `503` when a retry can help, HTTP `413` when the matching records of those Hives are too large to read in one answer. Pass `allow_partial=true` to get the partial list instead (HTTP `200`, with `"partial": true` and `skipped_hives` in the body). Hives you have no permission to read are never reported.

```bash
limacharlie api 'orgs/{oid}/acl/mailsec/resources?allow_partial=true'
```

See [Large and Incomplete Results](../../8-reference/faq/large-and-incomplete-results.md#incomplete_result) for what each answer means and what to do.

## Scope records

| Field | Description |
| --- | --- |
| `members` | List of principals holding the scope. An empty list is valid and locks the scope's resources for everyone. |
| `members[].type` | `user`, `api_key` or `group`. |
| `members[].id` | For `user`, the user's UID or email. For `api_key`, the org API key's name. For `group`, the organization group ID. |
| `warn_only` | `true` to report instead of enforce. Defaults to `false`. |

Scope record names must be lowercase. `acl:` tags and `acl_scopes` entries are lowercased automatically, so `acl:MailSec` refers to the `mailsec` record. Names cannot be empty or contain `,`, `/`, spaces, tabs, line breaks or control characters.

Record `usr_mtd` works as in any hive, with one difference in effect: disabling or expiring a scope record **locks** its resources rather than releasing them.

Notes on members:

- Prefer the UID for users. A member listed by email matches web app sessions and `limacharlie auth login` sessions, but not the user's personal API keys. A UID member covers both.
- A `user` member never matches an org API key, even one named after the user.
- Records are limited to 64 KiB.

## Warn-only mode

With `warn_only: true`, a scope is not enforced on reads and tasking. Every caller is treated as a member there, so tagged resources behave as if the tag was absent. Every access the scope would have denied is reported as an organization error under the component `acl/<scope>`, naming the user or key and the resource.

Use it to roll out a scope without locking out analysts or cutting a SIEM feed by surprise.

- The org keeps one error entry per scope, holding the most recent violation. Reports are throttled to about one per scope every 15 minutes.
- Members of the scope are never reported.
- Warn-only does not relax tag writes. `acl.set` is still required to add or remove `acl:` tags.
- Warn-only does not relax D&R rules. `extension request` and `start ai agent` are still refused on tagged events unless the rule lists the scope in `acl_scopes`.
- Setting `acl_scopes` on an output or D&R rule still requires real membership or `acl.set`.
- Warn-only does not apply to a disabled or expired record. Those still lock.
- Outputs are covered too. A record that would have been withheld from an output is normally delivered and reported. The first records after a platform restart may still be withheld for a short time.

## Outputs

Events and detections from restricted sensors are **excluded from outputs by default**. This includes outputs that existed before the tag was added, so tagging a sensor removes its data from your SIEM feed unless you opt the output in.

To opt an output in, set `acl_scopes` to the list of scopes it may carry:

```yaml
# output.yaml
dest_host: siem.example.com:6514
acl_scopes:
  - mailsec
```

```bash
limacharlie output create --name siem --module syslog --type event --input-file output.yaml
```

- A record reaches the output only if every `acl:` tag on its sensor is listed.
- To set `acl_scopes`, the caller needs `acl.set` or membership in every listed scope. The check runs when the output is saved. Later membership changes do not affect an existing output.
- Reading samples of an opted-in output requires membership in all of its scopes.
- Every deployment event about a sensor (such as `enrollment`, `sensor_clone` or `sensor_crash`), artifact events and artifact detections follow the sensor's `acl:` tags like its other events. A `deleted_sensor` event can arrive without them, because the sensor's tags may already be gone.
- Records with no sensor, such as billing events, are not affected.
- Live streams, which the web app and `limacharlie stream` open, carry only the scopes the viewer holds. `acl.set` is not a bypass there, since opening a stream is reading content.
- Exporting query or Replay results to an output drops **every** restricted record, whatever scopes you hold and whatever the output names. An export is a shared org-level archive, so it is built the same way for everyone.
- Long-term retention outputs keep everything, including restricted records, so that later searches still enforce correctly. Their samples are not readable through the sample view.

## D&R rules

D&R rules cannot add or remove `acl:` tags. The `add tag`, `remove tag`, `add hive tag` and `remove hive tag` actions reject them, because rules run without a user identity to check `acl.set` against.

Two response actions send event content outside the platform and are refused on events from restricted sensors: `extension request` and `start ai agent`. [`start workflow`](../../3-detection-response/workflows/triggers.md#from-a-dr-rule) follows the same `acl_scopes` rules, and is also refused on content of which a part couldn't be read for its scopes, whatever the rule lists. The [`ask ai`](../../8-reference/detection-logic-operators.md#ask-ai) detection operator sends event content to an AI provider and is refused the same way: it produces an operator error and the rule does not match. To allow them, list the scopes in the rule's `acl_scopes` field, next to `detect` and `respond`:

```yaml
detect:
  event: NEW_DOCUMENT
  op: ends with
  path: event/FILE_PATH
  value: .eml
respond:
  - action: extension request
    extension name: ext-reliable-tasking
    extension action: task
    extension request:
      sid: '{{ .routing.sid }}'
      task: '{{ "os_version" }}'
acl_scopes:
  - mailsec
```

- The action is allowed only when every `acl:` scope on the event's sensor is in `acl_scopes`.
- This also applies to rules on a sensor's deployment events, its artifacts, detections made from its artifacts, and [scheduled events](../../8-reference/schedule-events.md) that run per sensor. If the tags of a restricted sensor cannot be read for a moment, the action is refused for that event, whatever the rule lists.
- Rules that an extension installs, for example to turn detections into cases, act on detections from a restricted sensor only when the extension's key is a member of the scope. See [Extensions](#extensions).
- Changing `acl_scopes` requires `acl.set` or membership in every scope in the new list. Removing all scopes requires `acl.set`.
- Editing other parts of the rule does not require membership, as long as `acl_scopes` is unchanged. Include `acl_scopes` whenever you rewrite the whole rule. `limacharlie dr set --detect ... --respond ...` writes only `detect` and `respond`, which counts as removing every scope.
- The rule's scopes are forwarded to the extension, which uses them to decide what the request may reach.
- Whoever may read what the action started sees what the rule passed in, also without the scope: the sessions of an AI agent, or whatever the extension keeps. Name a scope only in rules whose action may have the content. The runs of a workflow are the exception: they [stay restricted to the scope](../../3-detection-response/workflows/operations.md#restricted-runs).
- `start workflow` is the strictest of the four. When the tags of the matched content cannot be read, or one is not a valid scope name, the start is refused, whatever `acl_scopes` says. Once started, the workflow reads with its own API key: without membership, its steps cannot read the sensor's events and detections. See [Sensors with an `acl:` tag](../../3-detection-response/workflows/triggers.md#sensors-with-an-acl-tag).
- `report` and `task` actions are not affected. Their results go through channels that are already gated.
- A refused action does not disable the rule. The refusal shows up as a rate-limited org error naming the rule, the action and the scope, and the rule keeps running for the sensors it is allowed to act on.

### Rules written by an API key: `*`

A rule written by an org API key can list `*` instead of scope names:

```yaml
acl_scopes:
  - '*'
```

`*` stands for the scopes that API key is a member of, looked up each time the rule fires. The rule follows the key's membership. Add the key to a scope and the rule can act on that scope's sensors within a few minutes. Remove it and the rule is refused again. No rule edit is needed either way.

This is how rules installed by extensions work. An extension writes its rules with its own API key and cannot know your scope names ahead of time, so its rules list `*`. To let an extension's rules act on restricted sensors, add the extension's key to the scope, as described in [Extensions](#extensions).

- `*` never grants more than the key holds. Every `acl:` scope on the event's sensor must still be covered, by a named scope or by the key's membership.
- Only an org API key can write a rule that lists `*`, or change the content of one. A user session or a personal API key gets `UNAUTHORIZED`, whatever permissions it holds. Remove `*` from the list to take the rule over as a user.
- Users can still enable, disable, tag, rename and set an expiry on such a rule. A configuration sync that re-applies the rule unchanged also works.
- The platform records which key `*` stands for in the rule's `acl_scopes_author` field. It sets this field itself and ignores any value you send. If another API key rewrites the rule, that key becomes the author and the rule acts with its scopes from then on.
- `*` can sit next to named scopes. The named scopes follow the rules above.
- No scope record can be named `*`, so an `acl:*` tag locks a resource for everyone.

## Extensions

An extension acts through its own org API key, named `_<extension name>-<uuid>`. To let an extension read or task restricted resources, add that key's name as an `api_key` member of the scope.

Many extensions install their own D&R rules, for example to receive a sensor's reply or to run on a schedule. Those rules list `*` in `acl_scopes`, so the same membership covers them. Until the extension's key is a member of a sensor's scopes, its rules are refused for that sensor and the org error says so. After you add or remove the key, allow a few minutes for the change to apply.

Membership is matched on the key's name. If an extension's key name ever changes, add the new name to the scope again.

- The Playbook extension refuses to run a playbook tagged with a scope unless the user, key or D&R rule that requested the run holds that scope, and it can read a tagged playbook only once its own key (`_ext-playbook-<uuid>`) is a member. Tag a secret to limit who can use it as a playbook's `credentials`. See [Restricting who can run a playbook](../../5-integrations/extensions/limacharlie/playbook.md#restricting-who-can-run-a-playbook).
- Extensions also receive the scopes held by the user or rule that made the request, and are expected to honor them.
- Reliable Tasking checks both. A sensor is skipped with reason `creator_not_member` when the task's creator does not hold the sensor's scopes, and with `extension_not_member` when the extension's key does not. Skipped tasks are not retried; re-create them after fixing membership.

## Infrastructure as Code

Scope records are ordinary hive records in the `acl` hive, so `limacharlie hive list|get|set --hive-name acl` and the SDK hive clients work on them. Recent CLI releases also add `--hive-acl` to `sync pull` and `sync push`; run `limacharlie sync pull --help` to check yours.

The Infrastructure extension includes the `acl` hive only when its identity holds both `acl.get` and `acl.set`. Pushing any record or sensor change that adds or removes an `acl:` tag also requires `acl.set`.

## Errors

| Code | Meaning |
| --- | --- |
| `ACL_CONTENT_RESTRICTED` | HTTP 403. The caller is not a member of every scope on the resource. |
| `UNAUTHORIZED_ACL_TAG` | HTTP 401. Adding or removing an `acl:` tag on a sensor or installation key without `acl.set`. |
| `UNAUTHORIZED` | HTTP 400. The same refusal for a hive record's `acl:` tags or a D&R rule's `acl_scopes`, including a user changing the content of a rule that lists `*`, and a refused fetch of a restricted record for execution. |
| `ACL_TAG_TTL_NOT_ALLOWED` | HTTP 400. `acl:` tags cannot have a TTL. |
| `INVALID` | HTTP 400. Writing a record whose data is the redaction marker, or writing with the etag of a redacted read. |
| `ACL_SCOPE_UNAVAILABLE` | HTTP 400, retriable. Membership could not be resolved while saving an output. |
| `ACL_SCOPES_UNAVAILABLE` | HTTP 400, retriable. Membership could not be resolved while saving a D&R rule's `acl_scopes`. |

Only `ACL_CONTENT_RESTRICTED` and `UNAUTHORIZED_ACL_TAG` come back in a machine-readable `error_code` field. The others carry the code in the error message.

When membership cannot be resolved on other paths, the API returns a generic retriable error, or a 403 for output samples. Restricted content stays locked and unrestricted content is not affected. On read paths this failure is silent: you get an empty result or a redacted record rather than an error.

## Limits and behavior to know

- **Propagation.** Tag changes usually apply within seconds. Membership changes also usually apply within seconds. Both apply within about 6 minutes at most.
- **Enrollment.** Tags from an installation key are applied right after enrollment, not atomically with it, so a new sensor can be briefly unrestricted. Sensors enrolled before you tagged the key keep the tags they were given then. Tag those individually.
- **Deleting is not gated.** Deleting a sensor, a hive record or an installation key does not require `acl.set` or membership. Deletion destroys content instead of exposing it. Deleting an installation key does not remove tags from sensors already enrolled.
- **Tag TTLs.** `acl:` tags cannot expire, so a restriction is never removed silently.
- **IOC search.** Object and IOC searches still list the sensors that saw a value, including restricted ones. Only event content is gated.
- **Audit logs** are not restricted, and every ACL change is audited: `acl:` tag writes on sensors and installation keys, and scope record writes as ordinary hive changes.
- **Billing and quota.** Restricted telemetry counts like any other telemetry.
- **LimaCharlie operations** hold a separate org-wide permission that ACLs never gate, which is what makes support possible.

## Troubleshooting

If a user reports that data disappeared:

1. Check whether the org has any `acl:` tags (`limacharlie tag list`). If not, ACLs are not involved.
2. Check that each `acl:` tag in use has a matching `acl` hive record that is enabled and not expired. A tag without one locks its resources.
3. Check that the user or key is a member of **every** scope on the missing resources. For personal API keys, the member must be listed by UID.
4. Check the outputs. Existing outputs stop receiving a sensor's data once it is tagged, until they list the scope in `acl_scopes`.
5. Check the org errors for `cannot run "extension request"`. An extension stopped working on a tagged sensor because its API key is not a member of the scope. Add the key named `_<extension name>-<uuid>` to the scope.
6. If you removed a member and they can still read, allow up to six minutes. Beyond that, remove their platform access and contact support.

To un-restrict a resource, remove the `acl:` tag from it. Deleting or disabling the scope record does the opposite and locks it.

## See also

- [User Access](user-access.md)
- [API Keys](api-keys.md)
- [Sensor Tags](../../2-sensors-deployment/sensor-tags.md)
- [Config Hive](../config-hive/index.md)
- [Designing Access](designing-access.md)
- [Email Security: Controlling Access to Mail Content](../../email-security/access-control.md)
- [Reference: Permissions](../../8-reference/permissions.md)
