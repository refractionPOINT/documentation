# Session Ended Event

When an AI session started by your organization ends, LimaCharlie writes one `ai_session_ended` event into your organization's event stream. You can forward it with an [Output](../5-integrations/outputs/index.md) to your SIEM, a bucket or a webhook. You can also match it in a [D&R rule](../3-detection-response/index.md).

There is nothing to enable. The event is on by default for every organization. See [Where the event appears](#where-the-event-appears) to turn it off.

## When it is emitted

The event is sent once for every org session, whatever the reason it ended. The `end_reason` field says which reason it was. See the [End Reasons](user-sessions.md#end-reasons) table for the values.

"Org session" means a session started by a D&R rule, the API, the CLI or another LimaCharlie feature. Chats that people start in the web console are personal to the user and do not produce this event.

The event is delivered at least once. In rare cases you can receive it twice for the same session. Use `session_id` to de-duplicate. Delivery does not slow down the end of the session. If a delivery fails, LimaCharlie retries for about a day, so an event can arrive some time after the session ended.

The event contains a summary and the final message. It does not contain the conversation, secrets or environment values. To read the conversation, use `history_api_path`, or [download the full transcript](session-history.md#download-the-full-transcript).

## Where the event appears

The first time one of your sessions ends, LimaCharlie creates a webhook adapter named `ai-sessions` in your organization. It is a record in the `cloud_sensor` Hive, with its own installation key and the `lc:system` tag. You do not configure it and you do not send anything to it. Events from it appear as a sensor with the hostname `ai-sessions`, so you can find them in the Timeline and in search, match them in D&R rules with `event: ai_session_ended`, and forward them with an Output on the `event` stream.

To stop the event, disable the `ai-sessions` record in the `cloud_sensor` Hive. LimaCharlie leaves a disabled record alone. If you delete the record instead, it is created again the next time a session ends.

## Fields

Every field is always present. A value that is not known is `null`.

| Field | Description |
|-------|-------------|
| `event_type` | Always `ai_session_ended`. |
| `session_id` | The session ID. Use it as the de-duplication key. |
| `agent_name` | Name of the `ai_agent` record the session ran, for sessions started by a D&R rule in definition mode (`definition: hive://ai_agent/<name>`). `null` otherwise, including D&R rules in inline mode and sessions started through the API or CLI, which send the agent's definition rather than its name. |
| `session_type` | The kind of session. |
| `trigger` | What started the session. See below. |
| `started_by` | The user email or the API key name that started the session. |
| `created_at` | When the session was created (RFC 3339). |
| `started_at` | When the session started running (RFC 3339). |
| `ended_at` | When the session ended (RFC 3339). |
| `status` | The final status. |
| `end_reason` | Why the session ended. See [End Reasons](user-sessions.md#end-reasons). |
| `end_error` | A short error message when the session ended abnormally. |
| `limit_reached` | The configured limit that stopped the session: `max_turns` or `max_budget_usd`. `null` when no limit stopped it. See [Sessions stopped by a limit](#sessions-stopped-by-a-limit). |
| `model` | The model that ran the session, as reported by the AI provider, for example `claude-sonnet-5-5`. It is the model ID, even when the agent asked for an alias such as `sonnet` or `opus`. When the provider did not report one, it is the model the session requested, and `null` when none was set. See [Model and effort](#model-and-effort). |
| `requested_model` | The model as configured on the agent or session, exactly as written, for example `sonnet`. `null` when none was set and the provider's default model ran. |
| `effort` | The [reasoning effort](providers.md#reasoning-effort) level sent to the model, whether you chose it or the model's default applied: `low`, `medium`, `high`, `xhigh` or `max`. `null` when no level was sent, because the model takes none or it is not known. |
| `provider` | The AI provider used. |
| `input_tokens` | Input tokens not served from the prompt cache. See [Token counts](#token-counts). |
| `cache_read_input_tokens` | Input tokens read from the provider's prompt cache. `0` when the provider reports none. |
| `cache_creation_input_tokens` | Input tokens written to the provider's prompt cache. `0` when the provider reports none. |
| `cache_creation_5m_input_tokens` | The part of `cache_creation_input_tokens` written to the 5-minute cache. `null` when the split is not known. See [Cache writes by cache lifetime](#cache-writes-by-cache-lifetime). |
| `cache_creation_1h_input_tokens` | The part of `cache_creation_input_tokens` written to the 1-hour cache. `null` when the split is not known. |
| `output_tokens` | Output tokens used. |
| `cost_usd` | Cost of the session in USD. |
| `message_count` | Number of messages in the conversation. |
| `final_message` | The last text answer from the assistant, cut to 32 KiB. |
| `final_message_truncated` | `true` when `final_message` was cut. |
| `history_truncated` | `true` when older messages are not in the history endpoint's response. Use the [full download](session-history.md#download-the-full-transcript) to get everything. |
| `history_api_path` | Path to read the session history: `/v1/org/sessions/<session_id>/history`. |

`trigger` is an object:

| Field | Description |
|-------|-------------|
| `kind` | `dr_rule` for a D&R rule, `cli` for the LimaCharlie CLI or Python SDK, and `api` for any other API call. Sessions started by another LimaCharlie feature carry that feature's name. |
| `rule_name` | The D&R rule that started the session, when `kind` is `dr_rule`. |
| `detect_id` | The detection ID, when the caller recorded one. It is `null` for sessions started by a D&R rule today. |

## Token counts

The three input fields do not overlap. The total input of the session is `input_tokens` + `cache_read_input_tokens` + `cache_creation_input_tokens`. This holds for every provider. `cost_usd` already prices each kind at its own rate: cache reads cost much less than plain input, and cache writes cost more.

Which providers report cache tokens:

| Provider | `cache_read_input_tokens` | `cache_creation_input_tokens` |
|----------|---------------------------|-------------------------------|
| Anthropic, including through AWS Bedrock and Google Vertex AI | Yes | Yes |
| OpenAI | Yes | Only for models that bill cache writes, otherwise `0` |
| Google Gemini | Yes | Always `0` |
| OpenRouter | When the model behind it reports them | When the model behind it reports them, otherwise `0` |

### Cache writes by cache lifetime

Anthropic keeps a prompt cache entry for 5 minutes by default, or for 1 hour when the session asks for it, for example with `ENABLE_PROMPT_CACHING_1H: "1"` in the `ai_agent` record's `environment`. A 1-hour write costs more than a 5-minute one: 2 times the input price instead of 1.25 times. `cache_creation_5m_input_tokens` and `cache_creation_1h_input_tokens` say how many of the session's cache writes went to each, and they always add up to `cache_creation_input_tokens`. `cost_usd` already prices each at its own rate.

Both are `null` when the split is not known: for providers other than Anthropic, and for sessions that ended before LimaCharlie recorded it. Anthropic models through AWS Bedrock and Google Vertex AI report the split.

With `ENABLE_PROMPT_CACHING_1H: "1"`, every cache write of the session goes to the 1-hour cache, subagents included.

## Model and effort

Three fields say what ran the session:

- `requested_model` is what the agent or session asked for. It can be an alias, such as `sonnet` or `opus`. It is `null` when none was set.
- `model` is the model that answered, taken from the AI provider's responses. Use it to compare agents or to find which sessions ran on a given model. For example, an agent with `requested_model` set to `opus` shows `model` as `claude-opus-5-6`, because `opus` is an alias for Claude Opus 5.6. On AWS Bedrock, [`opus` can run another model](alternative-providers.md#default-opus-model-on-bedrock).
- `effort` is the reasoning effort the session sent. When the agent sets no level on a Claude model in the defaults table, it is that model's default, for example `medium` on Claude Sonnet 5.5, so a session that never set `effort` still reports one. It is `null` for a model that takes no effort setting, such as Claude Haiku 4.5, for a Claude model ID the runner does not recognize, and for OpenAI, Azure OpenAI, Gemini and OpenRouter sessions that set no level.

`model` used to hold the requested value. A D&R rule or query that matches `model` against an alias such as `sonnet` stops matching once it holds the resolved ID, so match `requested_model` for that instead.

The defaults for each Claude model are in [Reasoning effort](providers.md#default-effort-when-you-set-none). Use `effort` with `cost_usd` to see which agents run at a level that costs more than they need.

## Sessions stopped by a limit

A session that reaches its `max_turns` or `max_budget_usd` limit is stopped. Its `end_reason` stays what it is for any other end of that session: `completed` for Claude sessions, `failed` for sessions on other providers. `limit_reached` names the limit that stopped it, so you can tell a capped session from one that finished its work. It is `null` for every session no limit stopped.

## Sample

```json
{
  "event_type": "ai_session_ended",
  "session_id": "3f6c2a1e-0000-0000-0000-000000000000",
  "agent_name": "detection-investigator",
  "session_type": "api",
  "trigger": {
    "kind": "dr_rule",
    "rule_name": "encoded-powershell-command",
    "detect_id": null
  },
  "started_by": "triage-bot-key",
  "created_at": "2026-12-01T10:30:00Z",
  "started_at": "2026-12-01T10:30:05Z",
  "ended_at": "2026-12-01T10:41:52Z",
  "status": "ended",
  "end_reason": "completed",
  "end_error": null,
  "limit_reached": null,
  "model": "claude-sonnet-5-5",
  "requested_model": "sonnet",
  "effort": "medium",
  "provider": "anthropic",
  "input_tokens": 18420,
  "cache_read_input_tokens": 152300,
  "cache_creation_input_tokens": 13480,
  "cache_creation_5m_input_tokens": 0,
  "cache_creation_1h_input_tokens": 13480,
  "output_tokens": 9120,
  "cost_usd": 0.29,
  "message_count": 57,
  "final_message": "The encoded command downloads and runs a second stage from ...",
  "final_message_truncated": false,
  "history_truncated": false,
  "history_api_path": "/v1/org/sessions/3f6c2a1e-0000-0000-0000-000000000000/history"
}
```

## Forward it with an Output

Create an Output on the `event` stream and keep only this event type. This example sends every `ai_session_ended` event to a webhook:

```yaml
name: ai-session-ended-to-webhook
module: webhook_bulk
type: event
event_white_list: |
  ai_session_ended
dest_host: https://hooks.example.com/ai-sessions
```

`webhook_bulk` sends events in batches, as newline-separated JSON. Use any other Output that supports the `event` stream the same way, for example S3, GCS or BigQuery, to keep a long-term record of your sessions. Webhook, SMTP, Slack, Microsoft Teams, Telegram, Tines and Torq do not support it. See [Outputs](../5-integrations/outputs/index.md).

## Match it in a D&R rule

This rule raises a detection when a session ended with an error:

```yaml
detect:
  event: ai_session_ended
  op: exists
  path: event/end_error
  truthy: true

respond:
  - action: report
    name: ai-session-failed
    metadata:
      session_id: "{{ .detect.event.session_id }}"
      end_error: "{{ .detect.event.end_error }}"
```

This rule raises a detection when a limit stopped a session before it finished its work:

```yaml
detect:
  event: ai_session_ended
  op: exists
  path: event/limit_reached
  truthy: true

respond:
  - action: report
    name: ai-session-capped
    metadata:
      session_id: "{{ .detect.event.session_id }}"
      limit_reached: "{{ .detect.event.limit_reached }}"
```

This rule flags sessions that cost more than 5 USD:

```yaml
detect:
  event: ai_session_ended
  op: is greater than
  path: event/cost_usd
  value: 5

respond:
  - action: report
    name: ai-session-expensive
```

## Typical uses

- Keep a record of every AI investigation for audit, beyond the 90 days of [retention](session-history.md#retention).
- Send the `final_message` of each session to a chat channel or a ticket.
- Alert on sessions that fail or time out. Match `end_reason` values such as `failed`, `max_duration_exceeded` or `startup_timeout`.
- Alert on sessions that cost more than you expect, with `cost_usd`.
- Find agents whose `max_turns` or `max_budget_usd` is too low, with `limit_reached`.
- Check that an agent set up for the 1-hour prompt cache writes to it, with `cache_creation_1h_input_tokens`.
- Track cost per agent or per rule across your organization.
- Check which model and effort level each agent really ran with, with `model` and `effort`.
