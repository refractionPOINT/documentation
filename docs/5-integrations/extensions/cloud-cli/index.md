# Cloud CLI

The Cloud CLI extension runs cloud-provider CLIs (AWS, Azure, GCP, Okta, etc.) as D&R response actions. Use it to take action *in* a cloud service when a LimaCharlie detection fires — for example, disable an Okta user, isolate an EC2 instance, or revoke a GitHub token directly from a rule.

It uses each platform's native CLI under the hood, so most of what the CLI can do is available as an automated response. The exception is Okta, which supports a fixed set of [user commands](okta.md#available-commands).

Some limits apply to every platform:

- Authentication, token-export and debug commands are refused.
- A command can have up to 50 arguments. When you pass it as a single `command_line` string, the string can be up to 10 KB.

## When to use Cloud CLI vs API Integrations

- **Cloud CLI** — *write* actions into an external service (run a command, change state).
- **[API Integrations](../../api-integrations/index.md)** — *read* from an external service for enrichment (look up reputation, geolocation, etc.).

Most setups end up using both: API integrations enrich detections with context, Cloud CLI acts on them.

## Supported Platforms

- [1Password](1password.md)
- [AWS](aws.md)
- [Azure](azure.md)
- [DigitalOcean](digitalocean.md)
- [GitHub](github.md)
- [Google Cloud](google-cloud.md)
- [Microsoft 365](microsoft365.md)
- [Okta](okta.md)
- [SDM](sdm.md)
- [Sublime](sublime.md)
- [Tailscale](tailscale.md)
- [Vultr](vultr.md)

## Request

The extension has one action, `run`:

| Parameter | Type | Required | Description |
|---|---|---|---|
| `tool` | string | yes | The CLI to run: `op`, `aws`, `az`, `doctl`, `gh`, `gcloud`, `m365`, `okta`, `sdm`, `sublime`, `tailscale` or `vultr-cli` |
| `credentials` | string | yes | The credentials for that CLI, in the format given on its page. Use a [secret](../../../7-administration/config-hive/secrets.md), such as `hive://secret/aws-response`. |
| `command_line` | string | one of the two | The command as one string, split into arguments as a shell would |
| `command_tokens` | list of strings | one of the two | The command as a list of arguments. Used if both are sent. |

In a D&R rule, prefer `command_tokens` when an argument comes from the event. Each value then stays one argument, even if it contains spaces or quotes.

You can also run a command from the API or the CLI, for example to test it before you put it in a rule:

=== "REST API"

    ```bash
    curl -s -X POST \
      "https://api.limacharlie.io/v1/extension/request/ext-cloud-cli" \
      -H "Authorization: Bearer $LC_JWT" \
      -d oid="YOUR_OID" \
      -d action="run" \
      --data-urlencode 'data={
        "tool": "aws",
        "command_tokens": ["ec2", "describe-instances", "--region", "us-east-1"],
        "credentials": "hive://secret/aws-response"
      }'
    ```

=== "CLI"

    ```bash
    limacharlie extension request --name ext-cloud-cli --action run \
      --data '{
        "tool": "aws",
        "command_tokens": ["ec2", "describe-instances", "--region", "us-east-1"],
        "credentials": "hive://secret/aws-response"
      }'
    ```

## Response

The `data` of the reply has the exit status and the output of the command. The output is in one of three fields, depending on what the command printed:

| Field | Type | Description |
|---|---|---|
| `status_code` | integer | Exit status of the command, `0` in a successful reply |
| `output_dict` | object | The output, when it is one JSON object |
| `output_list` | list of objects | The output, when it is a JSON list of objects or several JSON objects in a row |
| `output_string` | string | The output as text, when it is anything else |

When the command fails, the request fails too. The error has the exit status and what the command printed, up to the last 64 KB.

Each run also sends a `run` event to the `ext-cloud-cli` sensor. It has the command (`event/request`, without the credentials), who ran it (`event/by`) and, when the command failed, the `event/error`. It does not have the output of a successful command. To use the output in an automation, call the extension from a [playbook](../limacharlie/playbook.md).

## See Also

- [Extensions Overview](../index.md)
- [Using Extensions](../using-extensions.md)
- [API Integrations](../../api-integrations/index.md)
