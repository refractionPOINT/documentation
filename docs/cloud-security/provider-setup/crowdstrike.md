# CrowdStrike Falcon

!!! tip "Connecting from the web app?"
    Follow the prerequisites and credential creation instructions below, then
    return to **Cloud Security → Settings → Providers → Add provider**. Enter
    the provider IDs under **Configuration** and save the credential using
    **New secret** under **Permissions**. Run **Test Provider**, fix required
    failures, and save. The LimaCharlie CLI examples below are an alternative.
    [First-time setup and verification](../getting-started.md) explains the full journey.

Checks how your CrowdStrike Falcon tenant is configured: prevention, sensor
update, response, firewall, USB device control and content update policies,
exclusions, installation tokens and console users. It assesses the protection
settings, not the computers. Hosts, detections and events are never read.

!!! warning "New connector"
    This connector was built from CrowdStrike's published API reference. It has
    **not yet been validated against a live Falcon tenant**. Settings that
    Falcon does not return, or returns with a value we do not know, are shown
    as not assessed. If something looks wrong, please contact support.

**Auth model:** a Falcon **API client** (OAuth2 client credentials) with
read-only scopes.

!!! note "This is not the CrowdStrike event adapter"
    To send Falcon events to LimaCharlie, use the
    [CrowdStrike adapter](../../2-sensors-deployment/adapters/types/crowdstrike.md).
    It needs a different scope. Use a separate API client for each.

## Which policies are assessed

A policy is assessed only while it is in effect. That means it is enabled, and
it is either the default policy of its platform or attached to at least one
host group. Disabled policies and policies attached to nothing are listed in
the inventory and never produce a finding. Falcon's count of hosts per policy is
not read, so a policy attached to an empty host group is still assessed.

A setting that does not exist on a platform is not counted as off. For example,
credential dumping prevention is only checked on Windows policies.

## What we check

**Prevention policies**:

- Malware is detected but not blocked, or not detected at all, by machine learning.
- Malware prevention is off in the sensor (offline hosts) or in the cloud.
- Sensor tampering protection is off.
- Suspicious processes, ransomware behavior, exploits, credential dumping,
  malicious scripts, or known threats from CrowdStrike intelligence are not blocked.
- Malicious or vulnerable drivers can load.
- Quarantine is off, or custom blocking of file hashes is off.

**Sensor and content updates**:

- The sensor can be uninstalled without a maintenance token.
- Bulk maintenance mode is on.
- Sensor updates are off, or fixed on one version.
- Detection content is paused or fixed on one version.
- A sensor can join the tenant without an installation token.

**Response, firewall and USB**:

- The default response policy allows Real Time Response commands that run code.
- An assigned firewall policy is not enforced, only monitors, or allows inbound
  traffic by default.
- An assigned USB policy only monitors, or is off.

**Exclusions**:

- A sensor visibility or machine learning exclusion matches every program, or
  every program of one file type.
- One of these exclusions covers a folder that any user can write to, such as a
  temporary or downloads folder.
- An indicator of attack (IOA) exclusion matches any program and any command line.

Console users and who holds an administrator role are collected as
[identities](../providers.md) and take part in the generic identity checks.

Not checked:

- Two-factor authentication of console users. Falcon only lists factors enrolled
  in Falcon itself, which says nothing about users of a single sign-on provider.
- API clients and their scopes, single sign-on settings and the console IP allowlist.
- Certificate-based and application abuse exclusions.
- Exclusion patterns that can be read in more than one way, for example `*.exe`
  without a leading path. They are listed as not assessed.
- The roles of more than 25,000 console users. The rest are shown as not assessed.

## Prerequisites

- A Falcon console user who can create API clients (the **Falcon Administrator** role).
- Your **Falcon cloud**:

    | `crowdstrike_cloud` | API address |
    |---|---|
    | `us-1` | `api.crowdstrike.com` |
    | `us-2` | `api.us-2.crowdstrike.com` |
    | `eu-1` | `api.eu-1.crowdstrike.com` |
    | `us-gov-1` | `api.laggar.gcw.crowdstrike.com` |
    | `us-gov-2` | `api.us-gov-2.crowdstrike.mil` |

    Falcon shows the API address (**Base URL**) when you create the API client.

- Your **customer ID** (CID), 32 hexadecimal characters. It can be followed by a dash
  and a two-character checksum. Both forms are accepted.

!!! note "Falcon Flight Control"
    Each customer ID needs its own API client, created in that customer ID, and
    its own provider record. Policies inherited from a parent are not assessed
    in the child. Connect the parent to assess them.

## Required scope

| API scope | Access | Why | Preflight check |
|---|---|---|---|
| Prevention policies | Read | The malware, behavior and tamper protection settings | `prevention_policies` |

## Optional scopes

Without one of these, the settings it covers are shown as not assessed.
Everything else still works. Grant all of them for a full assessment.

| API scope | Access | Unlocks | Preflight check |
|---|---|---|---|
| Sensor Download | Read | Confirms which customer ID the API client belongs to. Without it, the customer ID is confirmed from the prevention policies. Required if policies of more than one customer ID are visible (Flight Control). | `tenant` |
| Sensor update policies | Read | Uninstall protection, maintenance mode and sensor versions | `sensor_update_policies` |
| Response policies | Read | Real Time Response settings | `response_policies` |
| Content Update Policy | Read | Paused or fixed detection content | `content_update_policies` |
| Firewall management | Read | Host firewall policies | `firewall_policies` |
| Device control policies | Read | USB device control policies | `device_control_policies` |
| Machine Learning Exclusions | Read | Exclusions that turn malware detection off | `ml_exclusions` |
| Sensor Visibility Exclusions | Read | Exclusions that make the sensor blind | `visibility_exclusions` |
| IOA Exclusions | Read | Exclusions that silence a behavior detection | `ioa_exclusions` |
| Installation Tokens | Read | Whether new sensors need an installation token | `installation_tokens` |
| User management | Read | Console users and their roles | `users` |

!!! info "No write access and no secrets"
    The connector only sends read requests. Do not grant **Write** on any scope.
    The Installation Tokens and Sensor Download scopes also allow reading token
    values and downloading installers. The connector does neither: it reads only
    the "tokens required" setting and the customer ID.

## Create the API client

Names can differ slightly between console versions.

1. In the Falcon console, open **Support and resources → API clients and keys**.
2. Create an API client, for example `limacharlie-posture`.
3. Select **Read** for the scopes in the two tables above. Leave every **Write**
   box empty.
4. Create it, then copy the **Client ID**, the **Secret** and the **Base URL**.
   The console shows the secret only once.

## Create the credentials secret

```json
{"client_id": "<falcon-client-id>", "client_secret": "<falcon-client-secret>"}
```

For CLI setup, save the credential JSON above as `crowdstrike-secret.json` and install `jq`.

```bash
jq -Rs '{secret: .}' crowdstrike-secret.json \
  | limacharlie secret set --key crowdstrike-posture --enabled \
  && rm -f crowdstrike-secret.json
```

`jq -Rs` builds the secret record's `{"secret": "..."}` envelope without
putting the credential in process arguments. The temporary file is removed only
after a successful write.

## Create the provider record

`provider.yaml`:

```yaml
provider_type: crowdstrike
crowdstrike_cloud: us-1
crowdstrike_cid: "0123456789abcdef0123456789abcdef"
credentials: hive://secret/crowdstrike-posture
internal_domains: [example.com]
refresh: 6h
```

In the web app: **Add provider → CrowdStrike**, then set the **Falcon cloud**, the
**Customer ID**, **Credentials**, and **Refresh interval**.

Before anything is stored, the customer ID in the record is compared with the
one the API client belongs to. If they differ, the run stops with an error, so
the settings of one tenant are never filed under another.

## Verify

```bash
limacharlie cloudsec provider test --input-file provider.yaml
```

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `auth` | Yes | Falcon rejected the API client, or it belongs to another Falcon cloud. |
| `tenant` | Yes | The API client belongs to another customer ID, or the customer ID cannot be confirmed. |
| `prevention_policies` | Yes | Prevention policies cannot be read. Nothing can be assessed. |
| `sensor_update_policies` | No | Uninstall protection and sensor versions are not assessed. |
| `response_policies` | No | Real Time Response settings are not assessed. |
| `content_update_policies` | No | Paused detection content is not assessed. |
| `firewall_policies` | No | Host firewall policies are not assessed. |
| `device_control_policies` | No | USB policies are not assessed. |
| `ml_exclusions` | No | Machine learning exclusions are not assessed. |
| `visibility_exclusions` | No | Sensor visibility exclusions are not assessed. |
| `ioa_exclusions` | No | IOA exclusions are not assessed. |
| `installation_tokens` | No | Whether new sensors need a token is not assessed. |
| `users` | No | Console users and administrators are not collected. |

## Troubleshooting

| `provider test` result | Cause | Fix |
|---|---|---|
| `auth` fails: `check client_id, client_secret and crowdstrike_cloud` | The ID or secret is wrong, or the cloud is | Copy both values again. If the secret is lost, reset it in the console and update the secret in LimaCharlie |
| `auth` fails: `set crowdstrike_cloud to ...` | The tenant is in another Falcon cloud | Use the cloud the message names |
| `auth` fails: `check the API client's IP allowlist` | Falcon refuses the address the request came from | Review the IP allowlist for API access in the Falcon console |
| `tenant` fails: `belongs to another tenant` | `crowdstrike_cid` is not the customer ID the API client was created in | Correct `crowdstrike_cid`, or create the API client in the right tenant |
| `tenant` fails: `grant Sensor Download: Read` | The customer ID cannot be confirmed from the policies alone | Add the **Sensor Download** Read scope |
| A check fails with `HTTP 403` | The API client lacks the scope the message names | Add the scope to the API client |
| A check fails with `HTTP 404` | This Falcon cloud does not offer the feature | No action needed |
| A check fails: `the API answered with an empty list` | Every tenant has at least the default policies and one user, so the answer was filtered | Check the scope of the API client |
