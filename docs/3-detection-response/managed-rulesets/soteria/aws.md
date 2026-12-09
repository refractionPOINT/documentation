# Soteria AWS Rules

Soteria's AWS ruleset provides coverage across multiple AWS telemetry streams, including:

- [AWS CloudTrail](https://aws.amazon.com/cloudtrail/)
- [AWS GuardDuty](https://aws.amazon.com/guardduty/)

## Data Access

Please note that Soteria won't get access to your data, and you won't be able to see or edit their rules - LimaCharlie acts as a broker between the two parties.

To leverage detection logic provided by the ruleset:

1. Subscribe your tenant to the Soteria AWS [ruleset extension](https://app.limacharlie.io/add-ons/extension-detail/soteria-rules-aws).
2. Subscribe your tenant to [tor](../../../5-integrations/extensions/limacharlie/lookup-manager.md) lookup (provided at no cost).
3. Configure [AWS CloudTrail](../../../2-sensors-deployment/adapters/types/aws-cloudtrail.md) and [AWS GuardDuty](../../../2-sensors-deployment/adapters/types/aws-guardduty.md) adapters to start collecting AWS audit logs.

## Enabling Soteria's AWS Rules

Soteria's AWS rules can be activated via two means.

### Activating via the Web UI

To enable Soteria's AWS ruleset, navigate to the **Extensions** section of the **Add-On Marketplace** and search for Soteria. You can also directly select `soteria-rules-aws`.

![soteria aws 1](../../../assets/images/soteria-aws-1.png)

#### Please note: Pricing may reflect when the screenshot was taken, not the actual pricing

The Soteria AWS rules cost [[price:soteria_aws_rules]] per organization per month, however many AWS accounts send events. That is the standard list price; the [Pricing API](../../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `soteria_aws_rules` product.

Under the Organization dropdown, select a tenant (organization) you want to subscribe to **soteria-rules-aws** and click **Subscribe**.

![soteria aws 2](../../../assets/images/soteria-aws-2.png)

You can also manage add-ons from the **Subscriptions** menu under **Billing**.

![soteria aws 3](../../../assets/images/soteria-aws-3.png)

### Infrastructure as Code

Alternatively, to manage tenants and LimaCharlie functionality at scale, you can leverage our Infrastructure as Code functionality.

In LimaCharlie, an Organization represents a tenant within the Agentic SecOps Workspace, providing a self-contained environment to manage security data, configurations, and assets independently. Each Organization has its own sensors, detection rules, data sources, and outputs, offering complete control over security operations. This structure enables flexible, multi-tenant setups, ideal for managed security providers or enterprises managing multiple departments or clients.
