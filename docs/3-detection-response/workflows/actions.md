---
description: What a Workflows step can call - native LimaCharlie actions, extension actions, sensor isolation, HTTP requests, policy connections and vendor connectors.
---

# Actions and connectors

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

Every action is allowed by the workflow's policy, never by the source. The policy is a `workflow_policy` record with the same name as the workflow:

```json
{
  "sha256": "<digest of the approved source>",
  "allow_manual": true,
  "dr_rules": ["general.register-device"],
  "identity": "hive://secret/inventory-key",
  "http_hosts": ["inventory.example.org", "slack.com"],
  "extensions": ["ext-cases/create_case"],
  "connections": {
    "team": {"host": "slack.com", "secret": "hive://secret/slack-bot", "kind": "bearer"}
  }
}
```

| Field | Allows |
| --- | --- |
| `sha256` | The one source digest that may run |
| `allow_manual` | Starts through the API, CLI and console by callers with `workflow.exec` |
| `dr_rules` | Starts from these D&R rules, as `<hive>.<rule name>`, for example `general.register-device` |
| `identity` | The API key LimaCharlie actions run as, as a `hive://secret/<name>` reference to a secret holding the key |
| `http_hosts` | Exact public host names HTTP and connector steps may reach. No wildcards. |
| `extensions` | `extension/action` pairs that `extension` and extension-backed `lc` steps may call |
| `connections` | Named credentials for HTTP and connector steps. See [Connections](#connections). |
| `webhook_secret`, `allow_schedule`, `allow_subflow` | See [Triggers](triggers.md) and [subflow](language.md#subflow) |
| `shared_connections` | Aliases for [shared connections](governance.md#shared-connections) |
| `tables` | Read or write access to [shared tables](data.md#shared-tables) |
| `inspect_seconds`, `inspect_fields` | [Inspection](data.md#inspect-run-fields) of named run fields |
| `require_review`, `require_tests`, `paused`, `max_active`, `max_starts_per_hour`, `owner` | [Release gates and start limits](governance.md#release-gates) |
| `monitor` | [Monitors](governance.md#monitors) |
| `ai_agents`, `ai_max_budget_usd`, `ai_max_steps` | [AI answers](requests.md#ai-answers) |
| `private_actions` | [Private actions](requests.md#private-actions) |

These fields belong only in the policy. A source that holds any of them at its top level is refused. Every field is optional, and a policy without them behaves as before. A policy change that adds a grant is checked again before it is saved.

Steps run with exactly the permissions of the identity key. Give that key only the permissions its steps need. A step that changes something (a "write") is sent once and is never retried automatically when its outcome is uncertain. See [Outcomes](operations.md#outcomes).

## Find an action

In a console with the action library, search for what you want to do, then pick the action. LimaCharlie actions are grouped by product, next to the actions of your extensions, vendor [connectors](#connectors) and workflow steps. Each choice shows its fields, what it returns, the permissions it needs and whether the policy still has to grant it.

The list depends on your organization's region and subscriptions. If an action is not listed, do not assume you can use it: check `limacharlie workflow catalog`. A listed action still needs the [key permissions](#limacharlie-actions) and the product it reads or changes.

## LimaCharlie actions

Use `{"use": "lc", "action": "<name>", "with": {...}}`. The policy must have an `identity`, and actions backed by an extension also need that pair in `extensions` and a subscription to the extension. `with` accepts only the listed fields; the organization always comes from the run, never from `with`.

Refer to a returned field as `$<step id>.<field>`, for example `$found.entities.0.id`. A list action returns one page. Where `limit` is optional in the [product tables](#product-actions), it defaults to 10 and is at most 100; pass `next_cursor`, `next_page_token` or `continuation_token` back to read on. Times are Unix seconds.

### Core actions

| Action | Kind | Required fields | Optional fields | Policy `extensions` entry | Key permission |
| --- | --- | --- | --- | --- | --- |
| `detection.get` | read | `detect_id` | | | `insight.det.get` |
| `detection.list` | read | `start`, `end` (Unix seconds) | `limit`, `cursor`, `cat`, `sid` | | `insight.det.get` |
| `insight.ioc.search` | read | `type`, `name`, `info` (`summary` or `locations`) | `limit` | | `insight.evt.get` |
| `lookup.get` | read | `name` | | | `lookup.get` |
| `sensor.tags.get` | read | `sid` | | | `sensor.get` |
| `sensor.isolation.get` | read | `sid` | | | `sensor.get` |
| `sensor.tag.add` | write | `sid`, `tags` | `ttl` (seconds) | | `sensor.tag` |
| `sensor.tag.remove` | write | `sid`, `tag` | | | `sensor.tag` |
| `case.create` | write | `summary` | `severity`, `detection` | `ext-cases/create_case` | `ext.request` |
| `case.update` | write | one of `case_number`, `detect_id`, `case_group_key` | `status`, `note`, `reopen_if_closed` | `ext-cases/update_case` | `ext.request` |
| `case.ingest_detection` | write | `detect_id`, `cat` | `source`, `priority`, `routing`, `detect`, `detect_mtd`, `summary` | `ext-cases/ingest_detection` | `ext.request` |
| `case.count` | read | | | `ext-cases/get_case_count` | `ext.request` |
| `feedback.notify` | write | `channel`, `question`, `feedback_destination` | `case_id`, `acknowledged_content`, `timeout_seconds`, `timeout_content` | `ext-feedback/request_acknowledgement` | `ext.request` |
| `feedback.ask` | write | `channel`, `question`, `feedback_destination` | `case_id`, `timeout_seconds`, `timeout_content` | `ext-feedback/request_question` | `ext.request` |
| `reliable_task.create` | write | `sid`, `task`, `ttl` | `context` | `ext-reliable-tasking/task` | `ext.request` |
| `reliable_task.list` | read | `sid` | | `ext-reliable-tasking/list` | `ext.request` |
| `ai_agent.run` | write | `name` | `data` | AI agent record | `ai_agent.exec` |
| `playbook.run` | write | `name` | `data` | `ext-playbook/run_playbook` | `ext.request` |

- `sid` must be a sensor ID in canonical UUID form. A sensor of another organization fails authorization.
- `feedback_destination` must be `case`. A Feedback answer does not resume the run; use an [approval](operations.md#approvals) for decisions.
- `reliable_task.create` targets one sensor. `task` must be a literal command in the source, not a reference. `context` defaults to the run's operation ID, which comes back on the sensor's receipt. A receipt confirms delivery, not the effect.
- `ai_agent.run` starts a session from a literal agent name and returns only its `session_id`. The gateway resolves the agent credentials. The workflow continues without waiting for the session to finish.
- `playbook.run` takes a literal playbook name. The policy identity authenticates the gateway request. The playbook receives its name and data only. It cannot use the workflow key.
- `case.create` has no idempotency key. When its outcome is uncertain, check Cases before starting another run. `case.update` returns `updated: 0` when no case matched, which is not a failure.
- An extension answer that carries an `error` fails a read and makes a write's outcome `unknown`.

### Product actions

These need no policy `extensions` entry. "Write, approval" means the step is [protected](#actions-that-need-approval).

#### Users, hosts and blast radius

Needs [Cloud Security](../../cloud-security/entity-pivot.md).

| Action | Kind | Required | Optional | Returns | Key permission |
| --- | --- | --- | --- | --- | --- |
| `entity.resolve` | read | `identifiers` (1 to 100 `{value, type?}`) | `at` | `results`, `index_ready` | `cloudsec.get` |
| `entity.search` | read | `q` | `kind` (`user`, `host`), `limit`, `cursor` | `entities`, `next_cursor`, `index_ready` | `cloudsec.get` |
| `entity.get` | read | `entity_id` | `sightings_days` | `card`, `index_ready`, `redirect_to` | `cloudsec.get` |
| `entity.sightings` | read | `entity_id` | `kind`, `since`, `until`, `limit`, `cursor` | `sightings`, `next_cursor`, `best_effort` | `cloudsec.get`, `insight.evt.get` |
| `entity.activity` | read | `entity_id` | `since`, `until`, `sources` | `sources` with `status`, `items`, `truncated` | `cloudsec.get`, plus [each source's](../../cloud-security/entity-pivot.md#permissions) |
| `entity.blast_radius` | read | `entity_id` | `since`, `until` | `sids`, `count`, `complete`, `status`, `truncated` | `cloudsec.get`, `sensor.get`; `insight.evt.get` for a complete result |

#### Endpoints, events and detection rules

| Action | Kind | Required | Optional | Returns | Key permission |
| --- | --- | --- | --- | --- | --- |
| `sensor.search` | read | | `selector`, `with_hostname_prefix`, `with_ip`, `is_online_only`, `with_tags`, `limit`, `continuation_token` | `sensors`, `continuation_token`, `warning` | `sensor.list` |
| `sensor.online` | read | `sid` | | `online` | `sensor.list` |
| `sensor.release` | write, approval | `sid` | | | `sensor.task` |
| `event.list` | read | `sid`, `start`, `end` (at most 24 hours) | `event_type`, `limit`, `cursor` | `events` (newest first), `next_cursor` | `insight.evt.get` |
| `event.get` | read | `sid`, `atom` | | `event` | `insight.evt.get` |
| `search.estimate` | read | `query`, `start`, `end` | `stream` | `stats.eventsInScope`, `stats.billedEvents`, `stats.estimatedPrice` | `insight.evt.get` |
| `search.query` | read | `query`, `start`, `end` | `stream`, `limit` | `rows`, `count`, `partial` | `insight.evt.get` |
| `domain.details` | read | `hostname` | | `domain`, `age`, `registration`, `zone` | `org.get` |
| `rule.list` | read | | `limit`, `cursor` | `records`, `next_cursor` | `dr.list` |
| `rule.get` | read | `name` | | `data.detect`, `data.respond`, `sys_mtd.etag`, `usr_mtd.enabled` | `dr.list` |
| `rule.test` | read | `name`, `events` | `stream` | `did_match`, `stats`, `results`, `partial` | `dr.list`, `insight.evt.get` |
| `rule.replay` | read | `name`, `sid`, `start`, `end` | `limit` | `did_match`, `stats`, `results`, `partial` | `dr.list`, `insight.evt.get` |
| `rule.validate` | read | `name`, `rule` | | | `dr.set` |
| `rule.set_enabled` | write, approval | `name`, `enabled`, `etag` | | | `dr.list`, `dr.set` |

The `rule.*` actions cover general rules only. A missing domain age is inconclusive, not a sign of a new domain.

Use `search.estimate` to validate an LCQL query and see its estimated cost. `search.query` returns up to `limit` rows from the first page. Both default to the `event` stream and also accept `detection` or `audit`.

Workflows reads the first search page before it applies `limit`. A page larger than 128 KiB fails the step even with `limit` set to 1. Narrow the time range or select fewer fields in the query.

Use `rule.test` with an array of 1 to 20 event objects. Choose `event` (default), `detect` or `audit` to match the rule. Use `rule.replay` for stored events from one endpoint. Its limit applies to events processed. Neither runs the rule's response actions.

Search and stored replay accept a window of up to 24 hours. Before scanning, each action checks a fresh estimate and stops if it cannot confirm both zero billed events and zero estimated cost. Estimates can change as data arrives. The monthly workflow run limit does not cap search or replay charges. Check `partial` before interpreting a result. A partial page with no matches cannot rule out matches elsewhere.

#### Cases

Needs the Cases extension. These actions do not need it in the policy `extensions`.

| Action | Kind | Required | Optional | Returns | Key permission |
| --- | --- | --- | --- | --- | --- |
| `case.search` | read | | `search`, `status`, `severity`, `assignee`, `sid`, `limit`, `page_token` | `cases`, `next_page_token`, `total_counts` | `investigation.get` |
| `case.get` | read | `case_number` | | `case`, `events` | `investigation.get` |
| `case.entities` | read | `case_number` | | `entities` | `investigation.get` |
| `case.note` | write | `case_number`, `content` | | `event` | `investigation.set` |
| `case.add_entity` | write | `case_number`, `entity_type`, `entity_value` | `note`, `verdict` | `entity` | `investigation.set` |
| `case.assign` | write | `case_number`, `assignees` | | `case.assignees` | `investigation.set` |

`case.assign` replaces the assignee list, so send everyone who should stay assigned.

#### Email Security

Needs [Email Security](../../email-security/remediation.md). `msg_uuid` is the durable message ID.

| Action | Kind | Required | Optional | Returns | Key permission |
| --- | --- | --- | --- | --- | --- |
| `email.message.get` | read | `msg_uuid` | | `message` | `mailsec.get` |
| `email.message.list` | read | | `mailbox`, `sender_email`, `sender_root_domain`, `link_domain`, `attachment_sha256`, `campaign_id`, `group_id`, `verdict`, `severity`, `state`, `direction`, `flagged`, `user_reported`, `q`, `since`, `until`, `limit`, `cursor` | `messages`, `next_cursor` | `mailsec.get` |
| `email.message.similar` | read | `msg_uuid` | | `messages` | `mailsec.get` |
| `email.campaign.get` | read | `campaign_id` | | `campaign` | `mailsec.get` |
| `email.campaign.members` | read | `campaign_id` | `limit`, `cursor` | `members`, `next_cursor` | `mailsec.get` |
| `email.message.quarantine`, `.restore`, `.release`, `.trash`, `.move_to_spam`, `.banner`, `.unbanner` | write | `msg_uuid` | `reason` | `result`, `action_id` | `mailsec.act` |
| `email.bulk.preview` | read | `action`, `msg_uuids` (1 to 500) | | `summary`, `member_count`, `messages`, `confirm` | `mailsec.get` |
| `email.bulk.execute` | write, approval | `action`, `msg_uuids`, `confirm` | `reason` | `bulk_id`, `state`, `counts` | `mailsec.act` |
| `email.bulk.status` | read | `bulk_id` | | `state`, `counts` | `mailsec.get` |

A single-message write can complete without moving anything: check `result`, which is `ok`, `alert_only`, `skipped` or `pending`. A free-text search (`q`) also needs a time or indexed filter.

#### Cloud Security

| Action | Kind | Required | Optional | Returns | Key permission |
| --- | --- | --- | --- | --- | --- |
| `cloud.finding.list` | read | | `account`, `severity`, `status`, `rule_id`, `owner`, `q`, `limit`, `cursor` | `findings`, `next_cursor` | `cloudsec.get` |
| `cloud.finding.get` | read | `finding_id` | | `finding` | `cloudsec.get` |
| `cloud.graph.neighbors` | read | `urn` | `limit` | `graph`, `truncated` (one hop) | `cloudsec.get` |
| `cloud.asset.sensors` | read | `urn` | | `resolved`, `unresolved` | `cloudsec.get` |
| `cloud.finding.resolve` | write, approval | `finding_id`, `kind` (`mitigated`, `accepted`, `false_positive`), `reason` | `expires_at` | | `cloudsec.set` |

## Extension actions

`{"use": "extension", "action": "ext-cases/create_case", "with": {...}}` calls any extension action that is listed literally in the policy `extensions`. `with` is sent as the request data. Every extension call is treated as a write.

The action library lists the user-facing actions of the extensions your organization subscribes to, with the fields, choices and returned fields from each extension's schema. To run one:

1. Subscribe to the extension.
2. Add its `extension/action` pair to the policy `extensions`.
3. Give the identity key `ext.request`. The extension may require more.

If an extension's schema cannot be read, its actions are not listed. A schema does not say whether a request only reads, so treat each one as a change.

## Actions that need approval

`sensor.release`, `rule.set_enabled`, `email.bulk.execute` and `cloud.finding.resolve` must come immediately after an `approval` step. Neither step can have a `when`, no route may jump to the protected step, and only a signed-in user can approve or deny the change. This applies even when one vote is enough.

When you insert a protected action in the graph or list, the editor adds an approval if one is missing. Check the target on both steps for endpoint release. For bulk email, start with the preview, then check that the selection matches on both steps.

The pending approval names the next action. For a release it includes the sensor ID. For bulk email it includes the operation and counts of selected messages, actionable messages and distinct mailboxes. It omits message IDs, addresses and the confirmation token.

For a rule change or cloud finding resolution, the pending approval shows the identifier and proposed change when both are written directly in the step and the identifier is a short, simple name or ID. It omits dynamic values to protect run data. If the details are missing, verify the target and proposed change before approving. Tell approvers what to check, for example with a [question](requests.md#questions-to-people) on the approval or [inspection](data.md#inspect-run-fields) of earlier outputs.

### Release endpoint isolation

The `approval` step's `with` must be the same as the release step's, so the approval is for that sensor. Release only sets the desired state: an offline sensor applies it when it reconnects, so read the state afterwards.

```json
{
  "schema": 1,
  "inputs": {"sid": "string"},
  "steps": [
    {"id": "approve", "use": "approval", "timeout_seconds": 3600, "with": {"sid": "$input.sid"}},
    {"id": "release", "use": "lc", "action": "sensor.release", "with": {"sid": "$input.sid"}},
    {"id": "state", "use": "lc", "action": "sensor.isolation.get", "with": {"sid": "$input.sid"}}
  ]
}
```

### Bulk email remediation

The order is preview, approval, execute, with no other step in between. `execute` must use the same `action` and `msg_uuids` as the preview, and its `confirm`. The preview cannot have `when` or `on_error`.

```json
{
  "schema": 1,
  "inputs": {"msg_uuids": "array"},
  "steps": [
    {"id": "preview", "use": "lc", "action": "email.bulk.preview",
     "with": {"action": "quarantine_message", "msg_uuids": "$input.msg_uuids"}},
    {"id": "approve", "use": "approval", "timeout_seconds": 3600},
    {"id": "execute", "use": "lc", "action": "email.bulk.execute",
     "with": {"action": "quarantine_message", "msg_uuids": "$input.msg_uuids", "confirm": "$preview.confirm"}},
    {"id": "pause", "use": "wait", "timeout_seconds": 60},
    {"id": "status", "use": "lc", "action": "email.bulk.status", "with": {"bulk_id": "$execute.bulk_id"}}
  ]
}
```

`action` is one of `quarantine_message`, `trash_message`, `move_to_spam`, `restore_message`, `banner_message` or `unbanner_message`. `execute` returns once the job is accepted. A single `status` read may find it still running, so check `state` and `counts` before reporting success. Each step's output is limited to 128 KiB; split a selection that is too large. See [Bulk Remediation](../../email-security/remediation.md).

### Enable or disable a rule

Read the rule, approve, then change it with the `etag` you read. If the rule changed in the meantime, the step fails and changes nothing.

```json
{
  "schema": 1,
  "inputs": {"rule": "string"},
  "steps": [
    {"id": "current", "use": "lc", "action": "rule.get", "with": {"name": "$input.rule"}},
    {"id": "approve", "use": "approval", "timeout_seconds": 3600},
    {"id": "disable", "use": "lc", "action": "rule.set_enabled",
     "with": {"name": "$input.rule", "enabled": false, "etag": "$current.sys_mtd.etag"}}
  ]
}
```

### Resolve a cloud finding

This records a disposition and reason. It does not change the cloud resource: fix that first, or use `accepted` with an `expires_at` to accept the risk for a limited time. See [Findings](../../cloud-security/findings.md).

```json
{
  "schema": 1,
  "inputs": {"finding": "string", "reason": "string"},
  "steps": [
    {"id": "evidence", "use": "lc", "action": "cloud.finding.get", "with": {"finding_id": "$input.finding"}},
    {"id": "approve", "use": "approval", "timeout_seconds": 3600},
    {"id": "resolve", "use": "lc", "action": "cloud.finding.resolve",
     "with": {"finding_id": "$input.finding", "kind": "mitigated", "reason": "$input.reason"}}
  ]
}
```

## Example: blast radius of a user or host

Start from an email address, hostname or other identifier. This continues only when exactly one confirmed entity matches.

```json
{
  "schema": 1,
  "inputs": {"identifier": "string"},
  "steps": [
    {"id": "who", "use": "lc", "action": "entity.resolve",
     "with": {"identifiers": [{"value": "$input.identifier"}]}},
    {"id": "confirmed", "use": "branch",
     "when": {"expr": "steps.who.index_ready && size(steps.who.results) == 1 && size(steps.who.results[0].matches) == 1 && !steps.who.results[0].ambiguous"},
     "then": "radius", "else": "unresolved"},
    {"id": "radius", "use": "lc", "action": "entity.blast_radius",
     "with": {"entity_id": "$who.results.0.matches.0.entity_id"}},
    {"id": "result", "use": "transform",
     "with": {"sids": "$radius.sids", "count": "$radius.count", "complete": "$radius.complete"}},
    {"id": "done", "use": "jump", "target": "$end"},
    {"id": "unresolved", "use": "transform",
     "with": {"review": "Check index readiness and candidate matches", "index_ready": "$who.index_ready"}}
  ]
}
```

Before you act on the result:

- **Check `complete`.** It is `false` when the index is not ready, the list was truncated (at most 100 sensors), the source did not answer, permission for sightings is missing or the entity was merged (`redirect_to`). An incomplete or empty list does not mean nothing else is affected.
- **Do not promote uncertain matches.** `possible` candidates are unconfirmed, and `ambiguous` means several confirmed entities matched. Both need a person to choose. See [identifiers and confidence](../../cloud-security/entity-pivot.md#identifiers-and-confidence).
- **A link is not proof of compromise.** The sensors are those linked to the user or host, such as hosts a user owns. Look at detections and activity before you isolate anything.

## Sensors and isolation

| `use` | Kind | Does |
| --- | --- | --- |
| `sensor.get` | read | Reads sensor information: `info.hostname`, `info.plat`, `is_online` and more |
| `sensor.isolate` | write | Requests network isolation |
| `sensor.verify` | read | Succeeds only when the sensor itself reports that it is isolated |

A `sensor.isolate` step must come right after an unconditional `approval` step and right before a `sensor.verify` step, all with the same `sid`. A route may enter that sequence only through its approval. Workflows never release isolation on their own: releasing it takes an approved [`sensor.release`](#release-endpoint-isolation) step.

## HTTP steps

`http.get`, `http.post`, `http.put`, `http.patch` and `http.delete` send one request to a public HTTPS host listed in the policy `http_hosts`:

```json
{"id": "tickets", "use": "http.get", "url": "https://api.example.com/v2/tickets",
 "connection": "tickets",
 "path": ["$input.queue", "open"],
 "query": {"assignee": "$input.user", "limit": "50"},
 "headers": {"Accept-Language": "en"},
 "pagination": {"cursor": "next_cursor", "parameter": "cursor", "items": "items", "max_pages": 5}}
```

| Field | Rules |
| --- | --- |
| `url` | A literal absolute `https` URL to a public DNS name. No IP address, port, user info or fragment. |
| `with` | The JSON body of `post`, `put` and `patch`. `get` and `delete` have none. |
| `connection` | A policy connection whose `host` is the URL's host. Adds its credential. |
| `path` | Up to 16 segments, literal or a reference to a string, each escaped and appended to the URL path |
| `query` | Up to 16 parameters with literal or reference string values. Use either `query` or a query string in `url`, not both. |
| `headers` | Up to 16 literal headers. Names that look like credentials (containing `auth`, `token`, `key`, `secret`, `cookie`, `session`, `password` and similar) and transport headers such as `Host` or `Content-Type` are refused. |
| `pagination` | `GET` only. Follows the cursor at `cursor` in each response into the `parameter` query parameter for at most `max_pages` (1 to 10) requests and concatenates the arrays at `items`. Check `more` and `next_cursor` if the page limit is reached. A repeated cursor fails the step. |

- The response body must be a JSON object, or empty, and at most 128 KiB. Any other body makes a read fail after retries and a write's outcome `unknown`. Redirects are not followed.
- A paginated step returns `items` and `count`. When it stops at `max_pages` with a cursor left, it also returns `more: true` and `next_cursor`.
- Each request carries an `X-LC-Workflow-Operation` header with the run's operation ID, which you can use to find the request at the receiving service. It is not an idempotency key.

## Connections

A connection gives an HTTP or connector step a credential without putting it in the source. Define connections only in the policy:

```json
"connections": {
  "team":    {"host": "slack.com", "secret": "hive://secret/slack-bot", "kind": "bearer"},
  "jira":    {"host": "example.atlassian.net", "secret": "hive://secret/jira", "kind": "basic"},
  "okta":    {"host": "example.okta.com", "secret": "hive://secret/okta", "kind": "api_key", "header": "Authorization"},
  "graph":   {"host": "graph.microsoft.com", "secret": "hive://secret/graph", "kind": "oauth2",
              "token_url": "https://login.microsoftonline.com/<tenant>/oauth2/v2.0/token"}
}
```

| `kind` | The secret holds | Sent as | Extra field |
| --- | --- | --- | --- |
| `bearer` | The raw token | `Authorization: Bearer <token>` | |
| `basic` | `user:password` | `Authorization: Basic <base64>` | |
| `api_key` | The raw header value | `<header>: <value>` | `header` (required) |
| `oauth2` | JSON `{"client_id", "client_secret", "refresh_token"}`, optional `"scope"` | `Authorization: Bearer <access token>` | `token_url` (required, absolute `https`) |

- A connection's name is a slug; a policy has at most 16, counting [shared connections](governance.md#shared-connections).
- `host` and the host of `token_url` must both be in `http_hosts`. The credential is only ever sent to `host`.
- `oauth2` exchanges the refresh token at `token_url` with HTTP Basic client authentication on each attempt. A rotated refresh token is not saved back, so use a provider setting that keeps the stored refresh token valid, and replace the secret before it expires.
- A step header cannot have the same name as the connection's `header`.
- Store each secret in the [secrets manager](../../7-administration/config-hive/secrets.md) and grant the policy writer read access to it.

### Supply a credential

Workflows uses a credential that you create in the other product and store in your organization's `secret` hive. Sources and policies only name it.

1. In the vendor's product, create a token, key or OAuth grant with the least access the step needs. The catalog's `setup` text for each connector says what it needs.
2. Save it in a file, for example `secret.json`, in the format the connection `kind` expects:

    ```json
    {"secret": "<token>"}
    ```

    For `oauth2`, the value of `secret` is itself a JSON string: `{"secret": "{\"client_id\":\"...\",\"client_secret\":\"...\",\"refresh_token\":\"...\"}"}`.

3. Create the secret and enable it, then delete the file:

    ```sh
    limacharlie secret set --key slack-bot --input-file secret.json --enabled
    ```

4. Reference it from a policy connection as `hive://secret/slack-bot`. The policy writer needs `secret.get` on it.

Never put a credential in a source, run inputs, signal data, table values, simulation mocks or samples, or a review comment.

### Check a connection

To check the approved connection in the following example, run `limacharlie workflow connection check notify --connection team --action slack.send_message`.

A connection check asks the provider one fixed, read-only question with the stored credential, without starting a run. You choose only which approved connection and connector action to check, not a URL, header or credential.

```http
POST /connections/check
{"workflow": "notify", "connection": "team", "action": "slack.send_message"}
```

```json
{"status": "ok"}
```

It needs `workflow_policy.get`, `workflow_policy.set` and `secret.get`, and counts against the same rate limit as run starts. The workflow must have an approved policy, and a `connector` step in the approved source must use that `connection` with that `action`. The named action is not run. For example, checking `slack.send_message` calls Slack's `auth.test` and posts nothing.

| `status` | Meaning |
| --- | --- |
| `ok` | The provider accepted the credential for the check request |
| `denied` | The policy does not allow this check, or the credential was refused |
| `unsupported` | The provider has no check request |
| `unavailable` | The check could not complete, for example the provider did not answer as expected. Try again later. |

`ok` does not prove that the credential holds every permission or scope your steps need. Only connector connections can be checked, not connections used by `http.*` steps. The provider response is never returned.

## Connectors

A connector is a fixed vendor request built from named fields: `{"use": "connector", "action": "<name>", "connection": "<name>", "with": {...}}`. The connection's `host` and `kind` must fit the connector. Connectors take no `url`, `headers`, `path`, `query` or `pagination`, and `with` accepts only the fields the connector declares.

The [connector catalog](connectors.md) lists every action, its fields and its setup. Write actions return the vendor's receipt, for example `channel` and `ts` for `slack.send_message`, `id` and `web_url` for `teams.send_message`, `id`, `key` and `self` for `jira.create_issue`, and `sys_id` and `number` for `servicenow.create_incident`.

Connector notes:

- **Slack** answers most failures with HTTP 200 and `ok: false`. Token and scope errors block the run, rate limits are retried, other error codes fail the step, and server-side errors make the outcome `unknown`. The bot token needs `chat:write`.
- **Teams** posting needs a delegated `ChannelMessage.Send` grant, so use `oauth2` with a refresh token of a user who may post in that channel.
- **Okta** API tokens use the `SSWS` scheme: create an `api_key` connection with `header` `Authorization` and store `SSWS <token>` as the secret.
- **Jira** `description` is converted to a document with one paragraph per line. Jira has no idempotency key; add a unique label (for example the run ID) so you can search for an issue whose creation was uncertain.
- **ServiceNow** has no idempotency key either. Check for the incident before starting another run after an `unknown` outcome.
- A missing user causes `okta.get_user` to fail with a `404`. Handle it with [`on_error`](language.md#error-routes). For `slack.lookup_user_by_email`, `servicenow.get_user_by_email` and `hibp.get_account_breaches`, a lookup with no matches succeeds with `{"found": false}`. Branch on `found` to handle that case.

### Example: notify Slack about a user

```json
{
  "schema": 1,
  "inputs": {"login": "string"},
  "steps": [
    {"id": "user", "use": "connector", "action": "okta.get_user", "connection": "okta",
     "with": {"user": "$input.login"}, "on_error": "missing"},
    {"id": "post", "use": "connector", "action": "slack.send_message", "connection": "team",
     "with": {"channel": "C0123456789",
              "text": {"$expr": "'User ' + input.login + ' is ' + steps.user.status"}}},
    {"id": "done", "use": "jump", "target": "$end"},
    {"id": "missing", "use": "connector", "action": "slack.send_message", "connection": "team",
     "with": {"channel": "C0123456789", "text": {"$expr": "'No Okta user ' + input.login"}}}
  ]
}
```

Its policy needs `example.okta.com` and `slack.com` in `http_hosts` and the `okta` and `team` connections shown above.
