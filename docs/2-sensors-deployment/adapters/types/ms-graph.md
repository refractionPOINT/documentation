# Microsoft Graph

## Overview

This Adapter allows you to ingest records from a [Microsoft Graph](https://learn.microsoft.com/en-us/graph/overview) collection you choose, such as Microsoft security incidents. Every 30 seconds it asks Microsoft Graph for the records created or changed since its last request, and ingests each one as an event.

Use it for a collection that no other Adapter covers. These are easier to set up:

- [Microsoft Defender](microsoft-defender.md) for security alerts.
- [Microsoft Entra ID](microsoft-entra-id.md) for sign-in logs, directory audit logs and risk detections.
- [Microsoft 365](microsoft-365.md) for the Microsoft 365 audit log.

## Requirements

### A collection the Adapter can poll

- The response is a list of records in `value`, as for all Microsoft Graph collections.
- Each record has an `id`, and a property with a date and time.
- The collection supports the `$filter` parameter with `ge` on that property. Its page in the [Microsoft Graph reference](https://learn.microsoft.com/en-us/graph/api/overview) says which properties can be filtered.
- An application can read it. The page of the collection lists the permission under **Application**.

### An app registration

1. In the Microsoft Entra admin center, go to **App registrations** and create a new registration.
2. Take note of the **Application (client) ID** and the **Directory (tenant) ID**.
3. Under **Certificates & secrets**, create a client secret and copy its value. Create a new one before it expires, and update the Adapter.
4. Under **API permissions**, add the Microsoft Graph **Application** permission the collection needs, for example `SecurityIncident.Read.All` for security incidents.
5. Click **Grant admin consent**.

## Configurations

Adapter Type: `ms_graph`

- `client_options`: see [common adapter configuration](../usage.md).
- `tenant_id`: the Directory (tenant) ID.
- `client_id`: the Application (client) ID.
- `client_secret`: the value of the client secret.
- `url`: the path of the collection after `https://graph.microsoft.com/v1.0/`, for example `security/incidents`. It can include a `$filter` of your own, which the Adapter combines with its filter on time.
- `timestamp_field`: optional, the date and time property used to find new records (default: `createdDateTime`).
- `graph_endpoint`: optional, the root address of Microsoft Graph (default: `https://graph.microsoft.com/v1.0/`). See [National clouds](#national-clouds).
- `login_endpoint`: optional, the address of the Microsoft sign-in service (default: `https://login.microsoftonline.com`).

### New records or every change

`timestamp_field` decides what you receive when records change over time:

- With a creation time, such as `createdDateTime`, each record is ingested once, as it was when it appeared.
- With a last update time, such as `lastUpdateDateTime` on incidents, a record is ingested again each time it changes.

### Infrastructure as Code Deployment

This example ingests Microsoft security incidents, and ingests them again each time they are updated:

```yaml
sensor_type: "ms_graph"
ms_graph:
  tenant_id: "YOUR_TENANT_ID"
  client_id: "YOUR_CLIENT_ID"
  client_secret: "hive://secret/ms-graph-client-secret"
  url: "security/incidents"
  timestamp_field: "lastUpdateDateTime"
  client_options:
    identity:
      oid: "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
      installation_key: "YOUR_LC_INSTALLATION_KEY_MS_GRAPH"
    hostname: "ms-graph-incidents"
    platform: "json"
    sensor_seed_key: "ms-graph-incidents"
    mapping:
      event_time_path: "lastUpdateDateTime"
```

Save it to a file, then create the Adapter:

```bash
limacharlie cloud-adapter set --key ms-graph-incidents --input-file ms-graph-incidents.yaml --enabled
```

Each Adapter polls one collection. To collect several, create one Adapter for each, with its own `sensor_seed_key`.

### National clouds

For a tenant in a national cloud, set both endpoints:

| Cloud | `login_endpoint` | `graph_endpoint` |
|-------|------------------|------------------|
| US Government GCC High | `https://login.microsoftonline.us` | `https://graph.microsoft.us/v1.0/` |
| US Government DoD | `https://login.microsoftonline.us` | `https://dod-graph.microsoft.us/v1.0/` |
| China, operated by 21Vianet | `https://login.chinacloudapi.cn` | `https://microsoftgraph.chinacloudapi.cn/v1.0/` |

Not every collection exists in every national cloud. The Microsoft Graph reference lists where each one is available.

## What gets collected

- Collection starts when the Adapter starts. Older records are not ingested, and records that appear while the Adapter is stopped are not ingested later.
- A record without an `id` or without a valid `timestamp_field` is skipped, and the Adapter logs a warning.
- When Microsoft Graph limits the rate of requests or has a temporary error, the Adapter waits and tries again.
- When Microsoft Graph refuses a request, for example because a permission is missing or the collection can't be filtered on `timestamp_field`, the Adapter reports the error and stops.

## API Doc

See the [official documentation](https://learn.microsoft.com/en-us/graph/api/overview).
