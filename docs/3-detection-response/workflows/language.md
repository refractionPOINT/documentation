---
description: The Workflows definition format (schema 1) - inputs, steps, references, expressions, conditions, routing, collections, subflows and error routes.
---

# Write a workflow

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

A workflow source is a JSON document. The service stores it byte for byte and the policy approves its exact SHA-256, so keep the file you review and the file you save identical.

```json
{
  "schema": 1,
  "inputs": {"sid": "string", "register": "boolean"},
  "steps": [
    {"id": "lookup", "use": "sensor.get", "with": {"sid": "$input.sid"}},
    {"id": "send", "use": "http.post", "when": {"ref": "$input.register", "equals": true},
     "url": "https://inventory.example.org/devices",
     "with": {"sid": "$input.sid", "hostname": "$lookup.info.hostname"}}
  ]
}
```

- `schema` is `1`.
- `inputs` maps each input name to a type: `string`, `number`, `boolean`, `object` or `array`. Every declared input is required.
- `steps` holds 1 to 64 steps, run in order unless a step routes elsewhere. Each step has a unique `id` (a slug) and a `use`.
- Duplicate JSON keys are refused.
- An optional root `triggers` object enables [webhook starts](triggers.md#signed-webhooks) and [schedules](triggers.md#schedules).
- An optional root `launch` list lets people [start the workflow from a selected item](triggers.md#start-from-a-selected-item), such as a detection or a sensor.
- Policy fields such as `tables` or `inspect_fields` are refused at the top level of a source.

Get the current list of step types, connector actions, input types and limits from the catalog: `limacharlie workflow catalog`, or **Step catalog** on the console's Workflows page.

## Edit a draft with the AI assistant

You can ask for edits before naming or saving a workflow. You need `workflow.set`, `ai_agent.get` and access to [AI Sessions](../../9-ai-sessions/user-sessions.md).

1. In the editor, open **AI assistant**, choose your AI Sessions profile if prompted and select **Start assistant**.
2. Type a request such as “Add a step that greets the person named in the input.” Review what you want to share and select **Send**.
3. When the editor updates the canvas, review the changes. Use **Undo** to reverse the edit or continue in the same conversation. For example, ask “End the greeting with an exclamation point.”

Each request identifies the current draft and its exact version automatically. **Sharing the definition is optional.** To change existing steps, review the source and include it with that request so the assistant can see what to keep. The definition can include destination organization IDs, Secret names and literal values. Keep credentials and sensitive data out of both the source and your messages.

When the assistant returns a change, the editor checks it against the draft you asked about and validates the proposed definition. If the checks pass and the draft is still current, the editor updates the **unsaved canvas** automatically. If you edit or rename the workflow while waiting, the old reply cannot overwrite your changes. Ask again from the updated draft.

If the assistant asks a question, answer it in the panel to continue. Tool requests can be denied or stopped; the panel does not grant them access. After a reconnect, an older reply cannot update the canvas automatically. Review the conversation and send a new request from the current draft.

Replies that contain only explanations or test suggestions leave the definition alone. A pasted proposal requires manual review. Missing [simulation mocks](operations.md#mock-steps-in-a-simulation) don't block a valid edit. Use **Test** to check the behavior. The assistant doesn't save, publish, change policy, perform live reads or start a run. Give the workflow a name before saving.

## References

A string that starts with `$` in `with`, `items`, `path` or `query` is a reference:

| Reference | Value |
| --- | --- |
| `$input.sid` | The `sid` input |
| `$lookup.info.hostname` | Field `info.hostname` of the output of step `lookup` |
| `$active.items.0.name` | Index arrays with decimal positions |
| `$item.value`, `$item.index` | The current element and its zero-based position, inside `map`, `filter` and `foreach` |
| `$fetch.device.info` | Field `info` of branch `device` of `parallel` step `fetch` |

A reference can only point to an input or an earlier step. A missing field, an out-of-range index or a reference to a step that was skipped fails the step. Every other string is a literal; strings inside inputs or action outputs are never evaluated.

<a id="choose-a-field-in-the-editor"></a>

### Use data from an earlier step in the editor

In the beta console, select **Data** next to **Actions** on the canvas to see **Available data**. It lists inputs and earlier outputs that the selected step can use. On narrow screens, open it from the destination field.

1. Select the step, then click **Data** or the linked path under the field you want to fill.
2. Click a field in **Available data**, or drag it onto the destination. Choose how to use it. The reference follows the data on future runs.
3. Check the linked source and its preview. To change the path, edit the reference. For example, type `$sample_rate_check.h` and use the arrow keys and Enter to choose `$sample_rate_check.host`.

You do not need to run anything first. Before a test, the list comes from declared inputs and paths, built-in schemas and examples, and the fields your `transform` steps define. An example shows the expected shape, not data from your organization. A service can return different fields, so you can type a path that is not listed.

Labels such as **Declared** and **Example** tell these apart from test values. After a test, previews also show values from that test, marked **Live**, **Mocked** or **Test**. See [Test a draft with live reads](operations.md#test-a-draft-with-live-reads).

The editor flags mistakes it can prove, such as a reference to a later step or a misspelled field in a fixed transform. Use **Test** to check a path against representative data.

### Match the shape the next step expects

A reference copies the value as it is. Check whether the next field accepts one string, one object or a list.

Suppose a transform named `prepare` returns `email`, and **Search users and hosts** (`entity.search`, step ID `search`) takes `$prepare.email` as `q`. Its `entities` output is a list, and `entities.0.matched` is one identifier with a `type` and a `value`. **Resolve identifiers** (`entity.resolve`) takes a list of identifiers. Choose what goes into that list.

| You want | `identifiers` |
| --- | --- |
| The address itself | `[{"type": "email", "value": "$prepare.email"}]` |
| The identifier of the first search result | `["$search.entities.0.matched"]` |
| The identifier of every search result | `$matched.items`, from a `map` step |

When a value does not fit the field, the editor offers ways to adapt it, depending on the value and the step. Review the change before you apply it.

- **One item.** Use the first item or pick a position. The editor counts positions from 1, but a raw reference counts from 0. The order of results can change, and an empty list fails the step.
- **A list.** Use all values, filter the list, or wrap one value in a list. A `filter` or `map` step appears on the canvas as a step you can edit.
- **One action per item.** Use [`foreach`](#foreach). The editor offers it only where the step supports it. It runs up to 64 items, and reads inside the loop need mocks in draft tests.

For example, if you connect `$search.entities` directly to **Resolve identifiers**, choose **Extract the matched identifier from each entity**. Review the proposed steps and select **Apply mapping**. The editor adds a `map` step and a branch. **An empty list ends the workflow here**, including any steps after the lookup. You can edit the branch or undo the change.

The following example uses shorter step names. Inside the map, `$item.value` is the current search result. `$input.value` would refer to a workflow input named `value`.

```json
{
  "schema": 1,
  "inputs": {},
  "steps": [
    {"id": "prepare", "use": "transform", "with": {"email": "alice@corp.example"}},
    {"id": "search", "use": "lc", "action": "entity.search", "with": {"q": "$prepare.email"}},
    {"id": "matched", "use": "map", "items": "$search.entities",
     "with": {"type": "$item.value.matched.type", "value": "$item.value.matched.value"}},
    {"id": "found", "use": "branch", "when": {"expr": "size(steps.matched.items) > 0"},
     "then": "who", "else": "$end"},
    {"id": "who", "use": "lc", "action": "entity.resolve",
     "with": {"identifiers": "$matched.items"}}
  ]
}
```

A search matches by prefix, so results can belong to different principals. The workflow action returns one page of up to 10 results by default. Set `limit` to request up to 100. When there are more results, use `next_cursor` to request the next page. **Resolve identifiers** accepts 1 to 100 identifiers.

In the output of **Resolve identifiers**, `results[].input.value` repeats what you sent. It is not proof of identity. Check `matches`, `possible` and `ambiguous`, as described under [identifiers and confidence](../../cloud-security/entity-pivot.md#identifiers-and-confidence).

Other fields expect a single value. The `mailbox` field of `email.message.list` takes one address, so use `$prepare.email` directly.

## Transform output

In a `transform` step, **Arguments** is the definition of the output object (`with` in the source). **Add an output field** starts blank because it adds a new entry to that object. Edit existing entries in **Arguments**.

For example, the value `"Payroll"` always returns the same text. The value `"$input.application"` copies the application supplied for that run. If every field is fixed, the step always returns the same object. Other steps can still make decisions using run inputs or live data.

## Expressions

Compute a value with a single-key object `{"$expr": "..."}` anywhere in `with`. Expressions use [CEL](https://cel.dev/) over JSON values only:

```json
{"id": "note", "use": "transform", "with": {
  "title": {"$expr": "'Device ' + input.hostname"},
  "critical": {"$expr": "steps.lookup.info.plat == 'windows' && input.score > 80"},
  "total": {"$expr": "sum(input.sizes)"}
}}
```

| Variable | Contents |
| --- | --- |
| `input` | The run inputs |
| `steps` | Earlier step outputs by step ID, for example `steps.lookup.info.hostname` |
| `item` | `item.value` and `item.index` inside a collection step |

- The result must be a boolean, a string, a number or `null`. To build an object or list, use a `transform` with one expression per field.
- Available: CEL operators, `has()`, string functions such as `startsWith`, `contains` and `size`, and `sum(list)` for a list of up to 256 numbers.
- Not available: other macros (`map`, `filter`, `all`, `exists`), the clock, and any I/O.
- Each expression is at most 1,024 characters. Evaluation has a cost limit; an expression that exceeds it, has a type error or reads a missing field fails the step.
- `{"$expr": ...}` cannot be the whole `with` object, only a field value.

## Conditions

`when` (on any step) and `where` (on `map` and `filter`) take one of two forms:

```json
{"ref": "$input.register", "equals": true}
{"expr": "input.score >= 50 && has(steps.lookup.info)"}
```

- `ref` and `equals` compare a reference with a literal JSON value. `equals` is required, including when comparing with `null`.
- `expr` must evaluate to a boolean.
- On most steps, a false `when` skips the step (reason `condition_false`). On a `branch`, it selects `else`.

## Control steps

| `use` | Fields | Does |
| --- | --- | --- |
| `transform` | `with` | Builds an object from literals, references and expressions |
| `branch` | `when`, `then`, `else` | Continues at `then` or `else` (a later step ID or `$end`). Output `{"matched": true\|false}`. |
| `jump` | `target` | Continues at a later step ID or `$end`. Use it to stop one path from falling through into another. |
| `map` | `items`, `with`, optional `where` | Builds `with` for each matching element of up to 256. Output `items`, `count`. |
| `filter` | `items`, `where` | Keeps matching elements of up to 256, unchanged. Output `items`, `count`. |
| `parallel` | `branches`, optional `join` | Runs 2 to 8 independent `transform`, `http.get`, `sensor.get` or read-only `connector` steps and joins their outputs by branch ID. Branches cannot read each other or have conditions. See [parallel](#parallel). |
| `table` | `action`, `with` | Stores, reads, claims, counts or removes a key that later runs can see. See [Tables](#tables). |
| `signal` | `timeout_seconds` | Waits for an API caller to send an object. See [signal](#signal). |
| `foreach` | `items`, `do` | Runs one action per element of up to 64, in order. Output `items` (one output per element) and `count`. |
| [`for_each_org`](multi-org.md#run-in-several-organizations) | `targets`, `workflow`, `sha256`, `max_organizations`, `with` | After approval, runs a controller reusable once per selected organization using its listed API-key Secret, and returns a summary. |
| `subflow` | `workflow`, `sha256`, `with` | Runs another workflow pinned by digest, then continues. |
| `wait` | `timeout_seconds` | Resumes after 1 to 86,400 seconds |
| `approval` | `timeout_seconds`, optional `with`, `required_approvals` and `prompt` | Waits for approval or denial, until the timeout. See [Approvals](operations.md#approvals). |
| `ai.ask` | `timeout_seconds`, `with` | Asks one of your AI agents a question and waits for an answer in a declared shape. See [AI answers](requests.md#ai-answers). |

Routing destinations must be later steps, so a workflow cannot loop. Steps not on the route taken show as `skipped` with reason `not_selected`.

`table`, `signal`, `parallel` `join` and `required_approvals` are available only where the [catalog capabilities](index.md#capabilities) list them. So are a step's `prompt` (`requests`), `ai.ask` (`ai_answers`), a signal's `private_action` (`private_actions`), shared tables (`records`) and a root `launch` list (`contextual_launch`).

### approval quorum

```json
{"id": "review", "use": "approval", "timeout_seconds": 3600, "required_approvals": 2}
```

`required_approvals` is 1 to 5 and defaults to 1. For an ordinary approval with a quorum of one, an authorized API key can approve. A step with a prompt requires a signed-in user, and so does the approval before a [protected action](actions.md#actions-that-need-approval). The first approval after an AI answer or timeout also requires a signed-in user. If the step requires two or more approvals, each must come from a different user and API keys cannot approve. At any quorum, one authorized denial ends the run. See [Approvals](operations.md#approvals).

### signal

A `signal` step pauses the run until an authenticated caller [sends it an object](operations.md#send-a-signal). That object is the step's output:

```json
{
  "schema": 1,
  "inputs": {"ticket": "string"},
  "steps": [
    {"id": "callback", "use": "signal", "timeout_seconds": 3600},
    {"id": "result", "use": "transform",
     "with": {"ticket": "$input.ticket", "verdict": "$callback.verdict"}}
  ]
}
```

- `timeout_seconds` is 1 to 86,400. With no signal in time, the run is `expired`.
- The step takes no `with` or `on_error`, and cannot be a `parallel` branch or a `foreach` child.
- The object is not checked against a schema. A later reference to a field it lacks fails that step.
- A signal never satisfies an `approval` step.
- In a simulation, supply the object as the step's mock: `{"callback": {"verdict": "benign"}}`.
- To ask a person for the answer, add a [`prompt`](requests.md#questions-to-people) with typed `fields`. To have a runner inside your network answer it, add a [`private_action`](requests.md#private-actions).

### Tables

A `table` step keeps small records between runs, for example to skip an alert you already handled or to count events. Records belong to one organization, one workflow name and one table name. Other workflows cannot read them, and a subflow's steps use the child workflow's records.

| `action` | `with` fields | Output |
| --- | --- | --- |
| `get` | `table`, `key` | `{"found": false}`, or `{"found": true, "value": {...}}` |
| `put` | `table`, `key`, `value`, `ttl_seconds` | `{"stored": true}` |
| `delete` | `table`, `key` | `{"deleted": true}`, or `false` when there was no record |
| `claim` | `table`, `key`, `ttl_seconds` | `{"claimed": true}` for the first claim, `false` while the key exists |
| `increment` | `table`, `key`, `ttl_seconds` | `{"count": n}` |

This source drops repeats of an alert for a day, then counts the alerts of each sensor:

```json
{
  "schema": 1,
  "inputs": {"sid": "string", "alert_id": "string"},
  "steps": [
    {"id": "seen", "use": "table", "action": "claim",
     "with": {"table": "alerts", "key": "$input.alert_id", "ttl_seconds": 86400}},
    {"id": "new", "use": "branch", "when": {"ref": "$seen.claimed", "equals": true},
     "then": "count", "else": "$end"},
    {"id": "count", "use": "table", "action": "increment",
     "with": {"table": "alerts_by_sensor", "key": "$input.sid", "ttl_seconds": 3600}},
    {"id": "result", "use": "transform", "with": {"alerts_in_window": "$count.count"}}
  ]
}
```

- `table` is a literal slug. `key` is a string or a reference to a string, 1 to 512 bytes.
- `ttl_seconds` is a literal from 1 to 2,592,000 (30 days) and is required for `put`, `increment` and `claim`. There are no permanent records.
- `value` (`put` only) is an object of up to 64 KiB. Its fields can be references or expressions.
- `increment` counts in a fixed window: the first increment sets the expiry, and later ones do not extend it.
- Each operation is atomic with the step's result, so concurrent runs cannot claim the same key twice or lose a count.
- Use `increment` only on keys that hold a counter. On another record, such as a claim, the step fails.
- Records survive edits and deletion of the workflow until they expire. A new workflow with the same name can read them.
- A table step takes no `on_error` and cannot be a `parallel` branch or a `foreach` child. It needs no policy entry beyond approval of the source.
- A simulation never reads or writes a table. Supply each step's output as its mock, for example `{"seen": {"claimed": true}, "count": {"count": 1}}`.
- To share typed records between workflows and people, name a [shared table](data.md#shared-tables) as `"table": "shared.<name>"`. Shared tables take only `get`, `put` and `delete`, and need a grant in the policy.

### parallel

By default (`"join": "all"`), one failed branch fails the step. With `"join": "settled"`, the step completes and each branch reports its own result: `{"ok": true, "value": {...}}` or `{"ok": false, "reason": "action_failed"}`.

```json
{
  "schema": 1,
  "inputs": {"sid": "string", "login": "string"},
  "steps": [
    {"id": "fetch", "use": "parallel", "join": "settled", "branches": [
      {"id": "device", "use": "sensor.get", "with": {"sid": "$input.sid"}},
      {"id": "user", "use": "connector", "action": "okta.get_user", "connection": "okta",
       "with": {"user": "$input.login"}}
    ]},
    {"id": "summary", "use": "transform", "when": {"ref": "$fetch.user.ok", "equals": true},
     "with": {"status": "$fetch.user.value.status"}}
  ]
}
```

- Check `ok` before reading `value`. A reference to the `value` of a failed branch fails the step.
- `settled` does not hide refused access. A `401`, `403` or revoked policy grant still ends the run `blocked`.
- To simulate a failed branch, mock it with `{"$error": "action_failed"}` under `fetch.user`.

### foreach

```json
{"id": "notify", "use": "foreach", "items": "$input.users",
 "do": {"id": "msg", "use": "connector", "action": "slack.send_message", "connection": "team",
        "with": {"channel": "C0123456789", "text": {"$expr": "'Check account ' + item.value"}}}}
```

- `do` is one unconditional `transform`, `sensor.get`, `http.*`, `extension`, `lc` or `connector` step without `on_error`.
- Elements run one at a time. Each completed element is recorded before the next starts, so a lost answer never restarts the list. An ambiguous write ends the run as `unknown` instead.
- More than 64 elements fails the step without truncating. An empty list completes with `count` 0.

### subflow

```json
{"id": "enrich", "use": "subflow", "workflow": "user-lookup",
 "sha256": "<digest of the child's approved source>", "with": {"user": "$input.user"}}
```

- The child is another workflow in the same organization. Its policy must set `allow_subflow: true` and approve exactly the pinned `sha256`. A different approved digest refuses the step.
- `with` must match the child's declared inputs.
- The child's steps run with the child's own policy: its identity, hosts, connections and extension allowlist. The parent's policy does not extend to the child.
- The step's output is the output of the last step the child ran.
- A child cannot contain a `subflow` step. The child runs inside the parent's run and is cancelled with it.

## Error routes

An action step can name `on_error`: a later step ID or `$end`. The run continues there when the action fails definitively:

```json
{"id": "user", "use": "connector", "action": "okta.get_user", "connection": "okta",
 "with": {"user": "$input.login"}, "on_error": "not_found"},
{"id": "found", "use": "transform", "with": {"status": "$user.status"}},
{"id": "done", "use": "jump", "target": "$end"},
{"id": "not_found", "use": "transform", "with": {"status": "unknown user"}}
```

- It applies to requests the service refused (such as `400`, `404` or `422`) and to transient failures that ran out of retries.
- It never applies when access was denied (`401`, `403`, or a revoked policy grant: the run is `blocked`) or when a write's outcome is unknown (the run ends `unknown`).
- It is not allowed on `transform`, `branch`, `jump`, `map`, `filter`, `approval`, `wait`, `signal`, `table`, `sensor.isolate`, `sensor.verify`, `subflow` or a `foreach` child. The error-route step has no output; reading the failed step's output from it fails.

## Action timeouts

An action step may set `timeout_seconds` from 1 to 25 (the default is 25). It does not apply to control steps, `foreach`, `subflow` or `parallel` branches. On `wait`, `signal` and `approval`, `timeout_seconds` is the wait time instead.
