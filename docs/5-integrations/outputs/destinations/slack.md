# Slack

Output detections, audit, deployment, artifact and tailored records to a Slack community and channel. This destination does not support the event stream.

- `slack_api_token`: the Bot User OAuth Token from your Slack App.
- `slack_channel`: the channel to output to within the community (e.g. `#detections`). Defaults to `#general`.
- `message`: (optional) a [template string](../../../4-data-queries/template-strings.md) for the text of the message.
- `attachment_text`: (optional) a template string for the text of the message's attachment. By default, the attachment is the record as JSON, or only its message for audit records.
- `color`: (optional) the color of the message's attachment: `good`, `warning`, `danger` or a hex value such as `#439FE0`. By default it depends on the record: `danger` for detections, `good` for audit and deployment records, `warning` for artifacts.

Example:

```text
slack_api_token: xoxb-your-bot-token
slack_channel: "#detections"
```

## Custom transforms

A [`custom_transform`](../../../4-data-queries/template-transforms.md) replaces the record in the message's attachment:

- A transform that builds a JSON object is shown as JSON, in a code block.
- A transform that builds text is shown as written, so you can use Slack's own formatting. For example, `*{{ .cat }}* on {{ .routing.hostname }}` shows the name of the detection in bold.

When `attachment_text` is set, it is used for the attachment and the `custom_transform` has no effect.

## Provisioning

To use this Output, you need to create a Slack App and Bot:

1. Go to [https://api.slack.com/apps](https://api.slack.com/apps)
2. Click **Create New App**, select **From scratch**, and choose the workspace
3. From the sidebar, click **OAuth & Permissions**
4. Under **Bot Token Scopes**, click **Add an OAuth Scope** and add `chat:write`
5. From the sidebar, click **Install App**, then **Install to Workspace**
6. Copy the **Bot User OAuth Token** — this is the `slack_api_token` you need in LimaCharlie
7. In your Slack workspace, go to the target channel and invite the bot with the slash command: `/invite @your-app-name`

### Interactivity Setup (for ext-feedback)

If using this output with the [Feedback extension](../../extensions/limacharlie/feedback.md) for interactive Slack messages (approval buttons, acknowledgements):

1. In your Slack App settings ([api.slack.com/apps](https://api.slack.com/apps)), click **Interactivity & Shortcuts** in the sidebar
2. Toggle **Interactivity** to **On**
3. Set the **Request URL** to `https://feedback-system.limacharlie.io/callback/slack`
4. Click **Save Changes**

This allows Slack to send button-click interactions back to the feedback extension for processing. No additional LimaCharlie output parameters are needed — the extension registers the callback automatically.
