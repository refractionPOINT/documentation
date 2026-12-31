# Upgrade to a Paid Plan

To cover more than two endpoints in an organization, start a paid plan from the web app, under **Billing > Billing & Usage**. You do this yourself, with a credit card. It takes a few minutes and applies right away.

LimaCharlie has no licenses or seats to buy and assign. The **sensor quota** is the only number you set: it is how many sensors can be connected at the same time.

At standard list pricing, endpoint coverage costs **[[price:edr]] per endpoint per month**, with one year of telemetry storage. Logs and other telemetry sources cost [[price:telemetry]] per GB ingested. Volume pricing is on the [pricing page](https://limacharlie.io/pricing), the [Pricing API](pricing-api.md) returns the prices that apply to you, and the Billing & Usage page shows the monthly total for your organization before you confirm.

## Before You Start

- You need the `billing.ctrl` permission on the organization. See [Permissions](../../8-reference/permissions.md).
- Have a credit card ready. To pay by invoice or ACH, or to pay for several organizations on one bill, see [Billing Options](options.md).

## Start a Paid Plan

An organization on the free tier opens **Billing & Usage** on a card titled **Start paying for LimaCharlie**.

1. Open the organization and go to **Billing > Billing & Usage**.
2. Under **What do you need?**, choose one:
    - **Protect endpoints**: enter the number of endpoints you want to cover under **How many endpoints?**
    - **Only ingest logs or connect a cloud service**: no number is needed. The organization moves to the smallest paid quota, 3 sensors, which removes the free-tier ingestion cap.
3. Select **Start paid plan**. The button shows the monthly price.
4. If the organization has no payment method yet, the app asks you to add one. Enter the billing address and the card and select **Save Card**. Your change is applied right after.
5. Confirm. The confirmation states the monthly cost.

The new quota applies immediately. Deploy sensors with any [installation key](../../2-sensors-deployment/installation-keys.md); there is nothing else to activate.

## Change the Quota on a Paid Plan

An organization that is already paying has a **Sensor Quota** section on the same page instead of the card.

1. Open the organization and go to **Billing > Billing & Usage**.
2. Under **Endpoints to cover**, enter the new number. The page shows the price per endpoint and the monthly total.
3. Select **Update Quota** and confirm.

## How the Sensor Quota Works

### How many sensors should I set?

Set the total number of endpoints you want connected at the same time. For 50 endpoints, set the quota to 50.

### Are the two free sensors still free after I upgrade?

No. An organization is on the free tier while its quota is 2 or less. Once the quota is 3 or more, every sensor in the quota is billed, including the first two. The two free sensors are not added on top of a paid quota, so for 50 endpoints you set 50, not 48.

The smallest paid quota is 3.

### Do I need to assign licenses to endpoints?

No. The quota counts sensors that are connected at the same time, and any sensor can use any slot. When a sensor goes offline its slot is free for another one. This suits cloud workloads that are created and destroyed often: only the number running at once matters.

### What happens when the quota is full?

A sensor that tries to connect while the quota is full is told to wait and try again later. The wait grows each time it retries while the organization is still over quota. Nothing is uninstalled. The platform emits a [`sensor_over_quota`](../../8-reference/platform-events.md) event each time, which you can alert on. Raise the quota and the waiting sensors connect on their next attempt, which can take a while if they have been waiting for some time.

### Which sensors count toward the quota?

- Endpoint agents on Windows, macOS and Linux count as one sensor each.
- Some sensor types count as a fraction of a sensor. See [How Do I Check My Sensor Quota Usage?](../../8-reference/faq/billing.md#how-do-i-check-my-sensor-quota-usage) for the weights.
- Adapters and other sources that are billed on usage do not use the quota.
- Sensors created by extensions, tagged `lc:system`, do not count.

The **Sensors** page shows the split, for example "3 billed on usage, 2 billed on quota".

### Can I change the quota later?

Yes, at any time, up or down. Changes are prorated to the second, so you pay only for the time each quota was in effect. Setting the quota back to 2 or less returns the organization to the free tier.

## What You Pay and When

- **Sensor quota is paid a month ahead.** The billing cycle starts when the organization leaves the free tier.
- **Usage is billed the month after.** On the free tier there is no charge for add-ons or usage. On a paid plan, usage-based services you use, and add-ons that carry a price, appear on the invoice. The **Activity** section of the Billing & Usage page lists every line item on the upcoming invoice.
- **Invoices go to the user who created the organization.** [Billing Options](options.md) explains how to send them to a central address.
- **Example:** a quota of 50 at list price is billed as 50 × [[price:edr]] per month.

Email Security and Cloud Security have their own prices and free allowances. See [Email Security and Code Security billing](security-products.md).

## Telemetry Storage

The per-endpoint price is the sensor plus one year of telemetry retention and search. The Billing & Usage page shows the two parts under **Price per endpoint**, and the [Pricing API](pricing-api.md) lists them as components of the `edr` product.

To keep telemetry longer than one year, see [Extended Data Retention](../extended-retention.md).

## Use the CLI

Check what the quota is and how much of it is in use:

```bash
limacharlie org quota-usage --oid <oid>
```

Change the quota:

```bash
limacharlie org quota --quota 50 --oid <oid>
```

Payment details are managed in the web app. The CLI changes the quota but cannot add a card.

## See Also

- [Billing Options](options.md): per-organization billing and unified billing
- [FAQ - Billing](../../8-reference/faq/billing.md)
- [FAQ - Invoices](../../8-reference/faq/invoices.md)
- [Sleeper Mode](../../2-sensors-deployment/endpoint-agent/sleeper.md): pre-deploy sensors at almost no cost
