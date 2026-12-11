# FAQ - Billing

This page contains frequently asked questions about billing within LimaCharlie.

Pricing Details

Please note that our pricing is transparent, and is available via our [Pricing webpage](https://limacharlie.io/pricing).

## How Can I Change My Quota/Upgrade to the Paid Tier?

When you sign up, new organizations start on the free tier: two sensors each, with all add-ons and additional services free. Separately, by default a user can create an organization only while they are a direct member of fewer than two. That limit belongs to the user, not to the tier, and support raises it on request. See [Organization limit](../../7-administration/org-lifecycle.md#organization-limit).

To upgrade to the paid tier, open the Organization you want to upgrade and go to **Billing > Billing & Usage**:

1. On the **Start paying for LimaCharlie** card, choose **Protect endpoints** and enter how many endpoints you want to cover. If you only ingest logs or connect a cloud service, choose that option instead.
2. Select **Start paid plan**. The button shows the monthly price. If the Organization has no payment method yet, the app asks for a credit card and then applies the change.

An Organization that is already on a paid plan changes its quota in the **Sensor Quota** section of the same page: enter the new number under **Endpoints to cover** and select **Update Quota**. Quota is the number of sensors that can be connected at the same time.

There are no licenses to assign, and the two free sensors are not added on top of a paid quota: for 50 endpoints, set the quota to 50. See [Upgrade to a Paid Plan](../../7-administration/billing/upgrade.md) for pricing, what you pay and when, and how the quota works.

![billing 1](../../assets/images/billing-1.png)

## What is the Cost of Deploying Payloads via LimaCharlie?

Payload pricing is provided via our [pricing page](https://limacharlie.io/pricing) and the [Pricing API](../../7-administration/billing/pricing-api.md). For example, assume deploying Payloads via LimaCharlie costs [[price:payloads]] per 1 GB of data sent (the standard list price). A 1GB payload sent to 10 endpoints is 10 GB sent, billed at [[price:payloads]] per GB.

This only impacts organizations that leverage Payloads functionality, as well as Atomic Red Team and Dumper services (they are running as Payloads in LC).

To understand the impact on your organization, check the **Metered Usage** section of the **Billing** page. You will notice the new **Payload Data Sent** metric along with the size of payloads deployed and price.

![billing 2](../../assets/images/billing-2.png)

## What is Usage-Based Billing?

Along with our predictable per endpoint pricing model, LimaCharlie offers a pure usage-based billing model for our Endpoint Detection & Response (EDR) capability. Pricing within this model is calculated solely on the time the Sensor is connected, events processed, and events stored: at list price, [[price:usage_sensor_time]] per sensor per 30 days connected, [[price:usage_events_processed]] per [[unit:usage_events_processed]] processed and [[price:usage_events_retained]] per [[unit:usage_events_retained]] retained. See [billing options](../../7-administration/billing/options.md) for more detail.

We acknowledge that some might not need the entirety of available components all the time, and might benefit from having access to an Endpoint Agent on an ad-hoc basis. This approach enables the following:

1. Incident responders will now be able to offer pre-deployments to their customers at almost zero cost. That is, they can deploy across an organization's entire fleet and lay dormant in [sleeper mode](../../2-sensors-deployment/endpoint-agent/sleeper.md). With agents deployed ahead of an incident, responders can offer competitive SLA's.
2. Product developers can take advantage of usage-based billing to leverage narrow bands of functionality at a low cost. This means getting the functionality they need without building it from the ground up or paying for a full EDR deployment.

## For Lc Adapters Billed on Usage, What Does "Block of Data" Mean & How Will It Impact the Price I Pay?

Some LimaCharlie Adapters are billed based on usage. Updated pricing details can be found on our [pricing page](https://limacharlie.io/pricing).

For example, the standard price is [[price:telemetry]] per block of data of 1 GB (on the organizational level; the [Pricing API](../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `telemetry` product). This means that 10 adapters with less than 1 GB (total) in the same organization are one block, [[price:telemetry]] in total, for that month.

## How Do I Determine How Much I Need to Pay for an Org If It Was in Usage-Based Billing Mode?

If the organization you are trying to assess has [telemetry retention](https://app.limacharlie.io/add-ons/detail/insight) enabled, you could use the stats API to see the number of events retained:

`https://api.limacharlie.io/v1/usage/OID`
 or
`https://api.limacharlie.io/static/swagger/#/Organizations/getOrgUsageStats`

You will want to check the `sensor_events` and `sensor_retained` values.

## How Is the Price of Sensors & Add-Ons Calculated in LimaCharlie?

There are two categories of Sensors: sensors billed on Quota set by the user (vSensor basis) and sensors billed on usage basis.

### vSensors

LimaCharlie has the concept of a vSensor. A vSensor is a virtual sensor used for the purpose of setting up quota and billing of Endpoint Agents. A vSensor costs [[price:edr]] per month at list price (the [Pricing API](../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `edr` product), and includes a year of full telemetry storage by default. Keeping data past 12 months is billed separately; see [Extended data retention](../../7-administration/extended-retention.md).

Our transparent pricing and quota-based approach allows you to easily mix and match deployments, while staying within a certain price point.

If you set the quota to 100 vSensors, you can have concurrently:

- 50 Windows Sensors + 50 Linux Sensors, OR
- 20 Windows Sensors + 30 Linux Sensors + 50 macOS Sensors, OR
- 100 macOS Sensors
- Or any other combination as long as the total number of sensors does not exceed the quota of 100 vSensors.

### Sensors Over Quota

If the quota is maxed out when a sensor attempts to come online, the sensor will be given a message to go away for a period of time and then they can check again. A `sensor_over_quota` event will be emitted in the deployments stream as well enabling users to set up alerts and be notified about this happening. The amount of time sensors are told to go away for increases if they connect again and the organization is still over quota.

## How Do I Check My Sensor Quota Usage?

Two REST API endpoints report sensor counts for an organization, and they answer different questions:

- `GET https://api.limacharlie.io/v1/online/{oid}` returns the number of sensors currently online.
- `GET https://api.limacharlie.io/v1/quota_usage/{oid}` returns the **enforced** quota usage: the weighted vSensor count the platform compares against your sensor quota when deciding whether a sensor may come online.

Both endpoints require the `sensor.list` permission on the organization.

When sizing your sensor quota, use `/quota_usage`. Sensor categories are weighted differently for quota purposes — some consume a fraction of a vSensor each — and some categories that count toward enforcement are not included in the online count. As a result, `/quota_usage` can read higher than `/online`, and a quota sized off the online count alone can sit below the enforced usage and trigger `sensor_over_quota` events.

A `/quota_usage` response contains the enforced usage, the currently configured quota, and a per-category breakdown:

```json
{
  "usage": 53,
  "quota": 100,
  "breakdown": {
    "windows": { "count": 50, "weight": 1.0, "quota": 50.0 },
    "chromium": { "count": 30, "weight": 0.1, "quota": 3.0 }
  }
}
```

- `usage`: the enforced weighted vSensor count, truncated to an integer the same way enforcement truncates it. This is the value to compare against your configured quota.
- `quota`: the sensor quota currently configured for the organization. This field is best-effort and may be absent.
- `breakdown`: one entry per sensor category currently holding sensors, keyed by the platform or architecture name (for example `windows` or `chromium`) or by the sensor mode. Each entry reports `count`, the raw number of sensors in that category, `weight`, the vSensor cost of each sensor in that category, and `quota`, their weighted contribution to the usage total. Contributions are kept as floats so they sum to the pre-truncation total.

## When Will My Credit Card Be Charged?

Quota-based items are charged a month ahead, while usage items are billed the month following, similar to most cellphone invoices (or hosting).

## How Do I Change My Billing Credit Card?

If you are using a credit card for payment and wish to change your address or card details, navigate to **Billing > Billing & Usage** within the web UI. From there, select **Change Payment Details** to update the appropriate details.

In LimaCharlie, an Organization represents a tenant within the Agentic SecOps Workspace, providing a self-contained environment to manage security data, configurations, and assets independently. Each Organization has its own sensors, detection rules, data sources, and outputs, offering complete control over security operations. This structure enables flexible, multi-tenant setups, ideal for managed security providers or enterprises managing multiple departments or clients.

Endpoint Detection & Response

Similar to agents, Sensors send telemetry to the LimaCharlie platform in the form of EDR telemetry or forwarded logs. Sensors are offered as a scalable, serverless solution for securely connecting endpoints of an organization to the cloud.

Endpoint Agents are lightweight software agents deployed directly on endpoints like workstations and servers. These sensors collect real-time data related to system activity, network traffic, file changes, process behavior, and much more.
