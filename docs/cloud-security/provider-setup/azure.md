# Microsoft Azure

!!! tip "Connecting from the web app?"
    Follow the prerequisites and credential creation instructions below, then
    return to **Cloud Security → Settings → Providers → Add provider**. Enter
    the provider IDs under **Configuration** and save the credential using
    **New secret** under **Permissions**. Run **Test Provider**, fix required
    failures, and save. The LimaCharlie CLI examples below are an alternative.
    [First-time setup and verification](../getting-started.md) explains the full journey.

Collects the Azure estate — VMs and scale sets, storage, Key Vault, SQL/Cosmos,
AKS, networking and NSGs, Azure OpenAI — plus the tenant's Entra ID directory
(users, groups, service principals, app registrations, roles) and, where
licensed, Conditional Access and sign-in activity.

**Auth model:** an **Entra ID app registration** (service principal) with a
**client secret**, granted the **Reader** RBAC role on your subscriptions and
**Microsoft Graph application permissions** on the tenant.

!!! tip "Directory only, no Azure subscription?"
    If you have Entra ID / Microsoft 365 but no Azure infrastructure to
    enumerate, use the [Entra ID](entra.md) provider instead — same app
    registration, none of the ARM setup.

!!! info "Azure Government, GCC High and DoD"
    A tenant in Microsoft's US Government clouds needs `microsoft_cloud: gcc_high`
    (or `dod`) on the record, and its subscriptions and app registration are
    created in the [Azure Government portal](https://portal.azure.us). See
    [Microsoft US Government clouds](microsoft-government-clouds.md).

## What we check

- **Governance.** Defender plans off, Defender alert emails off, no security
  contact, User Access Administrator assignments, custom roles with wildcard
  actions, more than three subscription owners, role assignments that point at
  deleted principals, no Conditional Access on the management plane.
- **Logging.** Activity log not exported, export missing categories, missing
  activity log alerts, regions with network resources and no Network Watcher.
- **Storage.** Shared-key access, access keys not rotated, firewall open to all
  networks, public network access, no private endpoint, no SAS expiry policy, soft
  delete and versioning off, weak SMB versions.
- **Key Vault.** Public network access, keys and secrets without an expiry date, no
  key rotation policy, certificates valid for more than 12 months.
- **Databases.** SQL, PostgreSQL, MySQL, Cosmos DB and Redis: auditing off, no Entra
  authentication, threat protection off, TDE with service-managed keys, firewalls
  that admit every Azure tenant or every network.
- **VMs.** Password SSH logins, no encryption at host, unmanaged disks, disks that
  can be exported over the public network.
- **AKS clusters.** Public API endpoint, private nodes, local accounts, Azure RBAC
  and Entra integration, Defender for Containers, Azure Policy, audit logging,
  Secrets encryption, network policy, workload identity, node encryption at
  host, supported versions. See
  [Kubernetes](../index.md#what-we-look-for).
- **Entra ID.** The directory is checked too. See [Entra ID](entra.md#what-we-check).

Not checked: workloads and RBAC inside AKS clusters.

## Prerequisites

- Permission to create an app registration in the tenant (**Application
  Developer** or higher).
- Permission to **grant tenant-wide admin consent** for Graph application
  permissions (**Privileged Role Administrator** or **Global Administrator**).
- **Owner** or **User Access Administrator** on each subscription you want
  read, to assign Reader.

## Required permissions

| Grant | Where | Why | Preflight check |
|---|---|---|---|
| **Reader** RBAC role | On each subscription (or a management group above them) | Reads every resource in the subscription, and the Defender/Resource Graph security views | `arm_reader` |
| **Directory.Read.All** (application) | Microsoft Graph | Users, groups, service principals, app registrations, domains, directory roles | `graph_directory` |

## Optional permissions

| Grant | Unlocks | Preflight check |
|---|---|---|
| **Key Vault Reader** RBAC role (RBAC vaults), or **Secret permissions: List** (legacy access-policy vaults) | Enabled secret-version expiration metadata. No secret values are read | `keyvault_secret_metadata` (one representative vault) |
| **Policy.Read.All** (application) | Conditional Access policy posture and the Entra tenant policy settings | `graph_tenant_policy` |
| **AuditLog.Read.All** (application) | Two things: last-sign-in / dormancy enrichment on identities, and each identity's **MFA-registration state** (whether the user is MFA-registered / MFA-capable, from the authentication-methods registration report). **Requires an Entra ID P1 or P2 licence** — without the licence the reports are unavailable regardless of consent | `signin_activity` covers the sign-in half only |
| **RoleManagement.Read.Directory** (application) | Directory role assignments and PIM eligibility | `graph_pim` |
| **Application.Read.All** (application) | Fuller app-registration / service-principal credential detail | `graph_applications` |
| **AdministrativeUnit.Read.All** (application) | Administrative-unit scoping | `graph_admin_units` |
| **AgentIdentity.Read.All** (application) | Source-asserted AI-agent identities in the directory | *(collected during the sweep)* |
| *(covered by Reader)* | Defender for Cloud vulnerability assessments via Azure Resource Graph — **server** VMs and **container registry images** | `defender_vuln` |
| **AcrPull** RBAC role on each registry | Inventory of the repositories and image digests in Azure Container Registry. Reader alone lists only the registries | `container_registry` (one representative registry) |
| **Management Group Reader** (or **Reader**) RBAC role on the tenant root management group | The management-group hierarchy and the role assignments inherited from it. Reader on a subscription does not cover it. **Reader** at the root also brings every subscription in the tenant into the sweep | `management_groups` |

A denied Graph permission 403s only its own collector — that surface goes
unobserved while everything else still collects.

!!! note "Container image vulnerabilities need the Defender for Containers plan"
    Reader is all the *permission* we need — the image findings come from the
    same Resource Graph security views as the server ones. What they also need
    is the **Defender for Containers** plan (or the retired standalone
    **Container Registry** plan) on the **Standard** tier for the subscription;
    on the Free tier Defender publishes no registry scan results and we report
    the subscription as having no container-image vulnerability source.

    **Defender for Kubernetes / KubernetesService is a different plan** and does
    not count: it buys runtime threat protection for the cluster, not image
    scanning, so a subscription paying only for that is still reported as having
    no image vulnerability source.

    Each vulnerable image is reported against its **digest**, so one image is
    one finding however many tags point at it — the same shape we use for
    Amazon ECR and GCP Artifact Registry. Two limits are worth knowing:

    - **Images are not linked to the workloads that run them.** Repositories and
      image digests are in Inventory when the app also holds **AcrPull** on the
      registry, but nothing links an image to the Azure workload running it.
    - **Very large registries are skipped whole, not truncated.** A subscription
      whose registries hold more scan results than our per-subscription
      ingestion budget reports **none** of them rather than an arbitrary
      subset — a truncated set would look like a shrinking estate. A
      subscription that keeps every historical build image is the case that
      hits this.

!!! note "MFA-registration state has no preflight check of its own"
    The `signin_activity` check probes the sign-in report only. MFA-registration
    state is read during the sweep, so if that particular report is denied or
    unlicensed the provider test still passes and the symptom is identities with
    **no MFA-registration information** rather than a failing check.

### Key Vault secret expiration metadata

Subscription **Reader** supplies vault inventory, but it does not grant data-plane
secret metadata. For vaults that use RBAC, open the vault's **Access control (IAM)**
and assign **Key Vault Reader** to the collector's existing service principal.
You can also assign it at a subscription scope that covers the intended vaults.
For a vault using legacy access policies, grant **Secret permissions → List**.
The detector needs neither **Get** nor **Key Vault Secrets User**.

Microsoft documents that [Key Vault Reader](https://learn.microsoft.com/en-us/azure/role-based-access-control/built-in-roles/security#key-vault-reader)
can read secret properties while excluding values. The collector lists metadata
for current and older secret versions, counts enabled versions without expiration,
and reports the vault and count. CIS Azure 8.1 grades currently enabled secrets from the secrets list; historical enabled versions have a separate posture finding and do not fail that control. Findings do not include secret names or values. Disabled secrets and versions are excluded.

The optional provider test probes one discovered vault with a metadata list.
Permission on that vault does not prove access to every vault. No available vault
leaves the metadata permission unverified. Per-vault access policies, RBAC,
firewalls and private endpoints are checked during the sweep.

Collection uses a stable sorted window of the first 50 vaults per subscription per pass and 100 metadata
requests / 2,000 items per vault. Optional metadata reads use at most five minutes
of the vault collection task, reserving time to retain ARM inventory and logging
observations. An incomplete current list keeps expiry unassessed while preserving those vault facts. A historical-version failure preserves a completed current-secret audit. The window does not rotate: subscriptions
with more than 50 vaults remain **NOT_ASSESSED** for clean expiry compliance,
and later vaults are not probed. An unread or capped list keeps clean expiry
compliance **NOT_ASSESSED**, while an observed currently enabled secret without an expiration date can still fail. A complete current list with no enabled secrets is
**NOT_APPLICABLE**. These reads currently support public Azure vault endpoints;
private or sovereign-cloud endpoints that cannot be reached remain unassessed.

## Create the app registration

<span id="console-path"></span>

<span id="alternative-azure-cli"></span>

=== "Web console"

    1. Sign in to [Microsoft Entra](https://entra.microsoft.com/) and select the
       directory that owns your Azure subscription. Open **App registrations →
       New registration**, give the application a name, and choose single tenant.
    2. Copy **Application (client) ID** and **Directory (tenant) ID** from its
       Overview. The app is the collector's identity; it is separate from your login.
    3. Under **Certificates & secrets**, create a client secret. Copy its **Value**
       immediately, not the Secret ID. Record its expiry for future rotation.
    4. Under **API permissions**, add the required Microsoft Graph **Application
       permissions** listed above. Add optional ones for the data you need, and
       have the authorized administrator **Grant admin consent**.
    5. In the Azure portal, open **Subscriptions**, select the subscription to scan,
       and copy its **Subscription ID**. Open **Access control (IAM) → Add role
       assignment**, select **Reader**, and assign it to your application.
    6. In LimaCharlie's **Configuration** step, enter the tenant, subscription, and
       client IDs. In **Permissions**, use **New secret** to save the credential
       JSON shown below, then test and save the connection.

    The subscription's Reader role and the directory's Graph permissions are
    separate grants. One does not replace the other. Microsoft's
    [role assignment guide](https://learn.microsoft.com/en-us/azure/role-based-access-control/role-assignments-steps)
    explains the access needed to assign a role.

=== "Cloud Shell / CLI"

    Use Azure Cloud Shell with Bash, or install the Azure CLI and sign in using
    `az login`. Confirm the intended tenant with `az account show` before running
    these commands. Replace the subscription placeholder with its actual ID.

    ```bash
    TENANT_ID=$(az account show --query tenantId -o tsv)
    SUB_ID=<your-subscription-id>

    # 1. App registration + service principal
    APP_ID=$(az ad app create --display-name lc-cloudsec --query appId -o tsv)
    az ad sp create --id "$APP_ID"

    # 2. Client secret (note the expiry you choose; --append preserves existing ones)
    az ad app credential reset --id "$APP_ID" --years 2 --append \
      --display-name lc-cloudsec --query password -o tsv     # capture this once

    # 3. RBAC Reader on the subscription (repeat per subscription)
    az role assignment create --assignee "$APP_ID" --role Reader \
      --scope "/subscriptions/${SUB_ID}"

    # 4. Microsoft Graph application permissions
    GRAPH=00000003-0000-0000-c000-000000000000
    az ad app permission add --id "$APP_ID" --api "$GRAPH" --api-permissions \
      7ab1d382-f21e-4acd-a863-ba3e13f7da61=Role   # Directory.Read.All
    az ad app permission add --id "$APP_ID" --api "$GRAPH" --api-permissions \
      246dd0d5-5bd0-4def-940b-0421030a5b68=Role   # Policy.Read.All
    az ad app permission add --id "$APP_ID" --api "$GRAPH" --api-permissions \
      b0afded3-3588-46d8-8b3d-9842eff778da=Role   # AuditLog.Read.All

    # 5. Tenant-wide admin consent (needs a privileged admin)
    az ad app permission admin-consent --id "$APP_ID"
    ```

!!! danger "`credential reset` clears existing secrets"
    Without `--append`, `az ad app credential reset` **removes every existing
    password and certificate** on the app before adding the new one. Always
    pass `--append` when the app already carries credentials something else
    depends on.

!!! danger "Application permissions, not delegated"
    Graph permissions must be added under **Application permissions**.
    Delegated permissions require a signed-in user and will leave the
    `graph_directory` check failing even after consent.

## Create the credentials secret

```json
{"client_id": "<application-client-id>", "client_secret": "<the-secret-value>"}
```

For CLI setup, save the credential JSON above as `azure-secret.json` and install `jq`.

```bash
jq -Rs '{secret: .}' azure-secret.json \
  | limacharlie secret set --key azure-sp --enabled \
  && rm -f azure-secret.json
```

`jq -Rs` wraps the file contents into the secret record for stdin — the equivalent of
`limacharlie hive set --hive-name secret` with `{"secret": "<the credential JSON
as a string>"}`.

## Create the provider record

`provider.yaml`:

```yaml
provider_type: azure
azure_tenant_id: "<tenant-id>"
azure_client_id: "<application-client-id>"
azure_subscription_id: "<subscription-id>"
credentials: hive://secret/azure-sp
internal_domains: [example.com, example.onmicrosoft.com]
refresh: 6h
```

!!! info "`azure_subscription_id` is an anchor, not a limit"
    The collector enumerates **every subscription the service principal can
    see** (`subscriptions` check). Assign Reader on each subscription you want
    swept; the one named here is simply the anchor used for scoping and
    probing. If the tenant-wide `subscriptions` read is denied, the sweep falls
    back to the single configured subscription.

In the web app: **Add provider → Azure**, then set **Tenant ID**, **Client
ID**, **Subscription ID**, **Credentials**, and the **Sync cadence** (pick a
preset, or **Custom interval** for a duration of your own).

## Verify

```bash
limacharlie cloudsec provider test --input-file provider.yaml
```

The report opens with the `config` check, and lists the `credential` check only
when it fails. Both are common to every provider and
[documented once in Provider Setup](index.md#the-two-checks-every-provider-reports-first).
The Azure-specific checks follow.

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `microsoft_cloud` | — | Reported only when the tenant's Microsoft cloud could not be confirmed, or when a GCC tenant is saved as Commercial. The test continues. See [Microsoft US Government clouds](microsoft-government-clouds.md#what-the-connection-test-says). |
| `auth` | ✅ | The client ID/secret pair was rejected, or the secret expired. It also fails when the tenant is in a different Microsoft cloud than the record's `microsoft_cloud` (a GCC High tenant saved as Commercial, for example). The message then names the value to set. |
| `arm_reader` | ✅ | Reader is not assigned on the configured subscription — no resource inventory. |
| `graph_directory` | ✅ | `Directory.Read.All` not consented — no identity inventory. |
| `subscriptions` | — | Subscription fan-out disabled; only the configured subscription is swept. |
| `keyvault_secret_metadata` | — | Secret metadata is unavailable on the representative vault; expiry stays unassessed. No discovered vault leaves permission unverified. |
| `defender_vuln` | — | Workload **and container image** vulnerability findings unavailable — both are rows in the same Resource Graph table behind the same grant, so one check covers both. |
| `container_registry` | — | Azure Container Registry inventory unavailable. If the message asks for **AcrPull**, only the repositories and images are missing. |
| `management_groups` | — | The management-group hierarchy is unreadable, so role assignments inherited from management groups are not seen and effective access is a lower bound. Expected until you grant the [optional role](#optional-permissions) on the root management group. |
| `aks_clusters` | — | AKS cluster posture unavailable. Reader covers it, so check for a narrowed custom role. |
| `authorization_constraints` | — | Azure deny assignments are unreadable, so access that a deny may block is reported as possible. |
| `resource_pim` | — | Eligible and temporary Azure resource roles unavailable (usually a missing Entra ID P2 or Entra ID Governance licence). |
| `signin_activity` | — | Last-sign-in and dormancy enrichment unavailable (usually a missing Entra ID P1/P2 licence). |

An Azure connection also reports the other `graph_*` checks, `m365_entra-ext`,
`m365_intune`, `m365_m365-org`, `m365_sharepoint` and `intune_devices`. All are
optional. They are explained in the [Entra ID check table](entra.md#verify).

## Troubleshooting

| `provider test` result | Cause | Fix |
|---|---|---|
| `auth` fails with `invalid_client` | The secret **ID** was stored instead of the secret **Value**, or the secret expired | Re-mint (`az ad app credential reset`) and store the new value |
| `graph_directory` fails after adding permissions | Admin consent not granted, or permissions added as *Delegated* | Grant tenant-wide admin consent; confirm the permissions are under *Application* |
| `arm_reader` fails | Reader assigned at the wrong scope, or not yet propagated | Assign Reader on the subscription (or a management group above it); retry after a minute |
| `signin_activity` fails with a licence error | Sign-in activity requires Entra ID P1/P2 | Either accept the degrade or add the licence |
| Directory data appears twice | An `azure` **and** an `entra` record both cover the tenant | This is handled automatically: the Azure connection defers its tenant-global directory collectors to the standalone [Entra](entra.md) record |
| A scale set / App Service is missing | The resource type may need quota or a supported SKU in that subscription | Confirm the resource is visible to the SP with `az resource list` under the same identity |

## Private Azure Container Registry images

!!! note "Not available yet"
    Scanning private images in Azure Container Registry is not available yet, even with the role below.

To scan private images in Azure Container Registry, assign **AcrPull** on each registry to the **existing app registration** used by this connection. Subscription Reader alone does not grant image pull access. LimaCharlie exchanges the app's credential for a token limited to each image repository's `pull` action. No registry admin account is needed. See [Microsoft's service principal instructions](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-auth-service-principal#use-an-existing-service-principal) and [private image scanning](../code-security/container-registries.md).
