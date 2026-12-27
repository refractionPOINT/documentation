# Soteria Google Workspace Rules

This managed ruleset detects suspicious activity in Google Workspace audit logs. SoteriaSec writes and maintains the rules. Your organization gets them, and their updates, by subscribing to an extension.

The rules look for:

- Unusual use of OAuth tokens
- Suspicious changes to user settings
- Unusual user logins
- Anomalies in admin console logins

They don't cover Google Drive activity or detailed Gmail activity. They are tuned to find malicious activity, not to check compliance.

!!! note "Data access"
    SoteriaSec doesn't get access to your data, and you can't see or edit the content of the rules.

## Requirements

Google Workspace audit logs must reach your organization. See [Google Workspace](../../../2-sensors-deployment/adapters/types/google-workspace.md) to set that up. Use [Google Cloud Pub/Sub](../../../2-sensors-deployment/adapters/types/google-cloud-pubsub.md) rather than Google Cloud Storage: logs written to a storage bucket can arrive late, and so do the detections.

## Enabling the Rules

Open the [extension page](https://app.limacharlie.io/add-ons/extension-detail/ext-soteriasec-rules-googleworkspace), select your organization and click **Subscribe**. Or use the CLI:

```bash
limacharlie --oid YOUR_OID extension subscribe --name ext-soteriasec-rules-googleworkspace
```

The rules cost [[price:soteriasec_google_workspace_rules]] per organization per month. That is the standard list price; the [Pricing API](../../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `soteriasec_google_workspace_rules` product.

The rules are installed when you subscribe and updated every 12 hours. Unsubscribing removes them.

## Configuration

Both settings are optional. Set them on the extension's page in the web app, or in the `ext-soteriasec-rules-googleworkspace` record of the [`extension_config` hive](../../../5-integrations/extensions/using-extensions.md).

| Setting | Description |
|---------|-------------|
| `disable_by_default` | When `true`, new rules are installed disabled, so you can review and enable them yourself. An update never changes whether an installed rule is enabled, and keeps its comment, expiry and the tags you added. |
| `global_suppression_time` | Limits repeated detections from the same rule. A duration such as `30m` or `1h`, from 1 second to 24 hours. |

## Tuning

Use [false positive rules](../../false-positives.md) to hide detections that are normal in your organization, such as logins from a known automation account.

## See Also

- [Soteria M365 Rules](m365.md)
- [Soteria AWS Rules](aws.md)
- [Soteria EDR Rules](edr.md)
