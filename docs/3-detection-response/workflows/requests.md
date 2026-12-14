---
description: Ask people questions inside a Workflows run, send notifications, get structured answers from your AI agents, and read from services inside your own network with private actions.
---

# People, AI and private actions

!!! warning "Experimental"
    Workflows is available to selected organizations during the experimental rollout. See [Workflows](index.md).

A run can pause for an answer from three kinds of party: a person, one of your AI agents, or a runner you host inside your own network. In each case the run waits in the `waiting` or `approval` state without holding a worker, and resumes only when the answer arrives through an authenticated LimaCharlie call.

| Party | Step | Answers through | Can approve? |
| --- | --- | --- | --- |
| Person | `approval` or `signal` with a [`prompt`](#questions-to-people) | The console or the API, with LimaCharlie permissions | Yes, on an `approval` step with `workflow.approve` |
| AI agent | [`ai.ask`](#ai-answers) | A one-time token given only to that agent's session | Never |
| Runner in your network | `signal` with a [`private_action`](#private-actions) | The runner's own API key | Never |

Each feature is optional and appears only where the [catalog capabilities](index.md#capabilities) list `requests`, `ai_answers` or `private_actions`.

## Questions to people

Add a `prompt` to an `approval` or `signal` step to tell people what you need and who should answer:

```json
{"id": "confirm", "use": "signal", "timeout_seconds": 3600,
 "prompt": {
   "question": "Is this host a lab machine?",
   "fields": {"lab": "boolean", "owner": "string"},
   "assignees": ["user:<user id>"],
   "channel": "secops",
   "remind_seconds": 1800,
   "escalate_seconds": 2700,
   "escalate_channel": "secops-leads"
 }}
```

| Field | Rules |
| --- | --- |
| `question` | Required. A literal string of 1 to 512 bytes. References are not resolved. |
| `fields` | `signal` steps only. Up to 16 answer fields, each a slug mapped to `string`, `boolean` or `number`. |
| `assignees` | 1 to 16 `user:<user id>` entries. API keys cannot be assignees. |
| `channel` | A Feedback channel that gets a [notification](#notifications) when the request opens |
| `remind_seconds` | Sends a reminder to `channel` this many seconds after the request opens |
| `escalate_seconds`, `escalate_channel` | Sends an escalation to `escalate_channel` this many seconds after the request opens |

In the beta console, select the request step in the graph and choose assignees by email when you can list the organization's users. You can also enter a user ID with the `user:` prefix. The workflow stores each person's ID.

Only signed-in users can answer a prompt, even if you omit `assignees`. If you list assignees, only those users can answer. A reminder requires a channel. An escalation requires its own channel and must come after any reminder. Both times are measured from the start of the wait and must fall before the step timeout.

While the step waits, `GET /runs/{run_id}` returns the request.

```json
{"state": "waiting", "step": "confirm", "signal_id": "<id>",
 "prompt": {"question": "Is this host a lab machine?",
            "fields": {"lab": "boolean", "owner": "string"},
            "assignees": ["user:<user id>"], "deadline": "2026-01-15T18:00:00Z"}}
```

- On an `approval` step, people decide as with any [approval](operations.md#approvals). The question is shown next to the decision.
- On a `signal` step with `fields`, the console shows a form with those fields and sends the answer as the signal's `data`. Through the API, [send a signal](operations.md#send-a-signal) whose `data` holds the declared fields.
- Only a signed-in user can answer a prompt, even when it has no assignees. If it lists assignees, the user must be one of them.
- A prompt never replaces permissions. Deciding an approval still needs `workflow.approve` and `workflow.run.get`, and answering a signal still needs `workflow.run.get` and `workflow.exec`. Naming an assignee grants nothing.
- The question is part of the source. Do not put secrets or personal data in it.

### Notifications

When a step names a `channel`, or a [monitor](governance.md#monitors) fires, the workflow sends a notification through the Feedback extension's `send_notification` action. A notification holds a fixed text for its kind, the workflow name and, for a run, the step and a link to the run in the console. It holds no inputs, outputs, question text or answer buttons.

| Kind | Sent when |
| --- | --- |
| `question`, `approval` | A request opens on a `signal` or `approval` step |
| `reminder`, `escalation` | `remind_seconds` or `escalate_seconds` passes with no answer |
| `failure`, `silence`, `slow`, `volume` | A [monitor](governance.md#monitors) condition is met |

- Notifications work on Slack, Telegram, Microsoft Teams and email channels. Web channels are refused.
- Nobody can answer or approve from chat. The link opens the run in the console, where the person signs in and answers with their own permissions.
- The policy's `extensions` must list `ext-feedback/send_notification`, and the policy `identity` key needs `ext.request`. See [Feedback](../../5-integrations/extensions/limacharlie/feedback.md) to set up channels.
- A notification is sent once and is not retried. A run that waits on a request is always listed in the console, notification or not.

## AI answers

!!! warning "Check the session runner first"
    The agent needs `limacharlie workflow answer` in its **session environment**, available from CLI 5.19.0. Older runner images cannot submit an answer even when the catalog lists `ai_answers`. Upgrading your own workstation does not upgrade the session. Confirm runner support before depending on this step and provide a timeout path.

An `ai.ask` step asks one of your AI agents a question about the run's data and waits for an answer in a shape you declare. The answer becomes the step's output, so later steps can branch on it.

```json
{"id": "triage", "use": "ai.ask", "timeout_seconds": 900,
 "with": {
   "agent": "triage-bot",
   "task": "Classify this detection. Use only the data provided.",
   "data": {"detection": "$fetch.detection"},
   "answer": {
     "verdict": {"type": "string", "enum": ["benign", "suspicious", "malicious"]},
     "confidence": {"type": "number", "min": 0, "max": 1},
     "reason": {"type": "string", "max": 2000}
   },
   "max_budget_usd": 2,
   "max_turns": 30
 }}
```

| Field | Rules |
| --- | --- |
| `agent` | Required. A literal name of an [`ai_agent` record](../../9-ai-sessions/dr-sessions.md#definition-mode) listed in the policy's `ai_agents` |
| `task` | Required. Literal instructions, up to 16 KiB |
| `data` | The evidence the agent gets. Fields can be references. Up to 128 KiB as JSON. |
| `answer` | Required. 1 to 16 fields. Types: `string` (optional `enum`, `max` up to 8,192), `number` (optional `min`, `max`), `integer` and `boolean` |
| `max_budget_usd` | Required. A literal above 0, at most the policy's `ai_max_budget_usd` |
| `max_turns` | Optional literal |
| `timeout_seconds` | Required. 60 to 86,400. It also limits how long the session can run. |

The step's output is one of:

```json
{"status": "answered", "answer": {"verdict": "benign", "confidence": 0.9, "reason": "..."}, "session_id": "<id>"}
{"status": "timeout", "session_id": "<id>"}
```

Branch on `status` before reading `answer`. A reference to `answer` after a timeout fails the run.

### How the answer is trusted

- The agent's model, provider credentials, tools and budget come from its `ai_agent` record and [session profile](../../9-ai-sessions/dr-sessions.md#session-profiles). The step can only lower limits, never raise them.
- The data block is passed as untrusted evidence, apart from the instructions. Treat any AI answer as evidence too, never as authority.
- The service gives the session a one-time token. The answer is accepted only with that token, only for this run and step, and only before the deadline. Every field must be present with its declared type, and no other field is allowed. A malformed answer is refused and the step keeps waiting.
- The agent record's API key needs `workflow.run.get` to send the answer. Workflows gives the session no other permission. An agent that answered a run cannot decide an approval in that run.
- **A write after an `ai.ask` step needs a person.** Every path to a write must pass through an `approval` step after the AI step, including the timeout path. Only a signed-in user with the approval permissions can authorize the write. The run blocks if it reaches a write first.

### Policy

```json
{"ai_agents": ["triage-bot"], "ai_max_budget_usd": 5, "ai_max_steps": 2}
```

- `ai_agents` lists 1 to 16 agents the source may name. A start is refused when the source names another agent.
- `ai_max_budget_usd` is the ceiling for one run, above 0 and at most 100. The sum of the requested step budgets must fit within it.
- `ai_max_steps` is the most `ai.ask` steps one run may make, 1 to 16.
- Set all three fields or none.
- Sessions are billed as other [AI Sessions](../../9-ai-sessions/cost-tracking.md). When usage is available for all sessions in the run, `GET /runs/{run_id}` shows `usage` with `cost_usd`, `input_tokens` and `output_tokens`.

In a simulation, mock the step with its output, for example `{"triage": {"status": "answered", "answer": {"verdict": "benign", "confidence": 0.9, "reason": "lab host"}}}` or `{"triage": {"status": "timeout"}}`. Nothing is sent to the agent.

## Private actions

A private action lets a run read from a service inside your network, such as an asset inventory, without LimaCharlie ever connecting into that network. You run a small runner on a host you control. It polls LimaCharlie for runs that wait on a private action it knows, makes one fixed, read-only HTTPS request to your service and sends back only the fields you chose.

```mermaid
sequenceDiagram
    participant R as Runner (your network)
    participant W as Workflows API
    participant S as Your service
    R->>W: POST /runs/search (waiting runs)
    W-->>R: Run waiting on private action "cmdb-asset"
    R->>W: GET /runs/{run_id}
    R->>S: Fixed HTTPS GET (configured locally)
    S-->>R: Response
    R->>W: POST /runs/{run_id}/signal (mapped fields only)
```

### In the source and policy

A private action is a `signal` step with a `private_action` name and the runner's API key as `responder`:

```json
{"id": "asset", "use": "signal", "timeout_seconds": 300,
 "private_action": "cmdb-asset", "responder": "apikey:<runner key ID>"}
```

```json
{"private_actions": ["cmdb-asset"]}
```

- `private_action` is a slug, and the policy's `private_actions` must list it (1 to 16 names).
- `responder` is `apikey:` followed by the runner key's stable ID. Only that key can signal the step. Any other caller is refused, even with `workflow.exec`.
- While the step waits, `GET /runs/{run_id}` shows `private_action` next to `signal_id`.
- A private action is only a read. It cannot decide an approval, and the runner never writes to your service.
- The source and the cloud never supply an address, host, path, header or method. Everything the runner connects to is set in its local configuration.

### Run the runner

Install the LimaCharlie CLI, version 5.19.0 or later, on a host that can reach your service.

1. Create an API key with exactly `workflow.run.get` and `workflow.exec`. The runner refuses to start with any other permission, another organization's key or a user's credential. Its key ID is the `responder` in the source.
2. Store the key and your service's credential in files only the runner's user can read.
3. Write the configuration. It holds no secrets:

    ```json
    {"version": 1, "oid": "<oid>", "api_key_file": "/etc/lc-private/api_key",
     "poll_seconds": 30,
     "actions": [{"workflow": "enrich-asset", "sha256": "<approved digest>",
       "step": "asset", "action": "cmdb-asset",
       "endpoint": {"address": "10.20.30.40", "port": 443,
         "server_name": "cmdb.example.internal", "ca_file": "/etc/lc-private/cmdb-ca.pem",
         "path": "/api/v2/summary", "credential_file": "/etc/lc-private/cmdb-token",
         "credential_header": "Authorization", "credential_prefix": "Bearer "},
       "fields": {"owner": "data.owner", "open_tickets": "data.tickets.0.count"}}]}
    ```

4. Save the configuration as `/etc/lc-private/runner.json`. Run `limacharlie workflow private check --config /etc/lc-private/runner.json` to read the configuration and certificates locally. This check does not contact the service.
5. After the check passes, use `limacharlie workflow private run --config /etc/lc-private/runner.json` to poll. Add `--once` if a scheduler starts each poll.

The runner acts on a run only when its workflow, approved digest, step and private action all match one configured action. It then:

- connects to `address`, which must be an IP address in a private range (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` or `fc00::/7`). Loopback, link-local, cloud metadata, multicast and IPv4-mapped addresses are refused. No DNS lookup is made and no proxy is used.
- verifies TLS 1.2 or later against `ca_file` alone and `server_name`, and refuses redirects.
- sends one `GET` to the configured `path` and signals back only the scalar values at the `fields` paths, with your field names.

Use a standard PEM CA bundle containing only `BEGIN CERTIFICATE` certificate blocks. The Python client limits JSON nesting to 64 levels across Workflows commands, including private service responses and webhook bodies.

Logs hold run IDs, names, codes and counts, never response bodies, signal data or credentials. When you approve a new digest, update `sha256` in the configuration.
