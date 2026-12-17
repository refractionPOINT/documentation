---
description: How to bring CrowdStrike Falcon, SentinelOne and Microsoft Defender data into LimaCharlie without replacing the agents, with one organization per client for MSSPs.
---

# Use LimaCharlie With an Existing EDR

You can keep CrowdStrike Falcon, SentinelOne or Microsoft Defender on your endpoints and still run detection, search and alerting in LimaCharlie. [Adapters](index.md) bring in the data cloud-to-cloud. You don't replace the EDR agent or install anything on the endpoints.

This suits an MSSP whose clients already pay for different EDRs: each client becomes its own LimaCharlie organization, and the same rules can run across all of them.

```mermaid
flowchart LR
    subgraph A["Client A"]
        CS["CrowdStrike Falcon"]
    end
    subgraph B["Client B"]
        S1["SentinelOne"]
    end
    subgraph C["Client C"]
        MD["Microsoft Defender"]
    end
    CS -->|adapter| OA["Organization A"]
    S1 -->|adapter| OB["Organization B"]
    MD -->|adapter| OC["Organization C"]
    RULES["Your shared detection rules"] --> OA & OB & OC
    OA & OB & OC --> TEAM["Your SOC:<br/>search, Cases, Outputs"]
```

## Choose alerts or raw telemetry

Each EDR offers two kinds of data. Decide which you need first, because they use different connections.

- **Alerts** are what the EDR already decided was suspicious. They are low volume and quick to connect. Choose them to triage every client's alerts in one place.
- **Raw telemetry** is the underlying activity: processes, network connections, file changes. Choose it to write your own detections and to hunt. It is much higher volume, and the vendor may require an extra license or export feature.

| EDR | Alerts | Raw telemetry |
| --- | --- | --- |
| CrowdStrike Falcon | [Event Streams](#crowdstrike-falcon) | [Falcon Data Replicator (FDR)](#crowdstrike-raw-telemetry) |
| SentinelOne | [Management API](#sentinelone) | [Cloud Funnel, through an S3 bucket](#sentinelone-raw-telemetry) |
| Microsoft Defender | [Microsoft Graph](#microsoft-defender) | [Streaming API, through an Azure Event Hub](#defender-raw-telemetry) |

### What raw telemetry looks like in LimaCharlie

Process starts and network connections from all three raw feeds are converted to the same event types the LimaCharlie sensor uses, such as `NEW_PROCESS` and `NETWORK_CONNECTIONS`. Each endpoint in the feed appears as its own sensor. One rule can therefore cover clients on different EDRs:

```yaml
detect:
  event: NEW_PROCESS
  op: contains
  path: event/COMMAND_LINE
  value: vssadmin delete shadows
  case sensitive: false
respond:
  - action: report
    name: Shadow copies deleted
```

Fields that have no LimaCharlie equivalent stay in the event. For CrowdStrike and Defender, the vendor's full record is under `event/original`. The three vendors don't record exactly the same fields, so test a rule against each feed before you rely on it.

Rules that check the operating system with `is windows` don't match these sensors, because their platform is the EDR, for example `crowdstrike`.

## Before you start

For each client:

1. Create a LimaCharlie [organization](../../7-administration/org-lifecycle.md). Keeping clients in separate organizations keeps their data, rules and access separate.
2. Create an [installation key](../installation-keys.md) for the adapter. In the examples below, `installation_key` is the key's `iid`, not the full key.
3. Store the EDR credentials in [Secrets Manager](../../7-administration/config-hive/secrets.md) and refer to them as `hive://secret/<name>`.

Save each configuration below to a file, then create the adapter in that client's organization:

```bash
limacharlie cloud-adapter set --key <name> --input-file <file> --enabled
```

You can also add an adapter in the web app from the Sensors page with **Add Sensor**.

## CrowdStrike Falcon

Event Streams delivers [detections, audit events and platform notifications](https://developer.crowdstrike.com/accomplish/stream-and-analyze-data/). It doesn't carry raw endpoint telemetry.

1. In the client's Falcon console, create an API client with the **Event streams: Read** scope.
2. Create the adapter:

    ```yaml
    sensor_type: falconcloud
    falconcloud:
      client_id: <falcon-api-client-id>
      client_secret: hive://secret/falcon-client-secret
      client_options:
        identity:
          oid: <client-oid>
          installation_key: <installation-key-iid>
        platform: falconcloud
        sensor_seed_key: crowdstrike-falcon
        hostname: crowdstrike-falcon
    ```

Enter the client ID itself. Only the client secret can be a `hive://secret/` reference here.

All events arrive on one sensor that represents the Falcon tenant. Run only one adapter per API client, and read [Resume behavior](types/crowdstrike.md#resume-behavior) before relying on it, because events created while the adapter is down are dropped by default.

### Raw telemetry: Falcon Data Replicator {#crowdstrike-raw-telemetry}

[Falcon Data Replicator](https://github.com/CrowdStrike/FDR) (FDR) publishes telemetry files to an S3 bucket that CrowdStrike runs, and announces each batch on an SQS queue. The `sqs-files` adapter reads that queue directly.

1. In the client's Falcon console, get the FDR credentials: the AWS key, the AWS secret, the SQS queue URL and its region.
2. Create the adapter:

    ```yaml
    sensor_type: sqs-files
    sqs-files:
      access_key: hive://secret/fdr-access-key
      secret_key: hive://secret/fdr-secret-key
      queue_url: <fdr-sqs-queue-url>
      region: <queue-region>
      client_options:
        identity:
          oid: <client-oid>
          installation_key: <installation-key-iid>
        platform: crowdstrike
        sensor_seed_key: crowdstrike-fdr
        hostname: crowdstrike-fdr
    ```

Set `platform` to `crowdstrike` here, not `falconcloud`. It selects the FDR parser.

The adapter removes messages from the queue as it processes them. If another tool already reads the client's FDR queue, the two will each get only part of the data.

## SentinelOne

The SentinelOne adapter collects threats, alerts and activities. One SentinelOne console often holds many clients, so limit each adapter to one client's site.

1. In SentinelOne, create an API token for a service user.
2. Find the client's Site ID under **Sentinels > Site Info**.
3. Create the adapter:

    ```yaml
    sensor_type: sentinel_one
    sentinel_one:
      domain: https://<your-instance>.sentinelone.net
      api_key: hive://secret/sentinelone-api-key
      site_ids: "<client-site-id>"
      collect_agents: true
      client_options:
        identity:
          oid: <client-oid>
          installation_key: <installation-key-iid>
        platform: sentinel_one
        sensor_seed_key: sentinelone
        hostname: sentinelone
    ```

!!! warning "Set the site on every client's adapter"
    Without `site_ids` or `account_ids`, the adapter collects from every site the token can see, which would put other clients' data in this organization.

With `collect_agents` on, every endpoint in the site appears as a sensor, even before it has an alert. To add alerts from other SentinelOne products, such as Singularity Identity, see [Unified alerts and Identity](types/sentinelone.md#unified-alerts-and-identity-itdr).

### Raw telemetry: Cloud Funnel {#sentinelone-raw-telemetry}

SentinelOne Cloud Funnel exports endpoint telemetry to an S3 bucket you own.

1. Turn on Cloud Funnel for the client in SentinelOne and point it at an S3 bucket used only for that client.
2. Create an [S3 adapter](types/s3.md):

    ```yaml
    sensor_type: s3
    s3:
      bucket_name: <client-cloud-funnel-bucket>
      access_key: hive://secret/cloud-funnel-access-key
      secret_key: hive://secret/cloud-funnel-secret-key
      client_options:
        identity:
          oid: <client-oid>
          installation_key: <installation-key-iid>
        platform: sentinel_one
        sensor_seed_key: sentinelone-cloud-funnel
        hostname: sentinelone-cloud-funnel
    ```

!!! warning "The S3 adapter deletes files after reading them"
    If you want to keep the Cloud Funnel files, copy them to a second bucket and point the adapter at the copy.

## Microsoft Defender

The Defender adapter collects security alerts from Microsoft Graph, covering Defender for Endpoint, Office 365, Identity and Cloud Apps.

1. In the client's Entra ID tenant, register an application with the `SecurityAlert.Read.All` permission.
2. Create the adapter:

    ```yaml
    sensor_type: defender
    defender:
      tenant_id: hive://secret/defender-tenant-id
      client_id: hive://secret/defender-client-id
      client_secret: hive://secret/defender-client-secret
      client_options:
        identity:
          oid: <client-oid>
          installation_key: <installation-key-iid>
        platform: msdefender
        sensor_seed_key: ms-defender
        hostname: ms-defender
    ```

For US government tenants, set [`endpoint`](types/microsoft-defender.md#national-clouds-gcc-high-dod) as well.

### Raw telemetry: Streaming API {#defender-raw-telemetry}

1. In the client's Azure subscription, create an Event Hub. Add a shared access policy to that hub with only the **Listen** permission, and copy its connection string.
2. In the Microsoft Defender portal, open the Streaming API settings and [forward events to that Event Hub](https://learn.microsoft.com/en-us/defender-xdr/streaming-api-event-hub). Select the tables you need, such as `DeviceProcessEvents` and `DeviceNetworkEvents`.
3. Create the adapter:

    ```yaml
    sensor_type: azure_event_hub
    azure_event_hub:
      connection_string: hive://secret/defender-event-hub
      client_options:
        identity:
          oid: <client-oid>
          installation_key: <installation-key-iid>
        platform: msdefender
        sensor_seed_key: ms-defender-streaming
        hostname: ms-defender-streaming
    ```

The connection string must include `EntityPath=<hub-name>` at the end. Use a hub that no other tool reads, because the adapter always uses the hub's default consumer group.

## Check that data is arriving

In the client's organization, open **Sensors**. The adapter's sensor appears once data arrives. Raw feeds then add one sensor per endpoint. If nothing appears, see [Adapter troubleshooting](../../8-reference/faq/adapter-troubleshooting.md).

## Respond through the existing EDR

Adapters only bring data in. To act on an endpoint that has no LimaCharlie sensor, use the EDR that is already there:

- **SentinelOne:** the [SentinelOne extension](../../5-integrations/extensions/third-party/sentinelone.md) can isolate endpoints, start scans and mitigate threats from a rule or an AI agent. It can be limited to one client's site.
- **Microsoft Defender:** the [Microsoft Response extension](../../5-integrations/extensions/third-party/microsoft-response.md) can isolate machines, run antivirus scans and quarantine files.
- **CrowdStrike:** LimaCharlie has no CrowdStrike response extension. Take the action in the Falcon console.

## What you don't get without the LimaCharlie sensor

Live response, LimaCharlie isolation, Application Control, YARA scanning and Vulnerability Reporting all need the [LimaCharlie sensor](../index.md) on the endpoint.

## Cost

Data from these adapters is billed on usage. Alert feeds are usually small. Raw telemetry can be large, so connect one client first and check the volume before you roll it out. See [Estimating data ingestion](../../7-administration/billing/data-estimation.md) and the [pricing page](https://limacharlie.io/pricing).

## Roll it out to many clients

Keep your detection rules in one repository and push them to every client's organization with [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md). Keep the adapter configuration per client, because the credentials and site IDs differ. [Recommended Deployment for MSSPs](../../1-getting-started/mssp-deployment/index.md) covers the rest of the setup.
