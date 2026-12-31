# Oracle Cloud (OCI)

!!! tip "Connecting from the web app?"
    Follow the prerequisites and credential creation instructions below, then
    return to **Cloud Security → Settings → Providers → Add provider**. Enter
    the provider IDs under **Configuration** and save the private key using
    **New secret** under **Permissions**. Run **Test Provider**, fix required
    failures, and save. The LimaCharlie CLI examples below are an alternative.
    [First-time setup and verification](../getting-started.md) explains the full journey.

Collects the Oracle Cloud Infrastructure estate: compartments, compute,
networking, load balancers, storage, databases, Kubernetes (OKE), functions,
Vault, and the tenancy's identity setup (users, groups, dynamic groups,
identity domains and IAM policies). Host vulnerabilities come from the Oracle
Vulnerability Scanning Service.

**Auth model:** two choices, with the same read-only group and policy.

- **API key.** An OCI **API signing key** on a dedicated IAM user in the group.
  LimaCharlie stores the private half of the key as a secret and signs read
  requests with it.
- **Keyless.** No API key exists. Your identity domain trusts LimaCharlie's
  identity for your LimaCharlie organization only, and gives it a session of about
  one hour as a read-only service user in the group. See
  [Keyless connection](#keyless-connection).

!!! note "What the credential can never do"
    The policy is read-only and it does not let LimaCharlie read your data.
    It grants no secret values, object contents, database wallets, Kubernetes
    config files, function configuration values, VPN keys, volume CHAP secrets
    or Windows initial passwords. Object names stay unreadable too, except the
    name of an object you shared through a pre-authenticated request.
    [Never granted](#what-we-never-read) lists each one and why. The optional
    statements on this page are the only exceptions: each is a separate
    policy you choose to add, and each says what it lets the credential
    read (the [user activity](#optional-user-activity) statement, for
    example, reads the audit log, which can hold configuration values from
    change records).

## What we check

- **Identity and access.** Policies that give a group `manage all-resources`
  in a compartment or the tenancy, users with a console password and no MFA,
  API keys, customer secret keys, auth tokens and database passwords older than
  90 days, more than one active API key per user, tenancy administrators with
  API keys, credentials unused for 45 days, weak or non-expiring passwords.
  Identity attack paths and effective permissions are computed from the
  policy text.
- **Networking.** SSH or RDP open to the internet in a security list or a
  network security group (NSG), default security lists that allow more than ICMP
  inside the VCN, Autonomous Databases open to every address.
- **Compute.** Instances that accept IMDS v1, boot without Secure Boot, or do
  not encrypt volume traffic in transit.
- **Storage.** Public buckets, buckets and volumes not encrypted with a
  customer-managed key, buckets without versioning, file systems without a
  customer-managed key.
- **Logging and monitoring.** No Events rule that notifies a person about the
  IAM, network and sign-in changes CIS lists, topics with no active
  subscription, subnets without VCN flow logs, buckets that do not log writes,
  Cloud Guard off at the root, vault keys not rotated yearly, no tag default
  that records the creator.
- **Asset management.** Resources created in the root compartment, a tenancy
  with no compartments.
- **Vulnerabilities.** Host CVEs reported by the Vulnerability Scanning Service,
  linked to the instance they affect.
- **Exposure.** A security list or NSG rule that opens a port to the internet is
  matched to the instances, load balancers and databases it protects, so
  exposed workloads show up in attack paths.

The checks follow the
[CIS Oracle Cloud Infrastructure Foundations Benchmark v3.1.0](#cis-oci-foundations-benchmark).
The list grows as new checks ship.

## Prerequisites

- A user who can create groups, users and policies in the tenancy's **root**
  compartment, for example a member of the `Administrators` group.
- The **tenancy OCID**, the **home region**, and, for a single compartment, its
  **compartment OCID**. [Where to find them](#find-the-ids) is below.
- A dedicated read-only IAM user for LimaCharlie. Do not reuse a person's
  account: the key stays valid until you delete it.

## Required permissions

The policy lives in the root compartment, because only a root policy can say
`in tenancy`. Pick one of two variants.

| Variant | Use it when | Scope |
|---|---|---|
| [Whole tenancy](#whole-tenancy-policy) | You pay for Cloud Security, or the free tier is not a limit for you | Every compartment and every subscribed region |
| [One compartment](#one-compartment-policy-free-tier) | Free tier, or you only want one compartment scanned | That compartment and the compartments inside it (free tier: that compartment only) |

The group is assumed to be in the **Default** identity domain. If it is in
another domain, write the subject as
`group '<DomainName>'/'LimaCharlieCloudSec'` in every statement.

### Whole-tenancy policy

Create a policy named `LimaCharlieCloudSec` in the root compartment with these
38 statements, one per line:

```text
Allow group LimaCharlieCloudSec to inspect all-resources in tenancy where all {request.permission != 'OBJECT_INSPECT', request.permission != 'IPSEC_CONNECTION_READ', request.permission != 'DEVOPS_PULL_REQUEST_INSPECT', request.permission != 'DEVOPS_PULL_REQUEST_COMMENT_INSPECT', request.permission != 'SUPPRESSION_INSPECT', request.operation != 'ListVolumeAttachments', request.operation != 'GetVolumeAttachment'}
Allow group LimaCharlieCloudSec to inspect ipsec-connections in tenancy where all {request.operation != 'GetCpeDeviceConfigContent', request.operation != 'GetIpsecCpeDeviceConfigContent', request.operation != 'GetTunnelCpeDeviceConfigContent', request.operation != 'GetCpeDeviceTemplateContent', request.operation != 'GetIpsecCpeDeviceTemplateContent', request.operation != 'GetTunnelCpeDeviceTemplateContent'}
Allow group LimaCharlieCloudSec to read users in tenancy
Allow group LimaCharlieCloudSec to read domains in tenancy
Allow group LimaCharlieCloudSec to read tag-namespaces in tenancy
Allow group LimaCharlieCloudSec to read buckets in tenancy
Allow group LimaCharlieCloudSec to read instances in tenancy where request.operation != 'GetWindowsInstanceInitialCredentials'
Allow group LimaCharlieCloudSec to read instance-configurations in tenancy
Allow group LimaCharlieCloudSec to read instance-pools in tenancy
Allow group LimaCharlieCloudSec to read public-ips in tenancy
Allow group LimaCharlieCloudSec to read nat-gateways in tenancy
Allow group LimaCharlieCloudSec to read network-security-groups in tenancy
Allow group LimaCharlieCloudSec to read network-firewall-family in tenancy
Allow group LimaCharlieCloudSec to read load-balancers in tenancy
Allow group LimaCharlieCloudSec to read network-load-balancers in tenancy
Allow group LimaCharlieCloudSec to read waf-family in tenancy
Allow group LimaCharlieCloudSec to read file-family in tenancy
Allow group LimaCharlieCloudSec to read mysql-instances in tenancy
Allow group LimaCharlieCloudSec to read mysql-configurations in tenancy
Allow group LimaCharlieCloudSec to read mysql-backups in tenancy
Allow group LimaCharlieCloudSec to read cluster-family in tenancy
Allow group LimaCharlieCloudSec to read api-gateways in tenancy
Allow group LimaCharlieCloudSec to read vaults in tenancy
Allow group LimaCharlieCloudSec to read keys in tenancy
Allow group LimaCharlieCloudSec to read secrets in tenancy
Allow group LimaCharlieCloudSec to read leaf-certificates in tenancy
Allow group LimaCharlieCloudSec to read certificate-authorities in tenancy
Allow group LimaCharlieCloudSec to read log-groups in tenancy
Allow group LimaCharlieCloudSec to read cloudevents-rules in tenancy
Allow group LimaCharlieCloudSec to read ons-topics in tenancy
Allow group LimaCharlieCloudSec to read cloud-guard-config in tenancy
Allow group LimaCharlieCloudSec to read cloud-guard-targets in tenancy
Allow group LimaCharlieCloudSec to read cloud-guard-detector-recipes in tenancy
Allow group LimaCharlieCloudSec to read cloud-guard-responder-recipes in tenancy
Allow group LimaCharlieCloudSec to read cloud-guard-problems in tenancy
Allow group LimaCharlieCloudSec to read vss-family in tenancy
Allow group LimaCharlieCloudSec to read bastion in tenancy
Allow group LimaCharlieCloudSec to read usage-budgets in tenancy
```

The web app shows the same text under **Permissions**, and copies it for you.

### One-compartment policy (free tier)

Identity objects, tag defaults, budgets and Cloud Guard settings live at the
root, so those statements stay `in tenancy`. The rest names your compartment by
OCID. Replace every `<compartment OCID>` with the compartment's OCID
(`ocid1.compartment.…`). The policy has 47 statements.

```text
Allow group LimaCharlieCloudSec to inspect tenancies in tenancy
Allow group LimaCharlieCloudSec to inspect compartments in tenancy
Allow group LimaCharlieCloudSec to inspect policies in tenancy
Allow group LimaCharlieCloudSec to read users in tenancy
Allow group LimaCharlieCloudSec to inspect groups in tenancy
Allow group LimaCharlieCloudSec to inspect dynamic-groups in tenancy
Allow group LimaCharlieCloudSec to read domains in tenancy
Allow group LimaCharlieCloudSec to inspect authentication-policies in tenancy
Allow group LimaCharlieCloudSec to inspect credentials in tenancy
Allow group LimaCharlieCloudSec to inspect identity-providers in tenancy
Allow group LimaCharlieCloudSec to read tag-namespaces in tenancy
Allow group LimaCharlieCloudSec to inspect tag-defaults in tenancy
Allow group LimaCharlieCloudSec to read cloud-guard-config in tenancy
Allow group LimaCharlieCloudSec to read cloud-guard-targets in tenancy
Allow group LimaCharlieCloudSec to read cloudevents-rules in tenancy
Allow group LimaCharlieCloudSec to read usage-budgets in tenancy
Allow group LimaCharlieCloudSec to inspect all-resources in compartment id <compartment OCID> where all {request.permission != 'OBJECT_INSPECT', request.permission != 'IPSEC_CONNECTION_READ', request.permission != 'DEVOPS_PULL_REQUEST_INSPECT', request.permission != 'DEVOPS_PULL_REQUEST_COMMENT_INSPECT', request.permission != 'SUPPRESSION_INSPECT', request.operation != 'ListVolumeAttachments', request.operation != 'GetVolumeAttachment'}
Allow group LimaCharlieCloudSec to inspect ipsec-connections in compartment id <compartment OCID> where all {request.operation != 'GetCpeDeviceConfigContent', request.operation != 'GetIpsecCpeDeviceConfigContent', request.operation != 'GetTunnelCpeDeviceConfigContent', request.operation != 'GetCpeDeviceTemplateContent', request.operation != 'GetIpsecCpeDeviceTemplateContent', request.operation != 'GetTunnelCpeDeviceTemplateContent'}
Allow group LimaCharlieCloudSec to read buckets in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read instances in compartment id <compartment OCID> where request.operation != 'GetWindowsInstanceInitialCredentials'
Allow group LimaCharlieCloudSec to read instance-configurations in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read instance-pools in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read public-ips in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read nat-gateways in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read network-security-groups in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read network-firewall-family in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read load-balancers in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read network-load-balancers in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read waf-family in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read file-family in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read mysql-instances in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read mysql-configurations in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read mysql-backups in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read cluster-family in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read api-gateways in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read vaults in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read keys in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read secrets in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read leaf-certificates in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read certificate-authorities in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read log-groups in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read ons-topics in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read cloud-guard-detector-recipes in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read cloud-guard-responder-recipes in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read cloud-guard-problems in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read vss-family in compartment id <compartment OCID>
Allow group LimaCharlieCloudSec to read bastion in compartment id <compartment OCID>
```

OCI applies a grant on a compartment to the compartments inside it too. On the
free tier, LimaCharlie reads only the one compartment you name. On a paid plan it
reads that compartment and the compartments inside it.

`inspect compartments` and `inspect policies` in the tenancy show every
compartment name and all policy text. LimaCharlie needs them to work out who
can do what.

### Why each statement is there

| Statement | Why |
|---|---|
| `inspect all-resources … where …` | Inventory across the tenancy: compartments, groups, dynamic groups, policy text, VCNs, subnets, security lists, route tables, gateways, volumes, backups, databases, function and registry summaries, OKE. The `where` conditions remove the permissions that return content: object names, IPSec device configs (they hold the tunnel pre-shared key), DevOps pull-request text and email suppression addresses. They also remove the two calls that list and read data volume attachments, because both return the volume's iSCSI CHAP secret. So LimaCharlie does not see which instance a data volume is attached to. Boot volume attachments are still read |
| `inspect ipsec-connections … where …` | IPSec tunnel inventory, without the device-config download |
| `read users` | API keys (public key and fingerprint), auth tokens, customer secret keys and MFA devices. List calls return no secret |
| `read domains` | Identity domain type, license and replication |
| `read tag-namespaces` | Tag defaults, for the CIS check that a CreatedBy tag default exists. With `inspect` only, OCI lists no tag defaults at all. Tag namespaces and tag keys are names, descriptions and allowed values, not data |
| `read buckets` | Public access type, versioning, encryption key, replication and retention. It also lists the bucket's pre-authenticated requests, which are a real exposure: anyone with the link can read the object. Each request names the object it shares, so the name of an object shared this way is readable. Other object names are not |
| `read instance-pools` | Which instances belong to an instance pool. It shows each pool's settings and its member instances' names, shapes and states: instance details `read instances` already shows, never your data |
| `read instances … where …`, `read instance-configurations` | IMDS version, Shielded Instance settings, launch options, agent config. `user_data` is dropped before storage. `read instances` also allows reading a Windows instance's initial password, so the condition removes that one call |
| `read public-ips`, `read nat-gateways` | Their `inspect` verb grants nothing |
| `read network-security-groups` | NSGs, their rules and the VNICs in them |
| `read network-firewall-family`, `read waf-family` | Firewall and WAF policy settings |
| `read load-balancers`, `read network-load-balancers` | Listeners, TLS settings and public certificates |
| `read file-family` | File systems, mount targets and export options. File data is reached over NFS, not through IAM |
| `read mysql-instances`, `-configurations`, `-backups` | MySQL HeatWave settings and backups |
| `read cluster-family` | OKE endpoints, image policy and node pools |
| `read api-gateways` | Gateway endpoint type, NSGs and certificate |
| `read vaults`, `read keys`, `read secrets` | Vault, key and secret metadata |
| `read leaf-certificates`, `read certificate-authorities` | Certificate validity and algorithms |
| `read log-groups` | Which logs exist, such as flow logs and bucket write logs |
| `read cloudevents-rules`, `read ons-topics` | The CIS notification checks |
| Cloud Guard statements | Cloud Guard status, targets, recipes and problems |
| `read vss-family` | Vulnerability Scanning recipes, targets and host findings |
| `read bastion` | Bastion client allow-list and session limit |
| `read usage-budgets` | The CIS check that a budget exists |

## What we never read

The collector reads configuration. It never reads what is stored in your
resources. The policy above does not grant any of these, so OCI refuses the
call even if we tried:

| Not granted | Why |
|---|---|
| `read all-resources` | It includes secret values, database wallets, object bodies, console output, volume CHAP secrets, IPSec keys, image pulls and Terraform state |
| `read secret-family`, `read secret-bundles` | They return the secret value |
| `use keys` | Encrypt, decrypt and export |
| `inspect objects`, `read objects` | Object names and bodies |
| `read virtual-network-family`, `read ipsec-connections` | They return the IPSec tunnel shared secret |
| `read instance-family`, `read volume-family`, `read volume-attachments` | A data volume attachment returns the iSCSI CHAP secret, and console history is serial output. The `inspect` grant above excludes the two attachment calls for the same reason |
| A Windows instance's initial password | `read instances` would allow it, so that statement excludes the call |
| `read instance-agent-commands` | Run-command scripts and their output |
| `read autonomous-databases` and its family | Wallet download |
| `read databases`, `read database-family` | Database content |
| `read repos` | Image pulls download your image layers |
| `use clusters` | Kubeconfig download |
| `read fn-app`, `read fn-function` | Function configuration values, which are often secrets |
| `read api-deployments` | Deployment specs can hold literal header values and response bodies |
| Certificate and CA bundles | Bundle content, possibly a private key |
| `read log-content` | Log search over your own logs |
| `read audit-events` (optional statement only) | The audit log can hold configuration values from changes, such as a Functions application's config. It is offered only as the separate, optional statement in [Optional: user activity](#optional-user-activity) |
| `read cloud-guard-adhoc-query` | Query output from your hosts |
| `read orm-stacks`, `read orm-jobs` | Terraform configuration and state |

Where an OCI API returns a sensitive value next to configuration, such as an
instance's `user_data`, LimaCharlie drops it before anything is stored. It keeps
at most a "was set" flag.

Compared with Oracle's own CIS auditor policy, this policy leaves out
`use cloud-shell`, `use ons-family`, `read audit-events` (optional, below),
`read usage-reports`, `read data-safe-family` and `read resource-availability`,
and adds the `inspect` exclusions above.

## Optional: user activity

One more statement lets LimaCharlie see when each user last used their API keys
and the Console, and which admin grants nobody uses. It also turns on
[near-real-time updates](#near-real-time-updates). It is optional. Create it as
a policy of its own named `LimaCharlieCloudSecActivity` in the root compartment,
for either policy above:

```text
Allow group LimaCharlieCloudSec to read audit-events in tenancy
```

**What it adds:**

- The last API-key-signed call of each user, and the CIS 1.16 check that FAILs on
  API keys unused for 45 days (rule `oci-user-api-key-unused`). With it, CIS 1.16
  can also PASS (see [CIS OCI Foundations benchmark](#cis-oci-foundations-benchmark)).
- The last call of any kind (for the dormant identity check). Console sign-ins
  come from user records with the main policy; the audit log adds sign-in
  events as a second source.
- Which privilege-escalation grants (policy, user, group, dynamic-group and
  identity-provider changes) a user has not used, after 30 days of history.
- Near-real-time updates: findings follow a change within minutes instead of
  waiting for the next sweep (see [Near-real-time updates](#near-real-time-updates)).

**What it exposes.** This statement lets the scanner user read the whole audit
log. OCI cannot limit it to some fields. Audit records hold the request path and
headers of every call, and some change records hold configuration values: for
example, a Functions application's change record carries its previous
configuration, which often holds secrets. Secret values and object contents are
not in the audit log.

**What LimaCharlie reads.** Only totals that OCI computes on its side: for each
user, the time of their last call, last API-key call and last Console sign-in,
and which kinds of calls they made; and once a minute, which compartments had a
write call, its kind and when. Every query is checked before it is sent and asks
for nothing else, so record contents never leave OCI. Leave the statement out if
that is not acceptable: activity is then shown as unknown, never as "unused",
and changes wait for the periodic sweep.

**Limits:**

- OCI does not record which API key signed a call, only the user. If a user has
  two keys and uses one, neither reads as unused.
- Calls signed with a customer secret key (the S3-compatible API) count as API
  key use. Auth tokens and customer secret keys get no separate last-use time.
- The first sweep reads 90 days of history. Unused-grant findings wait until 30
  days of history are read in every region. The API key check and a CIS 1.16
  PASS wait until 45 days are read.

## What we collect

| Area | Collected |
|---|---|
| Tenancy and compartments | Compartment tree, region subscriptions, tag defaults, Cloud Guard status, budgets, policy counts |
| Compute | Instances (shape, IMDS version, Shielded Instance settings, VNICs, boot volume key, Cloud Agent plugins), instance pools, OKE clusters and node pools |
| Network | VCNs, subnets, route tables, internet, NAT and service gateways, DRGs, security list rules and NSG rules (one row per rule), load balancers, network load balancers, web application firewall policies, API gateways |
| Storage | Object Storage buckets (settings only), block and boot volumes, volume backups, file systems |
| Databases | Autonomous Databases, Base Database DB systems, MySQL HeatWave |
| Serverless | Functions (summary only), API gateways |
| Keys and certificates | Vaults, keys, secret metadata, certificates |
| Identity | Users, groups, dynamic groups (matching rule stored as text), identity domains, identity providers, policies (statement text), credential metadata |
| Logging and monitoring | Log groups and logs, Events rules, Notifications topics, Cloud Guard targets, Bastions |
| Vulnerabilities | Vulnerability Scanning Service recipes, targets and host findings |
| Container Registry | Repositories (public flag and settings) and the images in them (digest, tags and push time) |

Every row is keyed by OCID, never by name, so renaming or moving a resource
between compartments keeps its history and its findings.

## Keyless connection

A keyless connection needs no API key. LimaCharlie signs in through an
**identity propagation trust** in your identity domain, the token exchange
Oracle documents for workloads of other clouds.

### How it works

1. LimaCharlie asks Google for a signed ID token of its federation identity,
   `lc-cloudsec-oci-fed@legion-212720.iam.gserviceaccount.com`. The token's
   audience names your LimaCharlie organization:
   `urn:limacharlie:cloudsec:oci:<your organization ID>`.
2. LimaCharlie sends the token to your identity domain, with the client ID and
   client secret of a confidential application you create for this.
3. Your trust checks Google's signature, that the audience is in its list, and
   that the token's email is LimaCharlie's. It returns a session token of a
   service user in the `LimaCharlieCloudSec` group, valid for about one hour.
   LimaCharlie renews it before it expires.

Only the organization whose audience your trust lists can connect. Every other
LimaCharlie organization presents its own audience, and the trust refuses it.
**Test Provider** checks this: it presents an audience that names no
organization, and fails the `trust_binding` check if your trust accepts it.

The client secret is the only stored value. On its own it grants nothing:
using it needs a Google-signed token with LimaCharlie's email, which only
LimaCharlie can get. This holds only while the confidential application has no
app roles and no granted scopes, so give it none (the script gives it none).
The service user cannot have a password or an API key.

### Set it up

The web app's **Trust** tab and CLI tabs show these steps with your
organization ID filled in. The script below uses the OCI CLI with an
administrator's session. It works in the **Default** identity domain.

1. Create the `LimaCharlieCloudSec` group and the read-only policy, as in
   [Required permissions](#required-permissions). Skip this if an API key
   connection already created them.
2. Run the script. It creates the service user `lc-cloudsec-keyless` in the
   group, a confidential application `lc-cloudsec-keyless`, and the trust. It
   prints the identity domain URL, the client ID and the home region. The client
   secret is shown only once: right after it creates the application, the script
   copies it to your clipboard, or prints it when there is no clipboard.
3. If the script stops partway, run it again. It reuses the service user. If an
   application from the earlier run exists, it says so: delete that application,
   since its secret cannot be shown again, and run the script again.

??? example "Keyless setup script (bash)"

    ```bash
    [ -n "$ZSH_VERSION" ] && setopt interactive_comments
    # (zsh, the macOS default, runs pasted # lines as commands unless that option is on.)
    # Runs in a subshell ( ... ), so pasting it into a terminal is safe: a failed step stops
    # the subshell (never your shell), and nothing it sets stays.
    (
    set -euo pipefail

    # 0. LimaCharlie's values for this org (the trust admits this org only)
    TENANCY="<TENANCY_OCID>"
    AUDIENCE="urn:limacharlie:cloudsec:oci:<LIMACHARLIE_OID>"
    case "$TENANCY$AUDIENCE" in *"<"*) echo "Replace the <...> values first" >&2; exit 1;; esac

    # 1. The Default identity domain, and a check that it has no trust for Google tokens yet
    #    (a domain holds one trust per issuer)
    DOMAIN=$(oci iam domain list --compartment-id "$TENANCY" --display-name Default \
      --query 'data[0].url' --raw-output)
    [ -n "$DOMAIN" ] || { echo "No Default identity domain in this tenancy" >&2; exit 1; }
    EXISTING=$(oci identity-domains identity-propagation-trust list --endpoint "$DOMAIN" \
      --filter 'issuer eq "https://accounts.google.com"' --query 'data.resources[0].name' --raw-output)
    if [ -n "$EXISTING" ]; then
      echo "This domain already has a trust for https://accounts.google.com ($EXISTING). Add the audience and rule to it instead." >&2
      exit 1
    fi
    # The application's secret is only shown when it is created, so an earlier run's app is not reused.
    if [ -n "$(oci identity-domains apps list --endpoint "$DOMAIN" --filter 'displayName eq "lc-cloudsec-keyless"' \
      --query 'data.resources[0].id' --raw-output)" ]; then
      echo "An application named lc-cloudsec-keyless exists from an earlier run. Delete it in the identity domain (Integrated applications), then run this again." >&2
      exit 1
    fi

    # 2. The read-only group and policy, made as in "Required permissions" above
    GROUP=$(oci iam group list --compartment-id "$TENANCY" --name LimaCharlieCloudSec --query 'data[0].id' --raw-output)
    POLICY=$(oci iam policy list --compartment-id "$TENANCY" --name LimaCharlieCloudSec --query 'data[0].id' --raw-output)
    if [ -z "$GROUP" ] || [ -z "$POLICY" ]; then
      echo "Create the LimaCharlieCloudSec group and policy first" >&2; exit 1
    fi

    # Every read happens before anything is created, so a failed read never strands a secret.
    HOME_REGION=$(oci iam region-subscription list --tenancy-id "$TENANCY" \
      --query 'data[?"is-home-region"]|[0]."region-name"' --raw-output)

    # 3. The service user LimaCharlie signs in as (no password, no API key), in the group. An
    #    earlier run's user is reused.
    SVC_ID=$(oci identity-domains users list --endpoint "$DOMAIN" --filter 'userName eq "lc-cloudsec-keyless"' \
      --query 'data.resources[0].id' --raw-output)
    SVC_OCID=$(oci identity-domains users list --endpoint "$DOMAIN" --filter 'userName eq "lc-cloudsec-keyless"' \
      --query 'data.resources[0].ocid' --raw-output)
    if [ -z "$SVC_ID" ]; then
      SVC=$(oci identity-domains user create --endpoint "$DOMAIN" \
        --schemas '["urn:ietf:params:scim:schemas:core:2.0:User"]' --user-name lc-cloudsec-keyless \
        --description "LimaCharlie Cloud Security (keyless)" --ext-user-user '{"serviceUser": true}' \
        --query 'join(`" "`, [data.id, data.ocid])' --raw-output)
      read -r SVC_ID SVC_OCID <<< "$SVC"
    fi
    ADDED=$(oci iam group list-users --group-id "$GROUP" --all \
      --query "data[?id=='$SVC_OCID'] | [0].id" --raw-output)
    # A new identity domain user takes a few seconds to reach IAM: retry, then show the error.
    for TRY in 1 2 3 4 5 6 7 8 9 10; do
      [ -z "$ADDED" ] || break
      if oci iam group add-user --group-id "$GROUP" --user-id "$SVC_OCID" > /dev/null 2>&1; then ADDED=1; break; fi
      sleep 5
    done
    [ -n "$ADDED" ] || oci iam group add-user --group-id "$GROUP" --user-id "$SVC_OCID" > /dev/null

    # 4. The confidential application LimaCharlie exchanges its token through. Give it no app roles
    #    and no scopes: its secret then grants nothing without LimaCharlie's signed identity.
    APP=$(oci identity-domains app create --endpoint "$DOMAIN" \
      --schemas '["urn:ietf:params:scim:schemas:oracle:idcs:App"]' --display-name lc-cloudsec-keyless \
      --description "LimaCharlie Cloud Security (keyless token exchange)" \
      --based-on-template '{"value": "CustomWebAppTemplateId"}' --is-o-auth-client true \
      --client-type confidential --allowed-grants '["client_credentials"]' --active true \
      --query 'join(`" "`, [data.name, data."client-secret"])' --raw-output)
    read -r CLIENT_ID CLIENT_SECRET <<< "$APP"
    # The client secret is shown only once, so it is handed over now, before any later step can
    # fail: it goes to your clipboard, or is printed when there is no clipboard. Paste it into the
    # Client secret field in LimaCharlie.
    if command -v xclip > /dev/null && printf '%s' "$CLIENT_SECRET" | xclip -selection clipboard 2> /dev/null; then echo "Client secret:       copied to your clipboard"; else echo "Client secret:       $CLIENT_SECRET"; fi

    # 5. The trust: LimaCharlie's identity for this org only, mapped to the service user
    oci identity-domains identity-propagation-trust create --endpoint "$DOMAIN" \
      --schemas '["urn:ietf:params:scim:schemas:oracle:idcs:IdentityPropagationTrust"]' \
      --name "LimaCharlie Cloud Security" --type JWT --issuer https://accounts.google.com \
      --public-key-endpoint https://www.googleapis.com/oauth2/v3/certs --client-claim-name aud \
      --client-claim-values "[\"$AUDIENCE\"]" --oauth-clients "[\"$CLIENT_ID\"]" \
      --allow-impersonation true \
      --impersonation-service-users "[{\"rule\": \"email eq lc-cloudsec-oci-fed@legion-212720.iam.gserviceaccount.com\", \"value\": \"$SVC_ID\"}]" \
      --subject-type User --active true > /dev/null

    echo "Identity domain URL: $DOMAIN"
    echo "Client ID:           $CLIENT_ID"
    echo "Home region:         $HOME_REGION"

    )
    ```

To create the trust by hand, use these values:

| Trust setting | Value |
|---|---|
| Type | `JWT` |
| Issuer | `https://accounts.google.com` |
| Public key endpoint | `https://www.googleapis.com/oauth2/v3/certs` |
| Client claim name | `aud` |
| Client claim values | `urn:limacharlie:cloudsec:oci:<your organization ID>` |
| OAuth clients | The confidential application's client ID |
| Impersonation | On. Rule `email eq lc-cloudsec-oci-fed@legion-212720.iam.gserviceaccount.com`, mapped to the service user |
| Active | Yes |

!!! note "One trust per issuer"
    An identity domain holds one trust per issuer. If yours already has a trust
    for `https://accounts.google.com`, the script stops without changing
    anything. Add LimaCharlie's audience to that trust's client claim values and
    its rule to the impersonation rules instead.

An MSSP that connects one tenancy to several LimaCharlie organizations lists each
organization's audience in the same trust.

### Keyless provider record

```yaml
provider_type: oci
oci_auth_mode: keyless
oci_tenancy_id: "ocid1.tenancy.oc1..<unique-id>"
oci_domain_url: "https://idcs-<id>.identity.oraclecloud.com"   # copy it from the console, see below
oci_client_id: "<client ID>"
oci_region: us-ashburn-1                 # the tenancy HOME region
credentials: hive://secret/oci-keyless
```

Copy `oci_domain_url` from the identity domain's **Details** page, the Domain
URL field, exactly as the console shows it. In commercial realms it looks like
the value above. In government realms the host carries a region label, for
example
`https://idcs-<id>.us-langley-idcs-1.identity.oci.oraclegovcloud.com`. Both
forms are accepted. A trailing `:443` and a trailing `/` are fine too. The host
must belong to the realm of the tenancy's home region.

The secret is the confidential application's client secret:
`{"client_secret": "<secret>"}`. A keyless record has no `oci_user_id` or
`oci_fingerprint`. `oci_regions`, `oci_compartment_id` and the free tier rules
are the same as for an API key connection.

## Find the IDs

| Value | Where it is |
|---|---|
| **Tenancy OCID** | Profile menu → **Tenancy: `<name>`** → **OCID**. Starts with `ocid1.tenancy.` |
| **Home region** | The same Tenancy page, **Home region**. Use the region identifier, like `us-ashburn-1`, not the short key (`iad`). Identity data is only served from the home region |
| **User OCID** | **Identity & Security → Domains → Default domain → Users →** the scanner user. Starts with `ocid1.user.` |
| **Fingerprint** | Shown next to the API key on the user's **API keys** tab after you upload the key. 16 pairs of hex digits separated by colons |
| **Compartment OCID** | **Identity & Security → Compartments →** the compartment. Starts with `ocid1.compartment.` |

## Create the identity

<span id="console-path"></span>

=== "Web console"

    1. Sign in to the OCI console as a user who can administer IAM. Open
       **Identity & Security → Domains → Default domain → User management →
       Groups → Create group**. Name it `LimaCharlieCloudSec`.
    2. On the **Users** tab, choose **Create user**. Name it
       `lc-cloudsec-scanner` and add it to the `LimaCharlieCloudSec` group. OCI
       asks for an email address: use a mailbox your team reads. Then open the
       user, choose **Edit user capabilities**, and leave only **API keys**
       selected. The scanner needs no console password or other credential,
       and a user that can sign in to the console without MFA is itself a
       finding.
    3. Open **Identity & Security → Policies**, select the **root**
       compartment, and choose **Create policy**. Name it
       `LimaCharlieCloudSec`, switch to the manual editor, and paste the
       statements from [Required permissions](#required-permissions). For one
       compartment, paste the second variant with its OCID filled in.
    4. Open the scanner user, then **API keys → Add API key**. Choose
       **Generate API key pair**, download the **private key**, and keep the
       file. Select **Add**. OCI shows a configuration preview with the
       **fingerprint**. Copy it.
    5. Copy the **tenancy OCID**, **user OCID** and **home region** (see
       [Find the IDs](#find-the-ids)).
    6. In LimaCharlie's **Configuration** step, enter those values. In
       **Permissions**, use **New secret**, paste the contents of the private
       key file into **Private key**, and fill **Passphrase** only if the key
       has one. Then test and save the connection. Delete the downloaded
       private key file afterwards.

=== "OCI CLI"

    Use [OCI Cloud Shell](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/devcloudshellintro.htm),
    or install the OCI CLI and sign in with `oci session authenticate`. Confirm
    you are in the intended tenancy before you run these commands. Replace the
    placeholders with your tenancy OCID and an email address for the scanner
    user. OCI requires the email on tenancies that use identity domains, and it
    must be unique in the tenancy.

    ```bash
    [ -n "$ZSH_VERSION" ] && setopt interactive_comments
    # (zsh, the macOS default, runs pasted # lines as commands unless that option is on.)
    # Runs in a subshell ( ... ), so pasting it into a terminal is safe: a failed
    # step stops the subshell (never your shell) before empty values are printed.
    (
    set -euo pipefail

    # 1. Read-only group, dedicated user, the user in the group, and the user
    #    left with only its API key (no console password or other credentials)
    TENANCY="ocid1.tenancy.oc1..<unique-id>"
    SCANNER_EMAIL="<a mailbox your team reads>"
    GROUP=$(oci iam group create --compartment-id "$TENANCY" --name LimaCharlieCloudSec \
      --description "LimaCharlie Cloud Security (read-only)" --query 'data.id' --raw-output)
    USER_OCID=$(oci iam user create --compartment-id "$TENANCY" --name lc-cloudsec-scanner --email "$SCANNER_EMAIL" \
      --description "LimaCharlie Cloud Security scanner" --query 'data.id' --raw-output)
    oci iam group add-user --group-id "$GROUP" --user-id "$USER_OCID" > /dev/null
    oci iam user update-user-capabilities --user-id "$USER_OCID" \
      --can-use-console-password false --can-use-auth-tokens false \
      --can-use-customer-secret-keys false --can-use-smtp-credentials false \
      --can-use-db-credentials false --can-use-o-auth2-client-credentials false > /dev/null

    # 2. The read-only policy, in the ROOT compartment.
    #    lc-oci-policy.json is a JSON array of the statements from "Required
    #    permissions", one string per statement. The web app's Permissions
    #    step generates it with your compartment OCID filled in.
    oci iam policy create --compartment-id "$TENANCY" --name LimaCharlieCloudSec \
      --description "LimaCharlie Cloud Security (read-only)" \
      --statements file://lc-oci-policy.json > /dev/null

    # 3. API signing key. When asked for a passphrase, type N/A (twice) for
    #    none, or type one and keep it for the secret.
    oci setup keys --key-name lc-oci --output-dir .
    FINGERPRINT=$(oci iam user api-key upload --user-id "$USER_OCID" --key-file lc-oci_public.pem \
      --query 'data.fingerprint' --raw-output)
    HOME_REGION=$(oci iam region-subscription list --tenancy-id "$TENANCY" \
      --query 'data[?"is-home-region"]|[0]."region-name"' --raw-output)
    echo "User OCID:   $USER_OCID"
    echo "Fingerprint: $FINGERPRINT"
    echo "Home region: $HOME_REGION"
    )
    ```

    The web app's **Permissions** step shows this script for Linux, macOS and
    Windows (PowerShell), with your tenancy OCID and the policy filled in.

    The private key is `lc-oci.pem`. Store it as the
    [credentials secret](#create-the-credentials-secret), then delete
    `lc-oci.pem` and `lc-oci-policy.json` from the machine.

!!! warning "Only the Default identity domain is assumed"
    `oci iam group create` and `oci iam user create` create objects in the
    Default domain. If your users and groups live in another domain, create
    them there in the console and write the policy subject as
    `group '<DomainName>'/'LimaCharlieCloudSec'`.

## Create the credentials secret

The secret is JSON that holds the private key. `passphrase` is only for an
encrypted key.

```json
{"private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n", "passphrase": "<optional>"}
```

In the web app, **New secret** builds this for you: paste the PEM text, and fill
**Passphrase** only when the key has one.

For CLI setup, build the JSON from the key file with `jq`, so the line breaks
are escaped correctly. Put the passphrase, if any, in an environment variable
rather than on the command line.

```bash
# No passphrase. The key file is deleted only if every step of the pipeline succeeds.
( set -o pipefail
  jq -n --rawfile k lc-oci.pem '{private_key: $k}' \
    | jq -Rs '{secret: .}' \
    | limacharlie secret set --key oci-scanner --enabled ) \
  && rm -f lc-oci.pem

# With a passphrase in $OCI_KEY_PASSPHRASE:
( set -o pipefail
  jq -n --rawfile k lc-oci.pem '{private_key: $k, passphrase: env.OCI_KEY_PASSPHRASE}' \
    | jq -Rs '{secret: .}' \
    | limacharlie secret set --key oci-scanner --enabled ) \
  && rm -f lc-oci.pem
```

`jq -Rs` wraps the credential JSON into the secret record for stdin: the
equivalent of `limacharlie hive set --hive-name secret` with `{"secret": "<the
credential JSON as a string>"}`.

!!! danger "Key format"
    LimaCharlie reads an **RSA** private key in PEM form:

    - `-----BEGIN RSA PRIVATE KEY-----` or `-----BEGIN PRIVATE KEY-----`, with
      no passphrase. This is what the console's **Generate API key pair**
      downloads.
    - `-----BEGIN ENCRYPTED PRIVATE KEY-----` (encrypted PKCS#8), with its
      passphrase in `passphrase`. This is what `oci setup keys` writes when you
      give it a passphrase. LimaCharlie reads PBES2 encryption with PBKDF2
      (HMAC-SHA1 or HMAC-SHA256) or scrypt, and AES or 3DES. OpenSSL 3's
      default encrypted keys qualify.
    - An encrypted `-----BEGIN RSA PRIVATE KEY-----` that has a
      `Proc-Type: 4,ENCRYPTED` header, with its passphrase in `passphrase`.

    The `OCI_API_KEY` line that `oci setup keys` adds after the key can stay.
    An encrypted key with another scheme (PBES1, PBKDF2 with HMAC-SHA512, or
    ciphers such as Camellia) is refused: create the key with `oci setup keys`
    instead. Public keys, OpenSSH keys and EC keys are refused too.

## Create the provider record

In the wizard's **Configuration** step, enter the tenancy OCID, user OCID,
fingerprint and home region. **Regions to scan** and **Compartment OCID** are
optional. Then test and save.

The equivalent CLI configuration is below.

`provider.yaml`:

```yaml
provider_type: oci
oci_tenancy_id: "ocid1.tenancy.oc1..<unique-id>"
oci_user_id: "ocid1.user.oc1..<unique-id>"
oci_fingerprint: "12:34:56:78:9a:bc:de:f0:12:34:56:78:9a:bc:de:f0"
oci_region: us-ashburn-1                 # the tenancy HOME region
# oci_regions: [us-ashburn-1, eu-frankfurt-1]   # optional; omit = every subscribed region
# oci_compartment_id: "ocid1.compartment.oc1..<unique-id>"  # optional; omit = whole tenancy
credentials: hive://secret/oci-scanner
internal_domains: [example.com]
refresh: 6h
```

| Field | Required | Meaning |
|---|:--:|---|
| `oci_tenancy_id` | ✅ | The tenancy OCID, `ocid1.tenancy.…` |
| `oci_user_id` | API key | The scanner user's OCID, `ocid1.user.…` |
| `oci_fingerprint` | API key | The API key's fingerprint: 16 colon-separated hex bytes |
| `oci_region` | ✅ | The tenancy's **home** region identifier, like `us-ashburn-1` or `us-gov-ashburn-1` |
| `oci_regions` | | Allow-list of region identifiers to scan. Empty means every region the tenancy subscribes to. Each entry must be a subscribed region |
| `oci_compartment_id` | | Collect only this compartment's subtree. Empty, or the tenancy OCID, means the whole tenancy |
| `credentials` | ✅ | `hive://secret/<name>`, the secret above |
| `internal_domains` | | Your own email domains. Oracle users, in an identity domain or in IAM, whose email has any other domain are classified external, which external-access findings use. With no domains listed, no user is classified external |
| `oci_auth_mode` | | `api_key` (the default when empty) or `keyless`. See [Keyless connection](#keyless-connection) |
| `oci_domain_url` | keyless | The identity domain URL, as the console shows it on the domain's Details page: `https://idcs-<id>.identity.oraclecloud.com`, or in government realms `https://idcs-<id>.<region>-idcs-1.identity.oci.oraclegovcloud.com` |
| `oci_client_id` | keyless | The client ID of the confidential application the trust lists |

A keyless record takes `oci_domain_url` and `oci_client_id` instead of
`oci_user_id` and `oci_fingerprint`, and the hive refuses a record that mixes
them.

All `oci_*` fields are rejected on any other `provider_type`, and an unknown
field on the record is an error, as for every provider.

### Whole tenancy or one compartment

- **Whole tenancy** (paid plans). Leave `oci_compartment_id` empty. Every
  compartment is collected, in every subscribed region (or the ones in
  `oci_regions`).
- **One compartment.** Set `oci_compartment_id` to a compartment OCID. That
  compartment and the compartments inside it are collected. Use the
  [one-compartment policy](#one-compartment-policy-free-tier).
- **Free tier.** A connection covers **one compartment** and nothing inside it.
  `oci_compartment_id` is required and must be a compartment, not the tenancy.
  Saving a free-tier connection with an empty `oci_compartment_id`, or one set
  to the tenancy OCID, is rejected with an explanation. See [free tier and limits](../free-tier.md).

Resources your compartment depends on may live in another compartment, for
example a shared network compartment. On a one-compartment connection
LimaCharlie reads only the objects your instances and load balancers actually
use there (a subnet, a security list, an NSG, a VNIC), by their OCID, and never
the rest of that compartment. That works when your policy allows it: add the same
network statements for the compartment that holds them (for example `Allow group
LimaCharlieCloudSec to inspect all-resources in compartment id <network
compartment OCID>` and `read network-security-groups` there). When the policy does
not allow it, the instance or load balancer lists what could not be read, the
connection shows a "needs attention" entry naming the statement to add, and its
internet exposure is **unknown**, never "not exposed".

### Infrastructure as code

The provider record is a `cloudsec_provider` Hive record, so it deploys like any
other. The secret is created separately and is never synced to Git.

```bash
# 1. The secret, as above (oci-scanner).
# 2. The record, with an enabled flag:
limacharlie hive set --hive-name cloudsec_provider --key oci-prod \
  --oid $OID --input-file provider.yaml --enabled
```

Or as part of a `limacharlie sync` configuration, one entry per tenancy:

```yaml
hives:
  cloudsec_provider:
    oci-prod:
      data:
        provider_type: oci
        oci_tenancy_id: "ocid1.tenancy.oc1..<unique-id>"
        oci_user_id: "ocid1.user.oc1..<unique-id>"
        oci_fingerprint: "12:34:56:78:9a:bc:de:f0:12:34:56:78:9a:bc:de:f0"
        oci_region: us-ashburn-1
        credentials: hive://secret/oci-scanner
        refresh: 6h
      usr_mtd:
        enabled: true
```

Push it with `limacharlie sync push --config-file cloudsec.yaml
--hive-cloudsec-provider`. See
[Cloud Security API & IaC](../../8-reference/cloud-security-api-iac.md#hive-is-the-iac-surface)
for the sync flags and Git Sync.

## Verify

```bash
limacharlie cloudsec provider test --input-file provider.yaml
```

The report opens with the `config` check, and lists the `credential` check only
when it fails. Both are common to every provider and
[documented once in Provider Setup](index.md#the-two-checks-every-provider-reports-first).
The OCI-specific checks follow. Each optional check is one policy statement, and
its failure names the statement that looks missing.

| Check | Required | Meaning if it fails |
|---|:--:|---|
| `auth` | ✅ | OCI refused the signature. The user OCID, fingerprint and private key must belong to the same API key, and that key must be uploaded to that user. A key that works but fails here means the policy is missing or is not in the root compartment |
| `home_region` | ✅ | `oci_region` is not the tenancy's home region, an entry in `oci_regions` is not subscribed, or `inspect tenancies` is missing |
| `trust_binding` | ✅ | Keyless only: the trust has no client claim check, so it would admit any LimaCharlie organization (see [Troubleshooting](#troubleshooting)) |
| `compartment` | ✅ | Only with `oci_compartment_id`: the compartment is not an active compartment of this tenancy, or `inspect compartments` is missing |
| `compartment_tree` | ✅ | Only with `oci_compartment_id`: `inspect compartments` in the tenancy is missing, so the compartments inside it cannot be found |
| `compute` | — | `read instances` is missing: no instance inventory |
| `instance_pools` | — | `read instance-pools` is missing: instances show no pool |
| `network` | — | The `inspect all-resources` statement is missing: no VCNs, subnets, security lists or gateways |
| `network_security_groups` | — | `read network-security-groups` is missing: NSG rules are not read, and exposure through NSGs is not computed |
| `load_balancers`, `network_load_balancers` | — | The matching `read` statement is missing: no load balancers of that type |
| `web_app_firewalls` | — | `read waf-family` is missing: no web application firewall policies |
| `object_storage` | — | `read buckets` is missing: no bucket settings |
| `mysql` | — | `read mysql-instances` is missing |
| `container_engine` | — | `read cluster-family` is missing: no OKE clusters |
| `api_gateway` | — | `read api-gateways` is missing |
| `vault` | — | `read vaults`, `read keys` or `read secrets` is missing |
| `certificates` | — | `read leaf-certificates` is missing |
| `bastion` | — | `read bastion` is missing |
| `logging` | — | `read log-groups` is missing: flow-log and write-log checks stay unassessed |
| `notifications` | — | `read ons-topics` is missing |
| `vulnerability_scanning` | — | `read vss-family` is missing: no host vulnerabilities |
| `events` | — | `read cloudevents-rules` is missing: the CIS notification checks stay unassessed |
| `cloud_guard` | — | `read cloud-guard-config` is missing |
| `budgets` | — | `read usage-budgets` is missing |
| `iam_users` | — | `read users` is missing: no API key, MFA or credential-age data |
| `iam_groups` | — | `inspect groups` is missing: no groups or group membership |
| `iam_policies` | — | `inspect policies` is missing (see below): no effective permissions |
| `identity_domains` | — | `read domains` is missing |
| `image_pull` | — | `read repos` is not granted, so LimaCharlie cannot pull the images in your Container Registry. The policies on this page [leave it out on purpose](#what-we-never-read), so this check fails when the registry holds an image. No inventory is lost |
| `audit_activity` | — | The optional `read audit-events` statement is not granted: user activity stays unknown and changes wait for the periodic sweep (see [Optional: user activity](#optional-user-activity)) |

A failed optional check leaves that part of the inventory unobserved. It never
fails the sweep or deletes rows already collected. A control that needs the
unread data reports NOT_ASSESSED, not PASS.

## Regions and refresh

- LimaCharlie reads every region the tenancy is subscribed to, or only the ones
  in `oci_regions`. A region that is still being subscribed is skipped until it
  is ready.
- Identity data (users, groups, dynamic groups, identity domains) is read once,
  from the home region.
- OCI is collected by a periodic sweep, every `refresh` (default 6 hours). Use
  `sync_now` for an on-demand sweep.

### Near-real-time updates

With the optional `read audit-events` statement, LimaCharlie also follows changes
as they happen. No other setup is needed in your tenancy.

- Once a minute, LimaCharlie asks the audit log of each region for a summary of
  write calls: which compartments had a change, the kind of change and when.
  Reads, sign-ins and Kubernetes API calls of OKE clusters are left out. No audit
  record content is read (see [Optional: user activity](#optional-user-activity)).
- Each compartment with a change is collected again, and its findings update.
  OCI usually lists an audit event about a minute after the call, so a finding
  follows a change within a few minutes (about three and a half minutes on our
  test tenancy).
- A removal (a closed port, a deleted resource) is confirmed by a second check
  about five minutes after the first, so its finding closes a few minutes later
  than a new one opens. A resource that only seems gone for a moment is never
  removed.
- A change to users, groups or memberships also collects policies and
  memberships again.
- Without the statement, or if it is removed, LimaCharlie keeps the periodic
  sweep only. Adding the statement turns updates on within 15 minutes, with no
  change to the connection.

These changes still wait for the next sweep:

- Users, groups and dynamic groups themselves, container images and
  vulnerabilities.
- A compartment created since the last sweep.
- A change in one compartment that alters a fact on a resource of another
  compartment, such as a WAF, node pool, instance pool or notification
  subscription that serves a resource in another compartment.

## Government and sovereign realms

Oracle runs separate clouds, called realms, for governments and sovereign
customers. Each realm has its own regions, API domain and console. LimaCharlie
connects to a tenancy in any of them with the same steps, policy and record as a
commercial tenancy.

| Realm | Oracle's name | Regions | Console |
|---|---|---|---|
| `oc1` | Commercial | the public regions | `cloud.oracle.com` |
| `oc2` | US Government Cloud | `us-langley-1`, `us-luke-1` | `console.<region>.oraclegovcloud.com` |
| `oc3` | US Defense Cloud | `us-gov-ashburn-1`, `us-gov-chicago-1`, `us-gov-phoenix-1` | `console.<region>.oraclegovcloud.com` |
| `oc4` | UK Sovereign Cloud | `uk-gov-london-1`, `uk-gov-cardiff-1` | `console.<region>.oraclegovcloud.uk` |
| `oc10` | Australia Government and Defence | `ap-dcc-canberra-1` | `oc10.cloud.oracle.com` |
| `oc19` | EU Sovereign Cloud | `eu-frankfurt-2`, `eu-madrid-2` | `cloud.oracle.eu` |

Oracle's dedicated realms work the same way.

- **There is no realm setting.** The realm comes from the record. It is the
  third part of every OCID (`ocid1.tenancy.oc3..<unique-id>` is a US Defense
  Cloud tenancy), and every region belongs to exactly one realm.
- **Everything must be in one realm.** The tenancy, user and compartment OCIDs,
  `oci_region` and every `oci_regions` entry must be in the same realm. Saving a
  record that mixes realms fails, and the error names the realm and its
  regions. `oc2` and `oc3` share the `oraclegovcloud.com` domain, but they are
  different realms: a US Government Cloud tenancy cannot use a `us-gov-*`
  region.
- **Use the realm's own console.** Run the setup steps and the setup script in
  that realm. The OCI CLI picks the realm from the region.
- **The connection test names the realm.** The `auth` check reports the realm
  and the API domain it signed in to, for example
  `realm oc3 (US Defense Cloud), API domain oraclegovcloud.com`.
- **Console links** in LimaCharlie open the resource in its realm's console.
- **The identity domain URL can carry a region label.** Paste the Domain URL
  from the domain's Details page as the console shows it. In government realms
  it looks like
  `https://idcs-<id>.us-langley-idcs-1.identity.oci.oraclegovcloud.com`, and a
  `:443` at the end is fine. The URL must still end in the realm's domain, here
  `oraclegovcloud.com`, and the realm must match `oci_region`.
- **A service Oracle does not run in a region** is reported as not offered
  there. It is not an error, and LimaCharlie does not ask for a policy
  statement. The checks that need that service still run on the regions that
  offer it. If no region you scan offers it, they show as not assessed.

## CIS OCI Foundations benchmark

The `cis-oci-v3-1` framework covers the
[CIS Oracle Cloud Infrastructure Foundations Benchmark](https://www.cisecurity.org/benchmark/oracle_cloud)
v3.1.0. It lists all 54 recommendations: 44 automated, 6 partly automated and 4
manual.

```bash
limacharlie cloudsec compliance report --framework cis-oci-v3-1
```

- **Automated** controls are graded from what LimaCharlie reads.
- **Partly automated** controls can FAIL from what is read, but a PASS also
  needs your [attestation](../compliance.md#attest-a-manual-control). Without one
  they report NOT_ASSESSED.
- **Manual** controls are NOT_ASSESSED until you attest. Attestations count in
  [saved runs](../compliance.md#saved-runs), not in `compliance report`.
- A control whose data was not read, for example because a policy statement is
  missing, reports NOT_ASSESSED and names what was missing.

Two recommendations cannot be assessed with a read-only policy, so they never
report PASS from LimaCharlie alone:

- **Audit log retention** (365 days). Reading the audit configuration needs a
  permission no read-only verb grants.
- **API Gateway route authentication.** It lives in deployment specs, which the
  policy does not grant (see [What we never read](#what-we-never-read)).

CIS 1.16 (credentials unused for 45 days) is automated. It FAILs on a Console
user who has not signed in for 45 days, and on a user whose API keys signed no
call for 45 days. API key use comes from the audit log, so a PASS needs the
[optional activity statement](#optional-user-activity): every tenancy in the
report's scope must have read at least 45 days of audit log, in every region, in
its latest sweep. Without it, CIS 1.16 is NOT_ASSESSED (it names the missing
`oci_audit_activity` input), unless one of the two checks FAILs it. A report
scoped to compartments only, or a one-compartment connection, has no tenancy and
reads NOT_ASSESSED.

See [Compliance](../compliance.md) for how reports and scoped assignments work.

## Findings are scoped per compartment

Each OCI finding has the compartment of the resource it is about as its
account. The account filter, suppression rules (`account`), compliance
assignment scopes and the per-account rollups all use it:

| Finding about | Account |
|---|---|
| A resource (instance, bucket, NSG rule, database, …) | The compartment the resource is in |
| A compartment | That compartment |
| A user, group, dynamic group, identity provider or identity domain | The root compartment (the tenancy OCID) |
| An IAM policy | The compartment the policy is attached to |
| An attack path | The compartment of the path's entry, the exposed resource. A path from a web server in `App` to a bucket in `Data` belongs to `App`. A path that starts outside your tenancy, such as another tenancy's group, belongs to the first of your resources it reaches |
| Access by a public or external principal (`public-or-external-access-to-sensitive`, such as another tenancy's group admitted into yours) | No compartment, because the finding is about the principal, which is not one of your resources. Assignments scoped to a compartment include it, and account suppression rules do not match it |
| A rollup, such as default security lists | One finding per compartment |

When you move a resource to another compartment, its findings move with it on
the next sweep and keep their IDs. Events (`cloud_resource.*`) carry the same
account. In a compliance assignment scoped to a child compartment, a control
about IAM policies FAILs on a policy attached there. Otherwise it is
NOT_APPLICABLE, because policy inventory counts in the root compartment.

## Policy statements that are not evaluated

Effective permissions and identity attack paths come from your IAM policy text.
When a statement cannot be evaluated in full, LimaCharlie lists it rather than
guess what it grants. Examples are a resource type OCI does not document, or a
group that does not exist. The same report lists every `Endorse` statement that
lets one of your groups act in another tenancy. Those are not drawn as graph
edges, because the other tenancy is not collected.

The report is part of the tenancy's account record:

```bash
limacharlie cloudsec resource get "lcrn:1:<oid>:oci:account:<tenancy OCID>"
```

`oci_policy_report` holds the number of policies and statements read, then
`issues` (each statement with its policy, compartment and the reason it was
not evaluated) and `endorsements` (the group, the target tenancy, the actions
and any condition). When the report cannot be built, the record carries
`oci_policy_report_error` instead. The policy LimaCharlie asks you to create
produces no issues.

## Known gaps

- **Audit retention is not read.** It needs a permission no read-only verb
  grants. API key last use needs the optional activity statement.
- **Near-real-time updates need the optional statement.** Without
  `read audit-events`, changes are picked up by the periodic sweep. Some changes
  always wait for it (see [Near-real-time updates](#near-real-time-updates)).
- **Account rules name one compartment.** An `account` in an exclusion,
  suppression or compliance assignment that is a compartment OCID matches that
  compartment only, not the compartments inside it. The tenancy OCID matches
  only the root compartment. List every compartment you want to cover.
- **How internet exposure is decided.** Security-list and NSG rules are matched
  to instances, load balancers and databases by VCN and attachment. An instance
  or load balancer is internet-exposed only when all of these hold:
  - a rule admits the whole internet (`0.0.0.0/0` or `::/0`). For a load
    balancer, the rule must cover one of its listener ports;
  - its subnet's route table sends the internet to an internet gateway (or to a
    private IP, such as a firewall appliance). Routes to a NAT gateway, a service
    gateway, a DRG or a local peering gateway do not count;
  - if the admitting rule is stateless, an egress rule on the same resource
    also lets the answer out to the internet.

  When a subnet or route table cannot be read, the resource keeps its exposure.
  A load balancer's rules are checked only when the connection covers the whole
  tenancy, no collection exclusion can remove network rules, and all its subnets
  were read. Otherwise an active public load balancer with a listener counts as
  exposed.

  Databases are not judged by these checks. A database's internet exposure comes
  from its own settings: a public endpoint, and the access list that guards it.
  Inside the VCN, the same rules decide which instances can reach a database.

  Limits that can over-report, never hide: a more specific route that overrides
  part of an internet route is not considered, nor is an internet gateway that is
  turned off; one VNIC's route counts for every public IP of a multi-VNIC
  instance; lateral paths between resources do not check stateless return rules.
  The plaintext-listener finding on a public load balancer checks its routes but
  not its NSGs.
- **Dynamic groups.** An instance or function gets its dynamic groups from
  matching rules on its OCID, compartment and defined tags. A rule on anything
  else is not evaluated, and API
  gateways and other resource principals get no dynamic-group identity.
- **Identity domain sign-on policies** are not read, so "console MFA required"
  and the domain session timeout stay unknown. Per-user MFA is read.
- **Network Firewall policies** are not collected as rows yet, and Cloud
  Guard recipes and certificate authorities are not collected as rows.
- **Web application firewalls.** A load balancer shows whether a WAF is attached,
  and each WAF policy is collected as a row with its rule counts. "No WAF" is
  reported only when the connection reads the whole tenancy, because a firewall can
  sit in another compartment than its load balancer. A one-compartment connection
  that finds none leaves the answer unknown. Network load balancers cannot have a WAF.
- **Instance pools.** Instances that belong to an instance pool are grouped under
  it, like an auto-scaling group on AWS. Listing a pool's members needs the
  statement `Allow group LimaCharlieCloudSec to read instance-pools in tenancy` (or
  `in compartment id <OCID>`). Without it, instances show no pool and the
  connection asks for the statement.
- **Function configuration** is never read, so environment variables are not
  checked.
- **Container Registry image vulnerabilities** are not available for every image.
  Repositories and the images in them (digests and tags) are inventoried, but an
  image that the Vulnerability Scanning Service does not scan can have no
  vulnerability rows.
- **Vulnerabilities come from the Vulnerability Scanning Service.** A host it
  does not scan, because no host scan target covers it or the Oracle Cloud Agent's
  vulnerability scanning plugin is off, has no vulnerability rows.
- **Autonomous Databases on dedicated Exadata infrastructure** are listed, but
  their container database and Exadata settings are not read.
- **Data volume attachments are not read.** The policy keeps them out because
  they return the iSCSI CHAP secret, so a data volume does not show which
  instance it is attached to or whether that attachment encrypts in transit.
  Boot volumes do.
- **Pre-authenticated requests** are not collected yet.
- **Cross-compartment reads.** A boot volume attachment, key, secret or mount target
  in a compartment outside the connection's scope is not read. Network objects your
  instances and load balancers use are the exception, read by OCID when the policy
  allows it (see [whole tenancy or one compartment](#whole-tenancy-or-one-compartment)).

## Join sensors to OCI instances

Cloud Security can match a LimaCharlie sensor to the OCI instance it runs on, so
a finding on an instance links to the live endpoint and the other way around.
The sensor reads its instance OCID, compartment and region from the instance
metadata service (IMDSv2) and reports them when it connects. The collector
stores the same identity on the instance row.

!!! info "Coming in an upcoming sensor release"
    Reporting the OCI instance identity needs a sensor version that is not
    released yet. Until then, OCI instances are inventoried and checked, but no
    sensor resolves onto them. An unprotected-workload expectation in
    [CAASM](../caasm.md#the-three-kinds) would flag every OCI instance until the
    sensors report.

The join works with IMDSv2, which the sensor requests. An instance that has
IMDS disabled cannot report its identity.

## Troubleshooting

| `provider test` result | Cause | Fix |
|---|---|---|
| `auth` fails with "refused the signature" | The fingerprint, user OCID and key do not belong together, or the public key was uploaded to a different user | Check the **API keys** tab of the scanner user: its fingerprint must match `oci_fingerprint`, and the user OCID must match `oci_user_id` |
| `auth` fails with "the API key works, but the policy does not let this user read the tenancy" | The policy is missing, is not in the **root** compartment, or names a different group or domain | Create the policy in the root compartment and check the group name, and the domain in the subject |
| The credential check says the key is encrypted and the secret has no passphrase | The key has a passphrase and `passphrase` is empty | Add the passphrase to the secret |
| The credential check says the key is not readable | The key is an EC key, an OpenSSH key, a public key, or an encrypted key with a scheme LimaCharlie cannot read, or the passphrase is wrong | See [Key format](#create-the-credentials-secret) |
| `home_region` fails: "the tenancy's home region is … not …" | `oci_region` holds a subscribed region that is not the home region | Set `oci_region` to the home region. Limit regions with `oci_regions` |
| `home_region` fails: "the tenancy does not subscribe to …" | An `oci_regions` entry is not a subscribed region | Remove it, or subscribe the tenancy to that region |
| Saving the record fails: "… is a region of realm …, but oci_tenancy_id is a tenancy of realm …" | A region, or the user or compartment OCID, is from another realm than the tenancy | Use the regions and OCIDs of the tenancy's own realm. See [Government and sovereign realms](#government-and-sovereign-realms) |
| An optional check passes with "Oracle does not offer this service in `<home region>` …" | The connection test probes the home region, and Oracle does not run that service there | Nothing to fix. That service is read in the regions that offer it |
| Optional checks fail for a compartment-scoped policy | A `<compartment OCID>` placeholder was not replaced | Replace every placeholder with the compartment's OCID |
| A resource you expect is missing | It is in a compartment outside `oci_compartment_id`, in a region not in `oci_regions`, or the matching optional check failed | Run `provider test` and check which statement it names |
| Keyless: `auth` says the client secret or client ID is wrong | The secret does not belong to the client ID, or the application is not active | Check the application's client ID and secret, and that it is activated |
| Keyless: `auth` says there is no trust for issuer `https://accounts.google.com` | The trust is missing, or it is in another identity domain than `oci_domain_url` | Create the trust in the domain of `oci_domain_url` |
| Keyless: `auth` says the trust does not admit this organization | The trust's OAuth clients do not list the client ID, or its client claim values do not list this organization's audience | Add the client ID and the audience `urn:limacharlie:cloudsec:oci:<organization ID>` |
| Keyless: `auth` says there is no impersonation rule for LimaCharlie | The rule names another identity | Set the rule to `email eq lc-cloudsec-oci-fed@legion-212720.iam.gserviceaccount.com` |
| Keyless: `trust_binding` fails | The trust has no client claim check, so it would admit any LimaCharlie organization | Set client claim name `aud` and list only your organization's audience |
| Keyless: `auth` says the identity domain belongs to another tenancy | `oci_domain_url` is a domain of another tenancy than `oci_tenancy_id` | Use a domain of this tenancy |
| Keyless: `auth` says the policy does not let the service user read the tenancy | The service user is not in `LimaCharlieCloudSec`, or the policy is missing | Add the service user to the group |
| Identity data is missing or stale | An API key and policy can take a few minutes to take effect after you create them | Retry the test after a few minutes |
