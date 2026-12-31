# SentinelOne

This Adapter allows you to stream SentinelOne activities, threats, and alerts to LimaCharlie via SentinelOne API, and optionally the Unified Alert Management alerts of every SentinelOne product, including Singularity Identity (ITDR). It can optionally be scoped to specific SentinelOne sites/accounts (a single tenant of an MSP console) and pull the agent inventory so every endpoint in scope appears as an individual LimaCharlie sensor.

Use this adapter to ingest SentinelOne telemetry into LimaCharlie. To take actions in SentinelOne, such as isolating an endpoint or mitigating a threat, use the [SentinelOne extension](../../../5-integrations/extensions/third-party/sentinelone.md). For raw endpoint telemetry, see [Cloud Funnel](../bring-your-own-edr.md#sentinelone-raw-telemetry).

## Deployment Configurations

All adapters support the same `client_options`, which you should always specify if using the binary adapter or creating a webhook adapter. If you use any of the Adapter helpers in the web app, you will not need to specify these values.

- `client_options.identity.oid`: the LimaCharlie Organization ID (OID) this adapter is used with.
- `client_options.identity.installation_key`: the LimaCharlie Installation Key this adapter should use to identify with LimaCharlie.
- `client_options.platform`: the type of data ingested through this adapter, like `text`, `json`, `gcp`, `carbon_black`, etc.
- `client_options.sensor_seed_key`: an arbitrary name for this adapter which Sensor IDs (SID) are generated from, see below.

### Adapter-specific Options

Adapter Type: `sentinel_one`

- `domain` - your SentinelOne MGMT endpoint, `https://<your-instance>.sentinelone.net`
- `api_key` - SentinelOne API token
- `start_time` - optional start time to fetch past events.
- `site_ids` - optional comma-separated SentinelOne Site IDs. Every request is scoped to these sites (the standard `siteIds` filter), so an MSP/partner console token pulls in a **single tenant** instead of every site the token can see. Find a Site ID in the SentinelOne console under *Sentinels → Site Info*.
- `account_ids` - optional comma-separated SentinelOne Account IDs; like `site_ids` but at the account level.
- `collect_agents` - optional boolean. When `true`, the adapter also polls the agent (endpoint) inventory (`/web/api/v2.1/agents`) and ships one `agents` record per agent, re-shipping a record whenever the agent's details change. The first poll walks the full inventory, so the endpoints in scope appear in LimaCharlie as individual sensors right away — even before they produce any threat/alert/activity telemetry. Decommissioned agents are excluded. Off by default. The API token must be allowed to view Endpoints; like any permission problem on a polled endpoint, a `403` stops the adapter with a visible error rather than silently skipping the feed.
- `agents_poll_interval` - optional, how often the agent inventory is re-polled when `collect_agents` is on, as a Go duration in nanoseconds. Default 15 minutes.
- `time_between_requests` - optional, how long the adapter waits between polls, as a Go duration in nanoseconds (`60000000000` is 1 minute). For threats, alerts and activities the wait applies only after a poll that returned nothing, and a poll that returned data is followed by another one right away. Unified alerts wait between every poll. Default: 1 minute for adapters you run yourself, 10 minutes for cloud-hosted adapters. Cloud-hosted adapters accept any value from 1 minute up, and a smaller value is raised to 1 minute. A shorter interval brings alerts in sooner but uses more of your SentinelOne console's API rate limit. In a local YAML configuration file, write this and the other durations as strings such as `1m`: plain integers are rejected there. For example, in a cloud-hosted adapter's configuration:

  ```yaml
  time_between_requests: 60000000000
  ```

- `collect_unified_alerts` - optional boolean. When `true`, the adapter also collects alerts from SentinelOne Unified Alert Management (the console's unified Alerts inbox), including Singularity Identity (ITDR) alerts. See [Unified alerts and Identity (ITDR)](#unified-alerts-and-identity-itdr). Off by default.
- `unified_alerts_products` - optional comma-separated list of detection products to collect when `collect_unified_alerts` is on, for example `Identity`. Each value is matched exactly against the alert's `detectionSource.product`. If empty, alerts from every product are collected. Setting this without `collect_unified_alerts` is a configuration error.
- `unified_alerts_delay` - optional, how far behind the current time each unified alerts poll stops, as a Go duration in nanoseconds. Default 5 minutes. SentinelOne makes an alert searchable a short time after creating it, and this delay keeps the adapter from passing over alerts that are still being indexed. A lower value delivers alerts sooner but can miss some.
- `urls` - Advanced, CLI only: a comma-separated list of REST API paths to scrub. The `site_ids`/`account_ids` scoping applies to custom paths too, so every path listed here must accept the standard `siteIds`/`accountIds` filters when scoping is configured. If omitted, by default the adapter brings activities, alerts, and threats:

  ```text
  /web/api/v2.1/activities,
  /web/api/v2.1/cloud-detection/alerts,
  /web/api/v2.1/threats
  ```

### Endpoints as individual sensors

SentinelOne telemetry is multiplexed into one LimaCharlie sensor per SentinelOne agent: threats, alerts, activities and (with `collect_agents`) inventory records that carry the same agent id all collapse onto the same per-endpoint sensor, named after the endpoint's hostname. Combined with `site_ids`, this maps one tenant of a multi-tenant SentinelOne console into a LimaCharlie organization with one sensor per endpoint — the same MSP workflow as the [ThreatLocker adapter](threatlocker.md)'s Managed Organization ID scoping.

Agent inventory records arrive with the event type `s1_agent`; threats, alerts and activities arrive as `s1_threat`, `s1_alert` and `s1_activity`.

### Unified alerts and Identity (ITDR)

SentinelOne sends the alerts of all its products to Unified Alert Management (UAM), the unified Alerts inbox of the console. That covers Singularity Identity (ITDR), Cloud, STAR custom rules, third-party integrations and EDR. Several of these alert types never appear in the `threats` or `cloud-detection/alerts` REST endpoints, so the adapter's default feeds don't collect them.

With `collect_unified_alerts: true`, the adapter also polls UAM and ships **one event per alert** with the event type `unified_alerts`. The event is the alert as UAM returns it. It includes the alert's `id`, `name`, `severity`, `status`, `classification`, `confidenceLevel` and `detectionSource` (`product` and `vendor`), and its timestamps (`createdAt`, `detectedAt`, `updatedAt`). It also carries the affected `assets`, the `process` details for endpoint alerts, and the `detectionTime` context, which holds `targetUser` and `attacker` for Identity alerts. The event timestamp is the alert's `detectedAt`. Write D&R rules or point AI agents at the `unified_alerts` event type, for example matching `detectionSource/product` is `Identity`.

These events land on the adapter's own sensor rather than on per-endpoint sensors, because many unified alerts, such as Identity alerts about users and Active Directory, have no endpoint.

How collection works:

- The adapter polls every `time_between_requests` (see the default above). Each poll asks for the alerts created since the previous poll, up to `unified_alerts_delay` before the current time.
  - Consecutive polls don't overlap, so each alert is shipped once.
  - When an API call keeps failing, the same poll is retried on the next interval. Nothing is skipped.
  - The first poll starts at `start_time` when it is set, like the other feeds.
- `site_ids` and `account_ids` scope unified alerts too. When both are set, unified alerts are scoped to the sites.
- Only new alerts are shipped. A later status or verdict change on an alert is not shipped again.
- SentinelOne hides alerts with the **Informational** confidence level from its alerts API unless they are asked for explicitly. The adapter doesn't collect them.

To collect only Singularity Identity alerts, set `unified_alerts_products: Identity`. To find the product names your console uses, collect without the filter first and look at the `detectionSource/product` values of the events you receive.

**Required permissions.** Unified Alerts uses its own role permissions in SentinelOne. The service user that owns the API token needs the **View** permission under **Unified Alerts** for each alert type you want to collect, for example **Identity Alerts: View**. These are separate from the Threats and Alerts permissions the REST feeds use. Without them, the alerts API rejects the request and the adapter stops with a visible error.

Example configuration that keeps the default feeds and adds Identity alerts for one site:

```yaml
sensor_type: sentinel_one
sentinel_one:
  domain: https://<your-instance>.sentinelone.net
  api_key: hive://secret/sentinelone-api-key
  site_ids: "<site-id>"
  collect_unified_alerts: true
  unified_alerts_products: Identity
  client_options:
    identity:
      oid: <your-oid>
      installation_key: <your-installation-key>
    platform: sentinel_one
    sensor_seed_key: sentinelone
    hostname: sentinelone
```

## Deployment Examples

### Web App

On the Sensors page, Add Sensor, and choose SentinelOne sensor type. Fill out the parameters, and complete the cloud installation.

![image.png](../../../assets/images/image(301).png)

### On-prem deployment

Follow docs [Adapter Deployment](../deployment.md), download the binaries for your platform, and run the adapter:

```bash
./lc_adapter sentinel_one client_options.identity.installation_key=714e1fa5-aaaa-aaaa-aaaa-aaaaaaaaaaaa client_options.identity.oid=aaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa client_options.platform=sentinel_one client_options.hostname=s1 client_options.sensor_seed_key=s1 'domain=https://datacenter.sentinelone.net' "api_key=$S1_API_KEY"
```
