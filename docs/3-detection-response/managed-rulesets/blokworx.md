# BLOKWORX Remote Access Rules

This managed ruleset detects remote access software on Windows and macOS endpoints. Attackers often install a legitimate remote access tool to keep control of a machine, because it looks like normal IT activity.

BLOKWORX writes and maintains the rules. Your organization gets them, and their updates, by subscribing to an extension.

## Requirements

- [Endpoint agents](../../2-sensors-deployment/index.md) on Windows or macOS.
- [CODE_IDENTITY](../../8-reference/edr-events.md#code_identity) events collected from them. The rules match on these events.

## Enabling the Rules

Open the [extension page](https://app.limacharlie.io/add-ons/extension-detail/ext-blokworx-rules), select your organization and click **Subscribe**. Or use the CLI:

```bash
limacharlie --oid YOUR_OID extension subscribe --name ext-blokworx-rules
```

The rules cost [[price:blokworx_remote_access_rules]] per endpoint per month. That is the standard list price; the [Pricing API](../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `blokworx_remote_access_rules` product.

The rules are installed when you subscribe and updated every 12 hours. Unsubscribing removes them. You can't see or edit their content.

## Allowing the Tools You Use

The rules can't know which remote access tool your IT team uses, so expect detections for it at first.

1. Subscribe and let the rules run for a few days.
2. Review the detections. Separate the tools you use from the ones you don't recognize.
3. For each tool you use, find something that identifies your own installation. The product name is not enough, because an attacker can install the same product. For ScreenConnect, for example, the file path contains an ID that is specific to your instance.
4. Write a [false positive rule](../false-positives.md) that matches on that value.

This example hides the detections for one ScreenConnect instance. Replace the ID with yours:

```yaml
op: contains
path: detect/event/FILE_PATH
value: ScreenConnect Client (0123456789abcdef)
```

Investigate every tool that is left.

## Configuration

Both settings are optional. Set them on the extension's page in the web app, or in the `ext-blokworx-rules` record of the [`extension_config` hive](../../5-integrations/extensions/using-extensions.md).

| Setting | Description |
|---------|-------------|
| `disable_by_default` | When `true`, new rules are installed disabled, so you can review and enable them yourself. An update never changes whether an installed rule is enabled, and keeps its comment, expiry and the tags you added. |
| `global_suppression_time` | Limits repeated detections from the same rule. A duration such as `30m` or `1h`, from 1 second to 24 hours. |

## See Also

- [False Positive Rules](../false-positives.md)
- [Soteria EDR Rules](soteria/edr.md)
