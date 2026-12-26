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

## See Also

- [Extensions Overview](../index.md)
- [Using Extensions](../using-extensions.md)
- [API Integrations](../../api-integrations/index.md)
