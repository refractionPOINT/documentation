# Playbook [LABS]

> LimaCharlie LABS

!!! note "Choosing the Python SDK version"
    Each playbook runs on either the LimaCharlie [Python SDK v4](../../../6-developer-guide/sdks/python-sdk-v4.md)
    (the default) or the [Python SDK v5](../../../6-developer-guide/sdks/python-sdk.md).
    Existing playbooks keep running on v4. See [Python SDK version](#python-sdk-version) below to opt a playbook into v5.

The Playbook Extension allows you to execute Python playbooks within the context of your Organization in order to automate tasks and customize more complex detections.

The playbooks themselves are managed in the playbook Hive Configurations and can be managed across tenants using the Infrastructure as Code extension.

The execution of a playbook can be triggered through the following means:

1. Interactively in the web app by going to the Extensions section for the Playbook extension, or with a [UI Action](../../../9-ai-sessions/ui-actions.md), a button you add to detections, cases, sensors or D&R rules.
2. By issuing an `extension request` action through a [D&R rule](../../../3-detection-response/examples.md).
3. By issuing an extension request on the API directly: <https://api.limacharlie.io/static/swagger/#/Extensions/createExtensionRequest>
4. By issuing an extension request through the Python CLI/SDK or Golang SDK.

This means playbooks can be issued in a fully automated fashion based on events, detections, audit messages or any other [target](../../../3-detection-response/alternate-targets.md) of D&R rules. But it can also be used in an ad-hoc fashion triggered manually.

## Enabling Extension

The Playbook extension can be enabled by subscribing your organization to the ext-playbook add-on.

![Enabling Extension The Playbook extension can be enabled by subscribing your organization to the ext-playbook add-on](../../../assets/images/image(317).png)

## Accessing Playbooks

Playbooks are created, modified, and deleted via the Playbooks option located within the Automation menu.

> Note: If you are unable to see the Playbooks option, ensure your user account has the appropriate permissions enabled.
>
> ![Playbooks are created, modified, and deleted via the Playbooks option located within the Automation menu](../../../assets/images/image(319).png)

![Playbooks option in the Automation menu](../../../assets/images/image(321).png)

## Usage

When invoking a playbook, all you need is the playbook name as defined in Hive. Optionally, a playbook can also receive a JSON dictionary object as parameters, this is useful when triggering a playbook from a D&R rule and you want to pass some context, or when passing context interactively.

### D&R rule example

Here is an example D&R rule starting a new invocation of a playbook.

```yaml
- action: extension request
  extension name: ext-playbook
  extension action: run_playbook
  extension request:
    name: '{{ "my-playbook" }}'
    credentials: '{{ "hive://secret/my-api-key" }}'
    data:
      some: event.FILE_PATH
      for_the: '{{ "running of the playbook" }}'
```

### Python example

Using the Python SDK v5:

```python
from limacharlie.client import Client
from limacharlie.sdk.organization import Organization
from limacharlie.sdk.extensions import Extensions

# Client picks up credentials from the environment or ~/.limacharlie.d/config.yaml.
org = Organization(Client())

# Issue a request to the "ext-playbook" extension.
response = Extensions(org).request("ext-playbook", "run_playbook", {
    "name": "my-playbook",
    "credentials": "hive://secret/my-playbook-api-key",
    "data": {
        "some": "data"
    }
})

# The returned data from the playbook.
print(response)
```

Using the Python SDK v4:

```python
import limacharlie

# Manager picks up credentials from the environment or ~/.limacharlie.
man = limacharlie.Manager()
ext = limacharlie.Extension(man)

# Issue a request to the "ext-playbook" extension.
response = ext.request("ext-playbook", "run_playbook", {
    "name": "my-playbook",
    "credentials": "hive://secret/my-playbook-api-key",
    "data": {
        "some": "data"
    }
})

# The returned data from the playbook.
print(response)
```

The SDK used to *call* a playbook is independent of the SDK the playbook itself runs on.

## Restricting who can run a playbook

Without restrictions, anyone allowed to make extension requests can run every playbook in the organization, with any secret as `credentials`. Use [Resource ACLs](../../../7-administration/access/resource-acls.md) to limit both.

- **Tag a playbook** `acl:<scope>` to limit who can run it. A run is refused unless the user, API key or D&R rule that requested it is a member of every scope on the playbook: `access denied: you are not a member of the ACL scope(s) of playbook "<name>"`. Untagged playbooks run as before.
- **Tag a secret** `acl:<scope>` to limit who can use it as `credentials`. A `hive://secret/<name>` reference is resolved only for a caller that is a member of every scope on the secret. For anyone else the request is refused with `ACL_CONTENT_RESTRICTED`, and the secret never reaches the playbook. An API key passed directly as `credentials`, rather than as a `hive://secret/` reference, is not checked: the caller already holds it.
- **Add the Playbook extension's key to the scope.** The extension reads playbooks with its own org API key, named `_ext-playbook-<uuid>`. Membership matches the key's exact name, so copy it from the organization's API keys list: some keys carry a suffix such as `[bulk]`. Until that key is a member of a tagged playbook's scopes, the playbook cannot run for anyone, and the error says to add the key.
- **D&R rules** can run a tagged playbook, or use a tagged secret, only when the rule lists its scopes in `acl_scopes`. A rule written by an API key can list `*` to use that key's scopes. When the event comes from a restricted sensor, `acl_scopes` must also cover every scope on that sensor, as for any `extension request`. See [D&R rules](../../../7-administration/access/resource-acls.md#dr-rules).

```yaml
detect:
  event: NEW_PROCESS
  op: is
  path: event/FILE_PATH
  value: C:\Windows\System32\certutil.exe
respond:
  - action: extension request
    extension name: ext-playbook
    extension action: run_playbook
    extension request:
      name: '{{ "restricted-playbook" }}'
      credentials: '{{ "hive://secret/restricted-api-key" }}'
acl_scopes:
  - soc
```

These checks start as soon as the organization has at least one sensor or Hive record with an `acl:` tag, so tagging the playbook or secret is enough to turn them on. Tag and membership changes apply within a few minutes.

## Playbook structure

A playbook is a normal python script. The only required component is a top level function called `playbook` which takes 2 arguments:

- `sdk`: an instance of the LC Python SDK, pre-authenticated to the relevant Organization based on the credentials provided, if any, `None` otherwise. With SDK v4 (the default) it is a `limacharlie.Manager`; with SDK v5 it is a `limacharlie.sdk.organization.Organization`. See [Python SDK version](#python-sdk-version).
- `data`: the extension request that started the playbook. The optional JSON dictionary provided as context is in `data["data"]`; the other keys, such as `name` and `credentials`, come from the request itself. When the request has `credentials`, `data["credentials"]` holds the short-lived token exchanged from that API key (the same one `sdk` uses), so a playbook can call the LimaCharlie API directly with it as a `Bearer` token.

The token is never published by the run: wherever it appears in what the playbook returns, raises or prints, it is replaced with `[REDACTED]`. That covers the `run_success`, `run_error` and `playbook_detection` events, the response to the caller, error messages and the playbook's output. Only the exact token is replaced, and only in what the Playbook extension publishes: anything the playbook itself sends elsewhere, such as a webhook, is sent as written.

The function must return a dictionary with the following optional keys:

1. `data`: a dictionary of data to return to the caller
2. `error`: an error message (string) to return to the caller
3. `detection`: a dictionary to use as detection
4. `cat`: a string to use as the category of the detection, if `detection` is specified.

This allows your playbook to return information about its execution, return data, errors or generate a detection. The python `print()` statement is not currently being returned to the caller or otherwise accessible, so you will want to use the `data` in order to return information about the execution of your playbook.

### Run events

Besides answering the caller, each run posts events to the Organization's `ext-playbook` adapter sensor, where they show in its Timeline and D&R rules can act on them. Every event has `event` (the event type) and `name` (the playbook that ran):

| Event | Sent when | Other fields |
|---|---|---|
| `playbook_detection` | the playbook returned a `detection` | `detection`, `cat`, `duration` |
| `run_success` | the playbook returned `data` | `data`, `duration` |
| `run_error` | the playbook returned an `error`, raised an exception, or one of the events above could not be posted | `error`, and `duration` when the playbook returned the error |

`duration` is the run time in seconds.

#### Start a playbook from another playbook's result

The [Feedback](feedback.md) extension starts a playbook without `credentials`, so that playbook gets no `sdk`. Whatever it returns as `data` is still published in its `run_success` event. This rule matches that event and starts a second playbook with an API key, passing on the returned data:

```yaml
detect:
  event: run_success
  op: and
  rules:
    - op: is tagged
      tag: ext:ext-playbook
    - op: is
      path: event/name
      value: my-first-playbook
respond:
  - action: extension request
    extension name: ext-playbook
    extension action: run_playbook
    extension request:
      name: '{{ "my-second-playbook" }}'
      credentials: '{{ "hive://secret/my-api-key" }}'
      data: event.data
```

The `is tagged` condition limits the rule to events from the Playbook extension. Always match the `name` too: the second playbook also posts `run_success`, and a rule that matched it would start it again and again. See [Human-in-the-Loop Response Automation](../../tutorials/human-in-the-loop-response.md) for a complete example.

If posting an event fails because the connection dropped, it is sent once more. In rare cases that can deliver the same event twice.

A `run_error` whose `error` starts with `failed send detection call`, `failed send data call` or `failed send error call` means the playbook ran to the end, and only that event could not be delivered. Running the playbook again repeats everything it did, such as creating a ticket or sending a message.

### Python SDK version

The optional `sdk_version` field of the playbook record selects the Python SDK the playbook runs on:

| `sdk_version` | SDK | `sdk` argument |
|---|---|---|
| absent, `""` or `"4"` | [Python SDK v4](../../../6-developer-guide/sdks/python-sdk-v4.md) | `limacharlie.Manager` |
| `"5"` | [Python SDK v5](../../../6-developer-guide/sdks/python-sdk.md) | `limacharlie.sdk.organization.Organization` |

Any other value is rejected when the playbook is saved. In the web app, choose the version with the **Python SDK** selector in the playbook editor. Through the API, CLI or Infrastructure as Code, set `sdk_version` next to `python` in the record's data (see [Infrastructure as Code](#infrastructure-as-code)).

Things to know about SDK v5 playbooks:

- The value returned by `playbook()` must be JSON-serializable.
- The `is_interactive` request parameter is only supported with SDK v4. A request with `is_interactive` set to `true` for a v5 playbook is rejected.
- Each v5 execution runs in its own process, and anything the playbook started in the background is stopped when `playbook()` returns.

The following v5 playbook reads a secret and counts the Organization's sensors:

```python
from limacharlie.sdk.hive import Hive

def playbook(sdk, data):
  if not sdk:
    return {"error": "LC API key required"}

  # Read a secret from the secret Hive.
  my_secret = Hive(sdk, "secret").get("my-secret-name").data["secret"]

  # Organization.list_sensors() is a v5 generator yielding sensor dicts.
  sensors = [{"sid": s["sid"], "hostname": s.get("hostname")} for s in sdk.list_sensors()]

  return {
    "data": {
      "oid": sdk.oid,
      "sensor_count": len(sensors),
    }
  }
```

The examples below use SDK v4.

### Example playbook

The following is a sample playbook that sends a webhook to an external product with a secret stored in LimaCharlie, and it returns the data as the response from the playbook.

```python
import json
import urllib.request
import limacharlie

def playbook(sdk, data):
  # Get the secret we need from LimaCharlie.
  mySecret = limacharlie.Hive(sdk, "secret").get("my-secret-name").data["secret"]

  # Send the Webhook with the context passed to the playbook (data["data"]),
  # not the whole request, which also holds the credentials.
  request = urllib.request.Request("https://example.com/webhook", data=json.dumps(data.get("data") or {}).encode('utf-8'), headers={
    "Content-Type": "application/json",
    "Authorization": f"Bearer {mySecret}"
  }, method="POST")

  try:
    with urllib.request.urlopen(request) as response:
      response_body = response.read().decode('utf-8')
      # Parse the JSON response
      parsed_response = json.loads(response_body)
  except Exception as e:
    # Some error occured, let the caller/LC know.
    return {
      "error": str(e),
    }

  # Return the data to the caller/LC.
  return {
    "data": parsed_response,
  }
```

#### Example playbook with custom detection category

When a playbook generates a detection, you can customize the detection category name that appears in the UI by setting the `cat` field at the top level of the return dictionary. This is particularly useful when you want detections from different playbooks to have descriptive names instead of the generic "playbook-detection".

The following example reports sensors that have not been seen online in the last hour and creates a detection with a custom category name. It uses the sensors' online status; to alert when a sensor stops sending data, see [Alerting on sensors that stop sending data](../../../2-sensors-deployment/troubleshooting/non-responding-sensors.md).

```python
import time
from datetime import datetime, timezone

def playbook(sdk, data):
  if not sdk:
    return {"error": "LC API key required"}

  current_time = time.time()
  threshold = 3600  # 1 hour in seconds

  missing_sensors = []
  # Manager.sensors() is a v4 generator yielding Sensor objects.
  for sensor in sdk.sensors():
    info = sensor.getInfo()
    # "alive" is the last time the sensor was seen online, in UTC.
    last_seen = datetime.strptime(info["alive"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
    if (current_time - last_seen) > threshold:
      missing_sensors.append({
        "sid": sensor.sid,
        "hostname": info.get('hostname', 'unknown')
      })

  if missing_sensors:
    # Return a detection with a custom category name
    # The 'cat' field MUST be at the top level, not inside 'detection'
    return {
      "detection": {
        "summary": f"Found {len(missing_sensors)} sensors missing check-in",
        "missing_sensors": missing_sensors
      },
      "cat": "Server-Sensor-Missing-Check-In"
    }

  # No issues found
  return {
    "data": {"status": "all sensors checked in"}
  }
```

**Important:** The `cat` field must be placed at the **top level** of the return dictionary, alongside `detection`, not inside it. When this playbook creates a detection, it will appear in the Detections UI with the category name "Server-Sensor-Missing-Check-In" instead of the default "playbook-detection".

**Without `cat`:** Detection appears as "playbook-detection → ext_playbook"

**With `cat`:** Detection appears as "Server-Sensor-Missing-Check-In → ext_playbook"

### Execution environment

Playbooks contents are cached for short periods of time ( on the order of 10 seconds ) in the cloud.

Playbooks are instantiated on demand and the instance is reused for an undefined amount of time.

Playbook code only executes during the main call to the `playbook` function, background on-going running is not supported.

The execution environment is provisioned on a per-Organization basis, meaning all your playbooks may execute within the same container, but NEVER on a container used by another Organization.

Although you have access to the local environment, this environment is ephemeral and can be wiped at any moment in between executions so you should take care that your playbook is self contained and doesn't assume pre-existing conditions.

A single execution of a playbook is hard-limited to 10 minutes. However, a caller that waits for the result (the API, the CLI or the web application) waits at most 2 minutes, like for every [extension call](../../../6-developer-guide/extensions/runtime-contract.md#timeouts-and-retries). If the playbook is still running at that point, the caller gets a timeout error and the call is not retried. Keep playbooks whose result matters to such a caller under 2 minutes. A D&R rule does not wait for the result at all, so a playbook started by a rule has to report its own output, for example by generating a detection or by writing to the organization with the SDK.

The current execution environment is based on the default libraries provided by the `python:slim` Dockerhub official container plus the following packages:

- Python
  - `weasyprint`
  - `flask` (SDK v4 playbooks only)
  - `gunicorn` (SDK v4 playbooks only)
  - `limacharlie` (LimaCharlie SDK/CLI): v4 for SDK v4 playbooks, v5 for SDK v5 playbooks
  - `lcextension` (LimaCharlie Extension SDK, SDK v4 playbooks only)
  - `scikit-learn` (Python Machine Learning kit)
  - `jinja2`
  - `markdown`
  - `pillow`
- NodeJS
- AI
  - Claude Code (`claude`) CLI tool
  - Codex (`codex`) CLI tool
  - Gemini CLI (`gemini`) CLI tool

Custom packages and execution environment tweaks are not available in self-serve mode, but they *may* be available on demand, get in touch with us at <support@limacharlie.io>.

## Infrastructure as Code

Example:

```yaml
hives:
    playbook:
        my-playbook:
            data:
                python: |-
                    def playbook(sdk, data):
                        if not sdk:
                            return {"error": "LC API key required to list sensors"}
                        return {
                            "data": {
                                "sensors": [s.getInfo() for s in sdk.sensors()]
                            }
                        }
            usr_mtd:
                enabled: true
                expiry: 0
                tags: []
                comment: ""
```

To run a playbook on the Python SDK v5, add `sdk_version: "5"` to its data:

```yaml
hives:
    playbook:
        my-v5-playbook:
            data:
                sdk_version: "5"
                python: |-
                    def playbook(sdk, data):
                        if not sdk:
                            return {"error": "LC API key required to list sensors"}
                        return {
                            "data": {
                                "sensors": list(sdk.list_sensors())
                            }
                        }
            usr_mtd:
                enabled: true
                expiry: 0
                tags: []
                comment: ""
```

## Billing

Playbooks are billed per second of total execution time, with a minimum of 1 second per run, at [[price:playbook]] per hour of execution (the standard list price). The [Pricing API](../../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `playbook` product.
