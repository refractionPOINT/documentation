# Feedback

The Feedback extension enables interactive feedback requests across external channels. It sends approval/denial prompts, acknowledgement requests, or free-form questions to Slack, Telegram, Microsoft Teams, email, or a built-in web UI. It collects responses and dispatches them to LimaCharlie subsystems (case notes via ext-cases, playbook triggers via ext-playbook, or AI agent sessions via the AI Sessions API).

Designed for AI-driven and human-initiated workflows where operator approval or input is required before taking an automated action. For example, a D&R rule or playbook can ask a human "Should we isolate host compromised-01?" and wait for a response before proceeding.

## Enabling the Extension

Navigate to the [Feedback extension page](https://app.limacharlie.io/add-ons/extension-detail/ext-feedback) in the marketplace. Select the organization you wish to enable it for, and select **Subscribe**.

On subscription, the extension automatically:

1. Creates a webhook adapter for the organization
2. Installs a D&R rule that routes feedback responses to the extension for processing

No additional configuration is required. You can immediately start configuring channels and sending feedback requests.

## Concepts

### Channels

A **channel** defines how feedback requests are delivered to respondents. Each channel has a name and a type. Channels are configured through the extension config (see [Channel Configuration](#channel-configuration)).

| Channel Type | Description | In-Chat Buttons | Requirements |
|-------------|-------------|:---------------:|--------------|
| `web` | Built-in web UI. Returns a shareable URL that displays the question with response buttons or text input. | N/A | None |
| `slack` | Sends an interactive Block Kit message to a Slack channel with action buttons. | Yes | A [Slack Tailored Output](../../outputs/destinations/slack.md) with `slack_api_token` and `slack_channel`. A `slack_signing_secret` is recommended for approvals, and required for requests with [`playbook_credentials`](#playbook-credentials). See [Slack Setup](#slack-setup). |
| `telegram` | Sends a message with inline keyboard buttons to a Telegram chat via Bot API. | Yes | A [Telegram Tailored Output](../../outputs/destinations/telegram.md) with `bot_token` and `chat_id`. See [Telegram Setup](#telegram-setup). |
| `ms_teams` | Sends an Adaptive Card to a Microsoft Teams channel via webhook. A button links to the web UI for response. | No (link to web UI) | A [Microsoft Teams Tailored Output](../../outputs/destinations/ms-teams.md) with `webhook_url`. See [Microsoft Teams Setup](#microsoft-teams-setup). |
| `email` | Sends an HTML email with the question and a link to the web approval page. | No (link to web UI) | An [SMTP Tailored Output](../../outputs/destinations/smtp.md) with `dest_host`, `dest_email` and `from_email`, plus SMTP credentials if your server needs them. See [Email Setup](#email-setup). |

### Feedback Types

Each feedback type has a dedicated action:

| Feedback Type | Action | UI | Response Values |
|--------------|--------|-----|-----------------|
| `simple_approval` | `request_simple_approval` | **Approve** and **Deny** buttons | `approved` or `denied` |
| `acknowledgement` | `request_acknowledgement` | **Acknowledge** button | `acknowledged` |
| `question` | `request_question` | Free-form text input | `answered` + free-form `text` |

### Feedback Destinations

When a respondent answers, the extension dispatches the response to the configured destination:

| Destination | Behavior |
|-------------|----------|
| `case` | Adds a note to the specified case via ext-cases. Requires a `case_id`. |
| `playbook` | Triggers the specified playbook via ext-playbook with the response data. Requires a `playbook_name`. To act on sensors or change anything in the organization, the playbook also needs [`playbook_credentials`](#playbook-credentials). |
| `ai_agent` | Starts an AI agent session with the response data appended to the agent's prompt. Requires an `ai_agent_name` referencing an `ai_agent` hive record. The session uses the LimaCharlie API key named in that record. |

### Response Content

Each feedback request can include optional JSON data per choice. When the respondent selects a choice, the corresponding content is included in the dispatched response. This allows automation to carry structured payloads through the human decision point.

- For `request_simple_approval`, use `approved_content` and `denied_content`.
- For `request_acknowledgement`, use `acknowledged_content`.
- For `request_question`, no content fields are available -- the respondent's free-form text IS the response.

### Playbook Credentials

A playbook gets an `sdk`, and so can isolate a host or tag a sensor, only when it is started with an API key. Name that key in the optional `playbook_credentials` parameter of the feedback request, as a reference to a [secret](../../../7-administration/config-hive/secrets.md):

```json
"playbook_credentials": "hive://secret/playbook-api-key"
```

When the respondent answers, or the timeout fires, the playbook runs with this key. Without the parameter, `sdk` is `None`, as in any playbook started without `credentials`.

To set it up:

1. Create an API key with only the permissions the playbook needs, for example `sensor.task` to isolate a host and `sensor.tag` to tag it.
2. Store it as a secret.
3. Name the secret in `playbook_credentials`. It works only when `feedback_destination` is `playbook`.

**Who can use a key.** The secret is resolved for whoever sends the feedback request. Without restrictions, anyone who can make extension requests can name any secret. Tag the secret with a [Resource ACL](../../../7-administration/access/resource-acls.md) to limit it: for anyone outside its scopes, the request is refused with `ACL_CONTENT_RESTRICTED`. A D&R rule that sends the request must then list the secret's scopes in its [`acl_scopes`](playbook.md#restricting-who-can-run-a-playbook).

**Who can answer.** The answer decides what the key is used for, so these requests are stricter than others:

- A Slack channel must have a [`slack_signing_secret`](#verifying-slack-clicks). Otherwise the request is refused.
- Only the message's buttons, the web form and the request's own timeout can answer. An event posted to the webhook adapter is refused, and the request stays open.
- The first answer is final. Anyone who answers later is told that the request was already answered.
- The web link has an extra random part. The request ID alone does not open the form.
- On `web`, `email` and `ms_teams` channels, anyone who has the link can answer, and `responder_verified` is `false`. Share the link only with people who may decide, or use Slack or Telegram.

The key is read when the request is sent. If you replace the secret while a request is open, the request still uses the old key.

### Response Data

The response is delivered to a playbook in its `data["data"]`, to an `ai_agent` session as a JSON block appended to the agent's prompt, and to a `case` as a note. These fields describe it:

| Field | Present | Meaning |
|-------|---------|---------|
| `request_id`, `question`, `channel`, `content` | Always | The request, and the content configured for the choice. |
| `choice` | Always | `approved`, `denied`, `acknowledged` or `answered`. |
| `text` | `request_question` | The free-form answer. |
| `responder` | Always | Slack username, Telegram username, `web-user`, or `timeout`. Display name only: users can rename themselves. |
| `responder_verified` | Always | `true` only when the identity was cryptographically verified: a Slack click whose signature matched the channel's `slack_signing_secret`, or a Telegram callback carrying the bot's secret token. `false` for Slack channels without a signing secret, for the web form (`web-user`), and for timeouts. It is set by the extension from what it checked, never read from the event, so an event posted to the webhook adapter cannot claim it. |
| `responder_id` | Slack, Telegram | Slack or Telegram user ID of who clicked. It is stable and cannot be renamed, so check approvals against it rather than `responder`. Only trustworthy when `responder_verified` is `true`. |
| `responder_team_id` | Slack | Slack team (workspace) ID the click came from. Only trustworthy when `responder_verified` is `true`. |
| `response_url` | Slack, playbook only | Slack `response_url` to update the original message (valid for 30 minutes). Not included in `ai_agent` prompts. |
| `slack_channel_id`, `slack_message_ts` | Slack | Channel and `ts` of the original message, to reply in its thread (`thread_ts`). |

Fields marked Slack or Telegram are absent for other channels. A `case` note carries the responder's identity on its responder line: for Slack and Telegram answers it includes the user ID (and, for Slack, the team ID) and is marked `[verified]` or `[unverified]`.

### Timeouts

All feedback actions accept an optional timeout. When `timeout_seconds` is set (minimum 60), the system automatically responds with a default choice if no human responds before the deadline. The timeout response flows through the same webhook/D&R/dispatch path as a normal response, with `responder` set to `"timeout"` and `responder_verified` set to `false`.

| Parameter | Applies To | Description |
|-----------|-----------|-------------|
| `timeout_seconds` | All actions | Number of seconds to wait before auto-responding (minimum 60, maximum 601200, which is 7 days less one hour) |
| `timeout_choice` | `request_simple_approval` | Which choice to auto-select: `approved` or `denied`. Required when `timeout_seconds` is set. |
| `timeout_content` | All actions | JSON data to include in the timeout response (overrides the per-choice content). Required for `request_question` when `timeout_seconds` is set. |

For `request_acknowledgement`, the timeout choice is always `acknowledged`. For `request_question`, the timeout choice is always `answered` and `timeout_content` provides the automatic answer.

When a timeout is configured, the channel message includes a note like "(Auto-denied in 5m if no response)" so the respondent knows the deadline.

## Channel Configuration

Channels are managed through the extension config, not via extension actions. You can configure channels through the LimaCharlie web UI (extension settings page), via the CLI, or through infrastructure-as-code with git-sync.

=== "CLI"
    ```bash
    # Add channels individually
    limacharlie feedback channel add --name ops --type web
    limacharlie feedback channel add --name slack-ops --type slack --output-name my-slack-output \
      --slack-signing-secret hive://secret/slack-signing-secret
    limacharlie feedback channel add --name tg-ops --type telegram --output-name my-telegram-output
    limacharlie feedback channel add --name teams-ops --type ms_teams --output-name my-teams-output
    limacharlie feedback channel add --name email-ops --type email --output-name my-smtp-output

    # List configured channels
    limacharlie feedback channel list

    # Remove a channel
    limacharlie feedback channel remove --name old-channel
    ```

=== "Hive (bulk)"
    ```bash
    echo '{"data":{"channels":[{"name":"ops","channel_type":"web"},{"name":"slack-ops","channel_type":"slack","output_name":"my-slack-output","slack_signing_secret":"hive://secret/slack-signing-secret"},{"name":"tg-ops","channel_type":"telegram","output_name":"my-telegram-output"},{"name":"teams-ops","channel_type":"ms_teams","output_name":"my-teams-output"},{"name":"email-ops","channel_type":"email","output_name":"my-smtp-output"}]},"usr_mtd":{"enabled":true}}' | \
      limacharlie hive set --hive-name extension_config --key ext-feedback
    ```

=== "Infrastructure as Code"
    Channels can be managed via [git-sync](git-sync.md) by including the extension config in your synced repository:
    ```yaml
    version: 3
    hives:
      extension_config:
        ext-feedback:
          data:
            channels:
              - name: ops
                channel_type: web
              - name: slack-ops
                channel_type: slack
                output_name: my-slack-output
                slack_signing_secret: hive://secret/slack-signing-secret
              - name: tg-ops
                channel_type: telegram
                output_name: my-telegram-output
              - name: teams-ops
                channel_type: ms_teams
                output_name: my-teams-output
              - name: email-ops
                channel_type: email
                output_name: my-smtp-output
          usr_mtd:
            enabled: true
    ```

For all channel types except `web`, the `output_name` field references a LimaCharlie [Tailored Output](../../outputs/index.md) that holds the credentials for the channel.

The credential fields of those outputs (`slack_api_token`, the email `password`, the Telegram `bot_token` and the Teams `webhook_url`) can be a `hive://secret/<name>` reference to a secret in the organization's `secret` hive instead of the literal value, the same way other LimaCharlie outputs accept secret references.

A Slack channel also accepts a `slack_signing_secret` field to verify button clicks. It is optional, but requests with [`playbook_credentials`](#playbook-credentials) need it. See [Verifying Slack clicks](#verifying-slack-clicks).

A Slack, email, Telegram or Teams channel can set `allow_workflow_text: true` to accept notifications whose text a workflow's author wrote (the `send_notification` kind `message`). It is off by default. Set it in the extension settings page (**Allow Workflow Text**), with `limacharlie feedback channel update --name <channel> --allow-workflow-text`, in the Hive record or through git-sync. See [Send your own text](../../../3-detection-response/workflows/requests.md#send-your-own-text).

## Sending Feedback Requests

### Simple Approval

The `request_simple_approval` action sends a question with Approve/Deny buttons.

=== "CLI"
    ```bash
    limacharlie feedback request-approval \
      --channel ops \
      --question "Should we isolate host compromised-01?" \
      --destination case --case-id 78 \
      --approved-content '{"action": "isolate", "sid": "sensor-abc"}' \
      --denied-content '{"action": "skip"}'
    ```

=== "CLI (with timeout)"
    ```bash
    # Auto-deny after 5 minutes if no human responds
    limacharlie feedback request-approval \
      --channel ops \
      --question "Should we isolate host compromised-01?" \
      --destination case --case-id 78 \
      --approved-content '{"action": "isolate", "sid": "sensor-abc"}' \
      --denied-content '{"action": "skip"}' \
      --timeout 300 --timeout-choice denied
    ```

=== "Extension Request (generic)"
    ```bash
    limacharlie extension request \
      --name ext-feedback \
      --action request_simple_approval \
      --data '{
        "channel": "ops",
        "question": "Should we isolate host compromised-01?",
        "feedback_destination": "case",
        "case_id": "78",
        "approved_content": {"action": "isolate", "sid": "sensor-abc"},
        "denied_content": {"action": "skip"}
      }'
    ```

The response includes:

```json
{
  "request_id": "a1b2c3d4-...",
  "url": "https://feedback-system.limacharlie.io/r/a1b2c3d4-..."
}
```

The `url` is the shareable link to the web UI where the respondent can answer. For Slack, Telegram, Microsoft Teams, and email channels, no URL is returned in the response -- the message is sent directly to the configured channel.

### Acknowledgement

The `request_acknowledgement` action sends a question with an Acknowledge button.

=== "CLI"
    ```bash
    limacharlie feedback request-ack \
      --channel ops \
      --question "Alert: Ransomware detected on file-server-02. Please acknowledge." \
      --destination case --case-id 92 \
      --acknowledged-content '{"status": "seen"}'
    ```

=== "CLI (with timeout)"
    ```bash
    # Auto-acknowledge after 10 minutes
    limacharlie feedback request-ack \
      --channel ops \
      --question "Alert: Ransomware detected on file-server-02. Please acknowledge." \
      --destination case --case-id 92 \
      --timeout 600
    ```

=== "Extension Request (generic)"
    ```bash
    limacharlie extension request \
      --name ext-feedback \
      --action request_acknowledgement \
      --data '{
        "channel": "ops",
        "question": "Alert: Ransomware detected on file-server-02. Please acknowledge.",
        "feedback_destination": "case",
        "case_id": "92",
        "acknowledged_content": {"status": "seen"}
      }'
    ```

### Question (Free-Form Text)

The `request_question` action sends a question with a text input field. The respondent types a free-form answer.

=== "CLI"
    ```bash
    limacharlie feedback request-question \
      --channel ops \
      --question "What is the root cause of alert X?" \
      --destination playbook --playbook handle-root-cause
    ```

=== "CLI (playbook with an API key)"
    ```bash
    # The playbook runs with the API key in the secret "playbook-api-key"
    limacharlie feedback request-question \
      --channel ops \
      --question "What is the root cause of alert X?" \
      --destination playbook --playbook handle-root-cause \
      --playbook-credentials hive://secret/playbook-api-key
    ```

=== "CLI (with timeout)"
    ```bash
    # Auto-answer after 5 minutes with a default response
    limacharlie feedback request-question \
      --channel ops \
      --question "What is the root cause of alert X?" \
      --destination playbook --playbook handle-root-cause \
      --timeout 300 --timeout-content '{"answer": "no response"}'
    ```

=== "Extension Request (generic)"
    ```bash
    limacharlie extension request \
      --name ext-feedback \
      --action request_question \
      --data '{
        "channel": "ops",
        "question": "What is the root cause of alert X?",
        "feedback_destination": "playbook",
        "playbook_name": "handle-root-cause"
      }'
    ```

The response event includes `choice: "answered"` and a `text` field with the respondent's answer.

### D&R Rule Example

A D&R rule can request human approval before taking automated action. The response is dispatched to a playbook that performs the action.

**Detection:**

```yaml
op: is
event: NEW_PROCESS
path: event/FILE_PATH
value: /usr/bin/suspicious-tool
```

**Response:**

```yaml
- action: extension request
  extension name: ext-feedback
  extension action: request_simple_approval
  extension request:
    channel: '{{ "slack-ops" }}'
    question: '{{ "Suspicious process detected on " }}{{ .routing.hostname }}{{ ". Isolate host?" }}'
    feedback_destination: '{{ "playbook" }}'
    playbook_name: '{{ "isolate-host" }}'
    playbook_credentials: '{{ "hive://secret/playbook-api-key" }}'
    approved_content:
      action: '{{ "isolate" }}'
      sid: routing.sid
    denied_content:
      action: '{{ "monitor" }}'
      sid: routing.sid
    timeout_seconds: 300
    timeout_choice: '{{ "denied" }}'
```

In an `extension request`, a plain string such as `routing.sid` is read as an event path, so fixed values need the `'{{ "value" }}'` form. See [extension request](../../../8-reference/response-actions.md#writing-the-request-values).

`playbook_credentials` names the API key that the playbook isolates the host with. Since `slack-ops` is a Slack channel, it needs a [`slack_signing_secret`](#verifying-slack-clicks). See [Playbook Credentials](#playbook-credentials).

The `timeout_seconds: 300` and `timeout_choice: "denied"` ensure the rule auto-denies if no one responds within 5 minutes, preventing the workflow from hanging indefinitely.

### Playbook Example

A playbook can request approval during execution. This example uses the [Python SDK v5](playbook.md#python-sdk-version):

```python
from limacharlie.sdk.extensions import Extensions

def playbook(sdk, data):
    if not sdk:
        return {"error": "LC API key required"}

    # The values passed by whoever started the playbook.
    context = data.get("data") or {}

    # Request human approval with a 5-minute timeout.
    # On SDK v5, sdk is a limacharlie.sdk.organization.Organization instance.
    response = Extensions(sdk).request(
        "ext-feedback",
        "request_simple_approval",
        {
            "channel": "ops",
            "question": f"Isolate host {context.get('hostname', 'unknown')}?",
            "feedback_destination": "playbook",
            "playbook_name": "handle-isolation-response",
            # The API key that handle-isolation-response runs with.
            "playbook_credentials": "hive://secret/playbook-api-key",
            "approved_content": {"action": "isolate", "sid": context.get("sid")},
            "denied_content": {"action": "skip"},
            "timeout_seconds": 300,
            "timeout_choice": "denied",
        },
    )

    # The response will trigger the handle-isolation-response playbook
    # when the human responds (or after 5 minutes with choice="denied"
    # and responder="timeout").
    return {"data": {"request_id": response["data"]["request_id"]}}
```

## Response Flow

1. A feedback request is created and stored with a 7-day TTL
2. The question is delivered via the configured channel (Slack message or web URL)
3. The respondent clicks a button or submits a text response (or the timeout fires if configured)
4. The response is routed through the organization's webhook adapter (authenticated via `lc-secret` header)
5. A D&R rule matches the response event and triggers the extension's `process_response` action
6. The extension atomically claims the request (preventing duplicate processing) and dispatches the response to the configured destination

If a timeout is configured and no human responds before the deadline, the system automatically sends a response with the configured default choice. The timeout response includes `responder: "timeout"` and `responder_verified: false` so downstream automation can distinguish it from human responses.

Feedback requests expire after **7 days**. Expired requests show an error in the web UI and are rejected by the extension.

Responses are protected against replay: once a response is processed, any duplicate deliveries (from webhook retries or replay) are rejected. This also prevents races between a human response and a timeout firing simultaneously -- whichever is processed first claims the request.

## Slack Setup

To use Slack channels:

1. Create a Slack App with "Interactivity & Shortcuts" enabled
2. Set the Request URL to the Slack callback endpoint: `https://feedback-system.limacharlie.io/callback/slack`
3. Install the app to your Slack workspace and note the Bot User OAuth Token
4. In LimaCharlie, create a [Slack Tailored Output](../../outputs/destinations/slack.md) with:
    - `slack_api_token`: the Bot User OAuth Token (can be a `hive://secret/<name>` reference)
    - `slack_channel`: the target channel (e.g. `#security-ops`)
5. Add a Slack channel to your extension config referencing the output name (see [Channel Configuration](#channel-configuration)). For example, a channel with `name: "ops"`, `channel_type: "slack"`, and `output_name: "my-slack-output"`.
6. Recommended for approvals, and required for requests with [`playbook_credentials`](#playbook-credentials): add a `slack_signing_secret` to the channel so clicks are verified (see [Verifying Slack clicks](#verifying-slack-clicks)).

!!! note
    For `request_question` feedback type, Slack shows a "Respond" button that links to the web UI, since Slack interactive messages do not support inline text input fields.

The `slack_api_token` of the output can be a `hive://secret/<name>` reference.

### Verifying Slack clicks

Each Slack message carries the request ID in its buttons, which every member of the Slack channel can see. Without verification, anyone who learns a request ID could send a forged click with any choice and any user name. To prevent this, give the Slack channel the **Signing Secret** of your Slack app. The field is optional but recommended for approval flows, and requests with [`playbook_credentials`](#playbook-credentials) need it.

1. In your Slack app, open **Basic Information** → **App Credentials** and copy the **Signing Secret**.
2. Store it in the organization's `secret` hive, for example under the name `slack-signing-secret`.
3. Set `slack_signing_secret` on the Slack channel to a reference to that secret:

```bash
limacharlie feedback channel update --name slack-ops \
  --slack-signing-secret hive://secret/slack-signing-secret
```

Or in the extension config:

```yaml
channels:
  - name: slack-ops
    channel_type: slack
    output_name: my-slack-output
    slack_signing_secret: hive://secret/slack-signing-secret
```

Make sure the Request URL of the app's "Interactivity & Shortcuts" page is `https://feedback-system.limacharlie.io/callback/slack`.

When a signing secret is set:

- Every Slack button click is verified: its signature must match and its timestamp must be within a 5-minute window. A click that fails the check is refused and the request stays pending.
- Approvals and acknowledgements on this channel can only be answered from Slack. The web link refuses them, since it would skip the check. Questions are still answered on the web form.
- Responses carry `responder_verified: true`, so playbooks can rely on `responder_id` and `responder_team_id`.

When it is not set, clicks are accepted without verification and the web link can answer the request. Requests with `playbook_credentials` are refused on such a channel.

Details:

- The secret is read when a request is sent. Requests sent before you added or changed it are not affected.
- If the reference cannot be resolved (the secret is missing, disabled or empty), sending the request fails with an error and nothing is posted to Slack.

### Two-Person Approval

To require approval from two different people, set a `slack_signing_secret` on the channel and make the playbook that receives the responses:

- require `responder_verified` to be `true` on both responses,
- identify approvers by `responder_id` (and `responder_team_id` for Slack), never by `responder`, since a username can be changed,
- refuse a second approval coming from the same `responder_id`.

Without a signing secret, anyone in the Slack channel can post a click with any user ID, so the IDs of an unverified response prove nothing.

The fields reach the playbook in its `data["data"]`, as in the other playbook examples. This playbook accepts an approval only from a verified click by a listed approver. The IDs are placeholders: use your own Slack user and team IDs.

```python
# (team ID, user ID) pairs allowed to approve.
APPROVERS = {("T0000001", "U0000001"), ("T0000001", "U0000002")}

def playbook(sdk, data):
    response = data.get("data") or {}

    # Ignore identities that were not cryptographically verified.
    if not response.get("responder_verified"):
        return {"data": {"accepted": False, "reason": "unverified responder"}}

    approver = (response.get("responder_team_id"), response.get("responder_id"))
    if response.get("choice") != "approved" or approver not in APPROVERS:
        return {"data": {"accepted": False, "reason": "not an approval from a listed approver"}}

    # Keep the approver IDs (for example in a case or a Hive record) and wait
    # for a second, different approver before acting.
    return {"data": {"accepted": True, "approver": list(approver)}}
```

## Telegram Setup

To use Telegram channels, you need a Telegram bot and a LimaCharlie Tailored Output with its credentials.

### Step 1: Create a Telegram Bot

1. Open Telegram and start a conversation with [**@BotFather**](https://t.me/BotFather) ([Telegram Bot API documentation](https://core.telegram.org/bots#botfather))
2. Send `/newbot` and follow the prompts to choose a name and username
3. BotFather will respond with a **bot token** (e.g. `123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`). Save this token.
4. Add the bot to the Telegram group or channel where you want feedback messages delivered
5. Get the **chat ID** of the group or channel. You can do this by:
    - Adding the bot to the group, sending a message, then checking `https://api.telegram.org/bot<TOKEN>/getUpdates` for the `chat.id` field
    - For channels, the chat ID is typically a negative number like `-1001234567890`

For more information, see the [Telegram Bot API documentation](https://core.telegram.org/bots/api).

### Step 2: Create a Tailored Output

In LimaCharlie, create a Telegram [Tailored Output](../../outputs/index.md) with:

- `bot_token`: the bot token from BotFather (can be a `hive://secret/<name>` reference)
- `chat_id`: the target chat, group, or channel ID

### Step 3: Add a Telegram Channel

Add a channel to your extension config referencing the output name:

```yaml
channels:
  - name: tg-ops
    channel_type: telegram
    output_name: my-telegram-output
```

### How Telegram Responses Work

For `simple_approval` and `acknowledgement` feedback types, Telegram messages include **inline keyboard buttons** (Approve/Deny or Acknowledge) that the respondent can tap directly in the chat. The response is processed immediately without leaving Telegram.

For `request_question`, a "Respond" button links to the web UI since Telegram inline keyboards do not support text input.

When a response is received, the original Telegram message is updated to show the choice and who responded. Telegram callbacks are always verified with a secret token the extension registers with Telegram, so Telegram responses carry `responder_verified: true` and the Telegram user ID as `responder_id`. Approvals and acknowledgements sent to Telegram can only be answered with the chat's buttons, not through the web link.

!!! note
    The extension automatically registers a webhook with the Telegram bot (using [`setWebhook`](https://core.telegram.org/bots/api#setwebhook)) to receive button-click callbacks. If the bot is also used for other webhook-based integrations, the ext-feedback webhook registration will override the existing one. Use a dedicated bot for ext-feedback if this is a concern.

## Microsoft Teams Setup

To use Microsoft Teams channels, you need a Teams Workflow webhook URL and a LimaCharlie Tailored Output.

!!! warning "Incoming Webhooks retired"
    Microsoft retired Office 365 Connectors (including Incoming Webhooks) from Teams. You must use a Power Automate Workflow as described below.

### Create a Workflow Webhook

1. In Microsoft Teams, navigate to the channel where you want feedback messages
2. Click **...** (More options) next to the channel name
3. Select **Workflows**
4. Search for and select the **Send webhook alerts to a channel** template
5. Give the workflow a name (e.g. "LimaCharlie Feedback") and authenticate your account
6. Click **Next**, confirm the Team and Channel, then click **Add workflow**
7. Copy the webhook URL from the confirmation dialog

For details, see [Create incoming webhooks with Workflows](https://support.microsoft.com/en-us/office/create-incoming-webhooks-with-workflows-for-microsoft-teams-8ae491c7-0394-4861-ba59-055e33f75498).

### Create the Tailored Output

In LimaCharlie, create a Microsoft Teams [Tailored Output](../../outputs/index.md) with:

- `webhook_url`: the Teams webhook URL (can be a `hive://secret/<name>` reference)

### Add a Teams Channel

Add a channel to your extension config referencing the output name:

```yaml
channels:
  - name: teams-ops
    channel_type: ms_teams
    output_name: my-teams-output
```

### How Teams Responses Work

Feedback requests are delivered as [Adaptive Cards](https://learn.microsoft.com/en-us/adaptive-cards/) in the Teams channel. The card displays the question and a button that opens the web approval page in a browser. Responses are collected through the web UI.

## Email Setup

To use email channels, you need an SMTP server and a LimaCharlie Tailored Output with its credentials.

### Create a Tailored Output

In LimaCharlie, create an SMTP [Tailored Output](../../outputs/index.md) with:

- `dest_host`: SMTP server address, optionally with port (e.g. `smtp.example.com:587`). Defaults to port 587 if not specified.
- `dest_email`: the recipient email address (e.g. `soc@example.com`)
- `from_email`: the sender email address (e.g. `limacharlie@example.com`)
- `username` (optional): SMTP authentication username
- `password` (optional): SMTP authentication password (can be a `hive://secret/<name>` reference)

### Add an Email Channel

Add a channel to your extension config referencing the output name:

```yaml
channels:
  - name: email-ops
    channel_type: email
    output_name: my-smtp-output
```

### How Email Responses Work

The extension sends an HTML email containing the feedback question and a **Respond** button that links to the web approval page. Responses are collected through the web UI.

## Actions Reference

| Action | User-facing | Description |
|--------|:-----------:|-------------|
| `request_simple_approval` | Yes | Send a feedback request with Approve/Deny buttons |
| `request_acknowledgement` | Yes | Send a feedback request with an Acknowledge button |
| `request_question` | Yes | Send a question with a free-form text input |
| `send_notification` | Yes | Tell people that a workflow run needs them. Nobody can answer from the message. |
| `process_response` | No | Internal: processes a response received via webhook |

### request_simple_approval Parameters

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `channel` | Yes | Name of the feedback channel |
| `question` | Yes | The question or prompt to present |
| `feedback_destination` | Yes | `case`, `playbook`, or `ai_agent` |
| `case_id` | When destination is `case` | Case to add the response note to |
| `playbook_name` | When destination is `playbook` | Playbook to trigger with the response |
| `playbook_credentials` | No | API key the playbook runs with, as a `hive://secret/<name>` reference. Only when destination is `playbook`. See [Playbook Credentials](#playbook-credentials). |
| `ai_agent_name` | When destination is `ai_agent` | Name of the `ai_agent` hive record to start a session with |
| `approved_content` | No | JSON data included when the respondent approves |
| `denied_content` | No | JSON data included when the respondent denies |
| `timeout_seconds` | No | Auto-respond after this many seconds if no response (minimum 60) |
| `timeout_choice` | When `timeout_seconds` is set | Choice to auto-select on timeout: `approved` or `denied` |
| `timeout_content` | No | JSON data for the timeout response (overrides the choice's content) |

### request_acknowledgement Parameters

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `channel` | Yes | Name of the feedback channel |
| `question` | Yes | The question or prompt to present |
| `feedback_destination` | Yes | `case`, `playbook`, or `ai_agent` |
| `case_id` | When destination is `case` | Case to add the response note to |
| `playbook_name` | When destination is `playbook` | Playbook to trigger with the response |
| `playbook_credentials` | No | API key the playbook runs with, as a `hive://secret/<name>` reference. Only when destination is `playbook`. See [Playbook Credentials](#playbook-credentials). |
| `ai_agent_name` | When destination is `ai_agent` | Name of the `ai_agent` hive record to start a session with |
| `acknowledged_content` | No | JSON data included when the respondent acknowledges |
| `timeout_seconds` | No | Auto-acknowledge after this many seconds if no response (minimum 60) |
| `timeout_content` | No | JSON data for the timeout response (overrides `acknowledged_content`) |

### request_question Parameters

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `channel` | Yes | Name of the feedback channel |
| `question` | Yes | The question or prompt to present |
| `feedback_destination` | Yes | `case`, `playbook`, or `ai_agent` |
| `case_id` | When destination is `case` | Case to add the response note to |
| `playbook_name` | When destination is `playbook` | Playbook to trigger with the response |
| `playbook_credentials` | No | API key the playbook runs with, as a `hive://secret/<name>` reference. Only when destination is `playbook`. See [Playbook Credentials](#playbook-credentials). |
| `ai_agent_name` | When destination is `ai_agent` | Name of the `ai_agent` hive record to start a session with |
| `timeout_seconds` | No | Auto-answer after this many seconds if no response (minimum 60) |
| `timeout_content` | When `timeout_seconds` is set | JSON data used as the automatic answer on timeout (required for question type) |

### send_notification Parameters

Workflows sends its notices and alerts with this action. The message has a
fixed title per kind, the workflow, step and run, and one link that opens
the run in the console. Without a run, the link opens the list of runs. For
`rebuild` it opens the organization's workflows, and for `fleet` the page of
all organizations. Nobody can answer, approve or change anything from
it. Every field is a string, and any other field is refused.

| Parameter | Required | Description |
|-----------|:--------:|-------------|
| `channel` | Yes | A `slack`, `email`, `telegram` or `ms_teams` channel. A `web` channel is refused. |
| `workflow` | Yes | The workflow name |
| `kind` | Yes | `question`, `approval`, `reminder` or `escalation`, which need `run_id` and `step`. `notice`, which needs `run_id`. `message`, which needs `run_id` and `text`. `failure`, `unclear`, `silence`, `slow`, `volume` or `start_limit`, where `run_id` and `step` are optional. `rebuild`, for workflows that stop unless they are rebuilt, and `fleet`, for a workflow that needs attention in one or more organizations: neither takes `run_id` or `step`. |
| `reason` | Kind `fleet` | `failure`, `approval` or `limit`. Refused with any other kind. |
| `run_id` | Per kind | The run: 64 lower-case hex characters |
| `step` | Per kind | The step ID, only with `run_id` |
| `text` | Kind `message` | 1 to 1,000 characters. See [Send your own text](../../../3-detection-response/workflows/requests.md#send-your-own-text). |
| `operation` | No | Kinds `approval`, `reminder` and `escalation`. The catalog name with its version, such as `sensor.isolate@1`. Shown as "Action: Isolate a sensor". |
| `target` | No | Kinds `approval`, `reminder` and `escalation`. A host name or ID of 1 to 253 characters. Shown as "On: WEB-01". |
| `count` | No | Kinds `approval`, `reminder`, `escalation`, `question`, `unclear` and `rebuild`. A whole number from 1 to 1000. Shown for an approval as "Approvals waiting: 3". |
| `expires_at` | No | Kinds `approval`, `reminder`, `escalation`, `question` and `rebuild`. An RFC 3339 time. Shown for an approval as "Decide before: December 22, 2026 16:00 UTC", always in UTC and without seconds. |

The response is `{"notification_id": "<uuid>"}`. A `feedback_notification`
event with the same fields, without the text, goes to the organization's
ext-feedback adapter for audit.

For an email channel, the response can also have `refused_recipients`, the
number of recipients the mail server refused while the others got the mail,
and `warning`, which says what to change in the channel's output.

`operation`, `target`, `count` and `expires_at` say what waits. They come
first in the message. Without them, the message is the fixed one.

- A field that the table does not list for the kind is refused.
- For a message about several approvals, send only what they share. A
  `target` next to a `count` of 3 reads as three approvals for that target.
  `expires_at` is then the earliest deadline.
- The platform fills them in, not the workflow's author, so the channel does
  not need `allow_workflow_text`. A host name can hold anything, so `target` is
  rewritten like workflow text and kept on one line: `web01.corp.example`
  is shown as `web01[.]corp[.]example`.
- An operation that the extension has no words for is shown by its name,
  such as `sensor[.]new[@]1`.
- A value in the wrong format, or an empty one, is refused with a message
  such as `count must be a whole number from 1 to 1000` or
  `expires_at must be an RFC 3339 time such as 2026-01-31T18:00:00Z`.
