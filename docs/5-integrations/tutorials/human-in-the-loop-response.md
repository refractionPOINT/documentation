# Human-in-the-Loop Response Automation

This tutorial walks through building an end-to-end workflow that detects a credential dumping tool, asks a SOC analyst for approval before isolating the host, and carries out the decision with a Python playbook. It uses D&R rules, the [Feedback extension](../extensions/limacharlie/feedback.md) and [Playbooks](../extensions/limacharlie/playbook.md).

## What You Will Build

```text
NEW_PROCESS event (mimikatz.exe)
        |
        v
  D&R rule 1 detects it and asks
  ext-feedback for an approval
  (suppressed per-host per-hour)
        |
        v
  Analyst clicks Approve or Deny
  (auto-denied after 10 minutes)
        |
        v
  Relay playbook publishes the
  decision (no credentials)
        |
        v
  D&R rule 2 starts the response
  playbook with an API key
        |
    +---+---+
    |       |
 Approved  Denied
    |       |
 Isolate   Tag host
 the host  for monitoring
```

**Why human-in-the-loop?** Automated isolation is effective but disruptive. A sysadmin running a legitimate tool on a server, or a red team engagement, can trigger credential-tool detections. Asking a human before isolating avoids costly false-positive disruptions while still ensuring fast response when the threat is real.

**Why two playbooks?** A playbook can act on sensors only when the request that starts it has `credentials`. Feedback starts a playbook without credentials, so that playbook cannot isolate anything. It can still return data, and LimaCharlie publishes what a playbook returns as a [`run_success` event](../extensions/limacharlie/playbook.md#run-events). A D&R rule matches that event and starts the second playbook, this time with an API key.

## Prerequisites

Subscribe to the following extensions in the [LimaCharlie marketplace](https://app.limacharlie.io/add-ons):

- **Feedback** (`ext-feedback`) -- delivers approval requests and collects responses
- **Playbook** (`ext-playbook`) -- executes Python playbooks

You also need a [Slack Tailored Output](../outputs/destinations/slack.md) configured with a `slack_api_token` and `slack_channel`. See [Feedback Slack Setup](../extensions/limacharlie/feedback.md#slack-setup) for details on creating a Slack App with interactivity enabled.

!!! tip "No Slack?"
    You can use any channel type ([Telegram](../extensions/limacharlie/feedback.md#telegram-setup), [Microsoft Teams](../extensions/limacharlie/feedback.md#microsoft-teams-setup), [email](../extensions/limacharlie/feedback.md#email-setup), or `web`). Replace the channel type in Step 1 accordingly. The rest of the tutorial is the same for every channel.

## Step 1: Create a Feedback Channel

Add a Slack channel to the Feedback extension config. This tells ext-feedback where to deliver approval requests.

=== "CLI"
    ```bash
    limacharlie feedback channel add \
      --name soc-approvals \
      --type slack \
      --output-name my-slack-output
    ```

=== "Infrastructure as Code"
    ```yaml
    version: 3
    hives:
      extension_config:
        ext-feedback:
          data:
            channels:
              - name: soc-approvals
                channel_type: slack
                output_name: my-slack-output
          usr_mtd:
            enabled: true
            expiry: 0
            tags: []
            comment: ""
    ```

Verify the channel was created:

```bash
limacharlie feedback channel list
```

An approval here isolates a host, so give the channel a `slack_signing_secret` too. Feedback then refuses clicks that do not come from Slack. See [Verifying Slack clicks](../extensions/limacharlie/feedback.md#verifying-slack-clicks).

## Step 2: Create the API Key

The response playbook needs an API key with `sensor.task` (to isolate) and `sensor.tag` (to tag). This command creates the key and stores it as the secret `isolation-playbook-key`:

```bash
limacharlie api-key create \
  --name isolation-playbook \
  --permissions sensor.task,sensor.tag \
  --store-secret isolation-playbook-key
```

## Step 3: Create the Two Playbooks

Create both playbooks in the Playbooks section (Automation > Playbooks in the web UI), or with [Infrastructure as Code](#infrastructure-as-code). They run on the default Python SDK, v4.

### The Relay Playbook

Name it `relay-isolation-decision`. Feedback starts it with the analyst's answer in `data["data"]`. It only checks the answer and returns it.

```python
FIELDS = ("choice", "responder", "responder_verified", "content")

def playbook(sdk, data):
    # Feedback sends no credentials, so sdk is None here.
    response = data.get("data") or {}
    if response.get("choice") not in ("approved", "denied"):
        return {"error": "not an approval response"}

    # Returned data is published as a run_success event.
    return {"data": {k: response[k] for k in FIELDS if k in response}}
```

Feedback sends these fields, among others (see [Response Data](../extensions/limacharlie/feedback.md#response-data)):

| Field | Description |
|-------|-------------|
| `choice` | `approved` or `denied` |
| `responder` | Username of the person who responded, or `timeout` |
| `responder_verified` | `true` when Feedback verified who clicked |
| `content` | The JSON from `approved_content` or `denied_content` in the first D&R rule, whichever matches the choice. This is how the sensor ID and hostname reach the playbooks. |

### The Response Playbook

Name it `handle-isolation-decision`. The second D&R rule starts it with the API key, so it gets an `sdk`.

```python
from limacharlie.Sensor import Sensor

def playbook(sdk, data):
    if not sdk:
        return {"error": "credentials required"}

    # What the relay playbook returned.
    decision = data.get("data") or {}
    content = decision.get("content") or {}
    responder = decision.get("responder")
    sid = content.get("sid")
    hostname = content.get("hostname", "unknown")

    if not sid:
        return {"error": "no sensor ID in the response content"}

    sensor = Sensor(sdk, sid)

    if decision.get("choice") == "approved":
        # Isolate the host from the network.
        sensor.isolateNetwork()

        # Generate a detection so this shows up in the Detections view.
        return {
            "detection": {
                "summary": f"Host {hostname} isolated after cred-tool detection (approved by {responder})",
                "sid": sid,
                "hostname": hostname,
                "file_path": content.get("file_path"),
            },
            "cat": "Credential-Tool-Host-Isolated",
        }

    # Denied, or nobody answered in time: tag the host for 24 hours.
    sensor.tag("cred-tool-monitor", ttl=86400)
    return {
        "data": {
            "action": "monitoring",
            "hostname": hostname,
            "decided_by": responder,
        },
    }
```

## Step 4: Write the D&R Rules

### Rule 1: Detect and Ask

The detection matches processes whose file path ends with known credential dumping tool names:

```yaml
op: or
rules:
  - op: ends with
    event: NEW_PROCESS
    path: event/FILE_PATH
    value: mimikatz.exe
    case sensitive: false
  - op: ends with
    event: NEW_PROCESS
    path: event/FILE_PATH
    value: procdump.exe
    case sensitive: false
  - op: ends with
    event: NEW_PROCESS
    path: event/FILE_PATH
    value: pypykatz.exe
    case sensitive: false
```

!!! note
    This is a simplified detection for illustration. Production rules would include additional context (e.g., command-line arguments targeting `lsass`, hash lookups, or behavioral patterns).

The response reports the detection and requests approval via ext-feedback:

```yaml
- action: report
  name: cred-tool-detected - {{ .routing.hostname }}

- action: extension request
  extension name: ext-feedback
  extension action: request_simple_approval
  extension request:
    channel: '{{ "soc-approvals" }}'
    question: '{{ "Credential dumping tool detected on " }}{{ .routing.hostname }}{{ " (process: " }}{{ base .event.FILE_PATH }}{{ "). Isolate this host?" }}'
    feedback_destination: '{{ "playbook" }}'
    playbook_name: '{{ "relay-isolation-decision" }}'
    approved_content:
      sid: routing.sid
      hostname: routing.hostname
      file_path: event.FILE_PATH
    denied_content:
      sid: routing.sid
      hostname: routing.hostname
      file_path: event.FILE_PATH
    timeout_seconds: 600
    timeout_choice: '{{ "denied" }}'
  suppression:
    max_count: 1
    period: 1h
    is_global: false
    keys:
      - 'cred-tool-isolation'
      - '{{ .routing.hostname }}'
```

**Key design decisions:**

- **Suppression** prevents the same host from flooding the Slack channel. Keyed on hostname, it ensures at most one approval request per host per hour. Without this, a noisy process restarting repeatedly would generate dozens of Slack messages.
- **Timeout** auto-denies after 10 minutes. The playbooks still run on timeout (with `responder: "timeout"`), so the host gets tagged for monitoring even if no one is watching Slack.
- **`approved_content` / `denied_content`** carry the sensor ID and hostname through the human decision point, so the playbook has everything it needs to act.

### Rule 2: Start the Response With Credentials

This rule matches the `run_success` event of the relay playbook. The `is tagged` condition limits it to events from the Playbook extension itself.

Detection:

```yaml
event: run_success
op: and
rules:
  - op: is tagged
    tag: ext:ext-playbook
  - op: is
    path: event/name
    value: relay-isolation-decision
  - op: exists
    path: event/data/content/sid
```

Response:

```yaml
- action: extension request
  extension name: ext-playbook
  extension action: run_playbook
  extension request:
    name: '{{ "handle-isolation-decision" }}'
    credentials: '{{ "hive://secret/isolation-playbook-key" }}'
    data: event.data
```

`data: event.data` passes everything the relay playbook returned to the response playbook.

!!! warning "Who can start the response"
    Anyone who can make extension requests in the organization can start the relay playbook with data of their own, and rule 2 then acts on it. To limit who can run it, see [Restricting who can run a playbook](../extensions/limacharlie/playbook.md#restricting-who-can-run-a-playbook).

## Step 5: Test the Workflow

You can test everything after the first rule by sending a feedback request from the CLI. Use the sensor ID of a test machine: **Approve** really isolates it.

```bash
limacharlie feedback request-approval \
  --channel soc-approvals \
  --question "TEST: Credential dumping tool detected on workstation-42. Isolate this host?" \
  --destination playbook --playbook relay-isolation-decision \
  --approved-content '{"sid": "YOUR_SENSOR_SID", "hostname": "workstation-42", "file_path": "C:\\tools\\mimikatz.exe"}' \
  --denied-content '{"sid": "YOUR_SENSOR_SID", "hostname": "workstation-42", "file_path": "C:\\tools\\mimikatz.exe"}' \
  --timeout 120 --timeout-choice denied
```

After running this command:

1. A message appears in your Slack channel with **Approve** and **Deny** buttons.
2. Click **Deny** first. The sensor gets the tag `cred-tool-monitor` for 24 hours.
3. Send the request again and click **Approve**. The sensor is isolated and a `Credential-Tool-Host-Isolated` detection appears.
4. Remove the isolation with `limacharlie endpoint-policy rejoin --sid YOUR_SENSOR_SID`.

To test without Slack, add a `web` channel and use it in the command above. The CLI then returns a `url` that you open in your browser to respond.

```bash
limacharlie feedback channel add --name test-web --type web
```

If nothing happens after you respond, open the Timeline of the `ext-playbook` sensor and look for these events:

| What you see | What it means |
|---|---|
| No `run_success` from `relay-isolation-decision` | Feedback did not start the relay playbook. Check the playbook name and the organization's errors (`limacharlie org errors`). |
| `run_success` from the relay, and no event from `handle-isolation-decision` | Rule 2 did not match, or its request was refused. Check that the rule is enabled and that the secret exists, then check the organization's errors. |
| `run_error` from `handle-isolation-decision` | The playbook ran and failed. The `error` field says why, for example a permission the API key does not have. |

## Infrastructure as Code

The two playbooks and the two rules as one file, to deploy with [git-sync](../extensions/limacharlie/git-sync.md) or the [Infrastructure extension](../extensions/limacharlie/infrastructure.md). Add the feedback channel from Step 1. Create the secret in each organization, and keep its value out of the repository.

```yaml
version: 3
hives:
  playbook:
    relay-isolation-decision:
      data:
        python: |-
          FIELDS = ("choice", "responder", "responder_verified", "content")

          def playbook(sdk, data):
              # Feedback sends no credentials, so sdk is None here.
              response = data.get("data") or {}
              if response.get("choice") not in ("approved", "denied"):
                  return {"error": "not an approval response"}

              # Returned data is published as a run_success event.
              return {"data": {k: response[k] for k in FIELDS if k in response}}
      usr_mtd:
        enabled: true
        expiry: 0
        tags: []
        comment: "Publishes isolation decisions from ext-feedback"
    handle-isolation-decision:
      data:
        python: |-
          from limacharlie.Sensor import Sensor

          def playbook(sdk, data):
              if not sdk:
                  return {"error": "credentials required"}

              # What the relay playbook returned.
              decision = data.get("data") or {}
              content = decision.get("content") or {}
              responder = decision.get("responder")
              sid = content.get("sid")
              hostname = content.get("hostname", "unknown")

              if not sid:
                  return {"error": "no sensor ID in the response content"}

              sensor = Sensor(sdk, sid)

              if decision.get("choice") == "approved":
                  # Isolate the host from the network.
                  sensor.isolateNetwork()

                  # Generate a detection so this shows up in the Detections view.
                  return {
                      "detection": {
                          "summary": f"Host {hostname} isolated after cred-tool detection (approved by {responder})",
                          "sid": sid,
                          "hostname": hostname,
                          "file_path": content.get("file_path"),
                      },
                      "cat": "Credential-Tool-Host-Isolated",
                  }

              # Denied, or nobody answered in time: tag the host for 24 hours.
              sensor.tag("cred-tool-monitor", ttl=86400)
              return {
                  "data": {
                      "action": "monitoring",
                      "hostname": hostname,
                      "decided_by": responder,
                  },
              }
      usr_mtd:
        enabled: true
        expiry: 0
        tags: []
        comment: "Isolates or tags a host after an ext-feedback decision"
  dr-general:
    cred-tool-ask-isolation:
      data:
        detect:
          op: or
          rules:
            - op: ends with
              event: NEW_PROCESS
              path: event/FILE_PATH
              value: mimikatz.exe
              case sensitive: false
            - op: ends with
              event: NEW_PROCESS
              path: event/FILE_PATH
              value: procdump.exe
              case sensitive: false
            - op: ends with
              event: NEW_PROCESS
              path: event/FILE_PATH
              value: pypykatz.exe
              case sensitive: false
        respond:
          - action: report
            name: cred-tool-detected - {{ .routing.hostname }}
          - action: extension request
            extension name: ext-feedback
            extension action: request_simple_approval
            extension request:
              channel: '{{ "soc-approvals" }}'
              question: '{{ "Credential dumping tool detected on " }}{{ .routing.hostname }}{{ " (process: " }}{{ base .event.FILE_PATH }}{{ "). Isolate this host?" }}'
              feedback_destination: '{{ "playbook" }}'
              playbook_name: '{{ "relay-isolation-decision" }}'
              approved_content:
                sid: routing.sid
                hostname: routing.hostname
                file_path: event.FILE_PATH
              denied_content:
                sid: routing.sid
                hostname: routing.hostname
                file_path: event.FILE_PATH
              timeout_seconds: 600
              timeout_choice: '{{ "denied" }}'
            suppression:
              max_count: 1
              period: 1h
              is_global: false
              keys:
                - 'cred-tool-isolation'
                - '{{ .routing.hostname }}'
      usr_mtd:
        enabled: true
        expiry: 0
        tags: []
        comment: ""
    cred-tool-run-response:
      data:
        detect:
          event: run_success
          op: and
          rules:
            - op: is tagged
              tag: ext:ext-playbook
            - op: is
              path: event/name
              value: relay-isolation-decision
            - op: exists
              path: event/data/content/sid
        respond:
          - action: extension request
            extension name: ext-playbook
            extension action: run_playbook
            extension request:
              name: '{{ "handle-isolation-decision" }}'
              credentials: '{{ "hive://secret/isolation-playbook-key" }}'
              data: event.data
      usr_mtd:
        enabled: true
        expiry: 0
        tags: []
        comment: ""
```

## Extending the Pattern

**Escalation chain:** Set a second approval request on a different channel (e.g., `management-approvals`) for when the timeout fires. The response playbook has credentials, so it can send the request itself, as in the [Feedback playbook example](../extensions/limacharlie/feedback.md#playbook-example). Its API key then also needs `ext.request`.

**Multi-step workflow:** Chain multiple feedback requests. For example, after isolation approval, ask "Run memory forensics on this host?" and add a rule that starts a [Velociraptor](../extensions/third-party/velociraptor.md) or [Dumper](../extensions/limacharlie/dumper.md) collection.

**Audit trail:** Set the feedback destination to `case` instead of `playbook` to log an approval decision as a case note. A `case` destination only writes the note: it does not start a response.

**AI agent follow-up:** Set the feedback destination to `ai_agent` to start an AI agent session when the human responds. The agent receives the feedback response appended to its prompt. It needs no relay, because its `ai_agent` record names the API key it uses.
