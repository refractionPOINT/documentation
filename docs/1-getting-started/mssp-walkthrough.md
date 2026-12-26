# So You Want to Start an MSSP — A LimaCharlie Walkthrough

This is the article we wish someone had handed us on day one of building a managed security service on LimaCharlie. It is opinionated on purpose: LimaCharlie gives you a lot of moving parts, and a new MSSP can spend weeks deciding things that should take an afternoon. The structure below works. You can absolutely deviate — but if you don't have a strong reason to, follow it.

The goal of this walkthrough is to get you from "I have a LimaCharlie account" to "I have a defensible, multi-tenant, infrastructure-as-code MSSP capable of onboarding a new customer in under an hour, with detection coverage, alerting, case management, AI assistance, and a working IaC export." It is a self-serve POC and a feature tour at the same time — read it linearly the first time, then jump back to the sections you need.

We'll use a fictional MSSP called **Northwind Security** with three sample customers — `ACME` (a 200-seat manufacturing company on Windows + M365), `Globex` (a 60-seat fintech on AWS + Linux + Okta), and `Initech` (a 30-seat law firm on Macs + Google Workspace) — to keep examples concrete.

What this article assumes:

- You have signed up at [app.limacharlie.io](https://app.limacharlie.io). The first two sensors are free; everything in this walkthrough can be done either inside the free tier or with a small amount of pay-as-you-go usage. For prices, see the [pricing page](https://limacharlie.io/pricing); this article describes how each thing is billed, not what it costs.
- You have a billing domain (the email domain your team uses, e.g. `@northwindsec.com`). LimaCharlie's [Unified Billing](../7-administration/billing/options.md#unified-billing) ties tenants together by that domain, so use real company addresses for your operators, not personal ones.
- You can run shell commands locally and have a place to keep a private Git repository (GitHub, GitLab, Bitbucket — anything that supports SSH deploy keys).

What this article is *not*:

- A reference manual. The doc tree under [Sensors](../2-sensors-deployment/index.md), [Detection & Response](../3-detection-response/index.md), [Integrations](../5-integrations/index.md), [Administration](../7-administration/index.md), and [Reference](../8-reference/index.md) is the reference manual. We link out to it everywhere.
- A list of every feature. LimaCharlie has many features that are great for some MSSPs and irrelevant for others. When this walkthrough doesn't mention a thing, that doesn't mean it's bad — it means it's optional for the first 90 days.
- A product-by-product deployment guide. This article is about running a service on top of the platform. For the products one by one, see [Recommended Deployment for MSSPs](mssp-deployment/index.md).

The whole article is roughly a day of focused work end-to-end. If you do it for real on a friendly first customer, you'll come out the other side with a real production MSSP environment.

## Running it day to day

The parts below build the service in the order you set it up. Once it is running, most questions are "how do I operate this", and the answers are spread across parts. This is the map:

| When you need to... | Go to |
| --- | --- |
| Onboard a new customer | The one-page checklist in Part 18, the onboarding script in [Part 10](#automate-the-new-customer-onboarding), and the smoke test in Part 17. |
| Change something for one customer or for all of them | Edit the Git repository, merge, and let Git Sync apply it to each org that includes the changed file: Part 15 and the [Git Sync tutorial](mssp-iac-tutorial.md). This includes Email Security, Cloud Security and, once it is available, Host Posture config. Nothing is changed by hand in a customer org. |
| Tune detections that are too noisy | Replay, false-positive rules and rule tests in Part 6, then the quarterly false-positive review in [Part 16](#feedback-loop-on-detection-quality). |
| Keep costs predictable | Usage Alerts on output volume, Sensor Cull and sleeper mode in Part 16, and what you ingest in [Part 5](#adapters-logs-cloud-saas-third-party-edr). |
| Review who has access | The quarterly check in [Part 10](#verify-access-on-a-cadence). |
| Add or remove a staff member | Organization Groups in [Part 10](#the-five-organization-group-baseline); the identity provider does the rest ([Part 2](#enable-strict-sso-on-your-domain)). |
| Offboard a customer | [Organization Lifecycle](../7-administration/org-lifecycle.md#offboarding-a-customer-organization): export, uninstall the agents, delete the org. |

---

## Part 1 — The mental model before you click anything

LimaCharlie hands you a small set of primitives that, once you internalize them, explain every UI screen and every API endpoint. Spend ten minutes here. It will save you days.

### The five primitives

| Primitive | What it is | Where it lives |
| --- | --- | --- |
| **Organization** (a.k.a. **tenant**, or **org**) | A fully isolated unit: its own sensors, rules, data, billing, audit log. One org has one OID (a UUID). | The thing you create when you click "Create Organization". |
| **Sensor / Adapter** | The thing that produces events. Sensors are EDR agents on hosts; adapters are connectors that ingest logs from cloud / SaaS / third-party security tools. Both stream events into the org. | [Sensors](../2-sensors-deployment/index.md), [Adapters](../2-sensors-deployment/adapters/index.md). |
| **D&R Rule** | A `detect:` block + `respond:` block in YAML. If `detect` matches an event, `respond` runs. This is the entire automation engine. | [D&R Rules](../3-detection-response/index.md). |
| **Hive** | The platform's typed key-value store. Each "kind" of configuration lives in its own hive: `dr-general` (your rules), `dr-managed` (rules managed by extensions such as Soteria), `secret`, `lookup`, `query`, `yara`, `ai_agent`, `fp` (false positives), `extension_config`, etc. Everything you configure ends up as a record in some hive. | [Config Hive](../7-administration/config-hive/index.md). |
| **Output** | A continuous stream of one data type (usually `event`, `detect`, `audit` or `deployment`) to an external destination — Splunk, S3, BigQuery, Slack, Teams, syslog, etc. | [Outputs](../5-integrations/outputs/index.md). |

### The four data structures

Every event in LimaCharlie flows through one of four streams. Knowing them by reflex makes everything else click.

| Stream | What | Volume | Where it goes |
| --- | --- | --- | --- |
| `event` | Real-time telemetry from sensors and adapters. Two top-level objects: `routing` (sensor metadata) and `event` (event-specific data). | High | SIEM, data lake, S3 |
| `detect` | Detections produced when a D&R rule's `detect:` matches. Inherits the event's `routing` plus adds `cat`, `priority`, `detect_id`, `detect_data`. | Low–medium | SIEM, SOAR, IR, Cases |
| `audit` | Platform management actions (user added, rule changed, output created, secret rotated). Flat object with `oid`, `ts`, `ident`, `entity`. | Low | Compliance archive |
| `deployment` | Sensor enrollments, cloned or deleted sensors that connect, sensor crashes, exhausted quotas, and cloud adapter or output failures. | Very low | Asset management |

A real-world `event` payload looks like this:

```json
{
  "routing": {
    "oid": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd",
    "sid": "bb4b30af-aaaa-aaaa-aaaa-f014ada33345",
    "event_type": "NEW_PROCESS",
    "event_time": 1656959942437,
    "event_id": "8cec565d-14bd-4639-a1af-4fc8d5420b0c",
    "hostname": "ACME-WS-014",
    "ext_ip": "203.0.113.45",
    "int_ip": "10.0.1.25",
    "tags": ["workstation", "prod"]
  },
  "event": {
    "FILE_PATH": "C:\\Windows\\System32\\cmd.exe",
    "COMMAND_LINE": "cmd.exe /c whoami",
    "PROCESS_ID": 4812,
    "USER_NAME": "Administrator",
    "PARENT": {
      "FILE_PATH": "C:\\Windows\\explorer.exe",
      "PROCESS_ID": 2156
    }
  }
}
```

A D&R rule that matches it (and the resulting `detect` record) looks like this:

```yaml
detect:
  event: NEW_PROCESS
  op: contains
  path: event/COMMAND_LINE
  value: whoami

respond:
  - action: report
    name: whoami-execution
    metadata:
      level: low
```

Resulting `detect` record (the same `routing` carried through, the matching event copied into `detect`, plus added classification metadata):

```json
{
  "cat": "whoami-execution",
  "source": "8cbe27f4-aaaa-aaaa-aaaa-138cd51389cd.7d23bee6-aaaa-aaaa-aaaa-c8e8cca132a1.bb4b30af-aaaa-aaaa-aaaa-f014ada33345.10000000.2",
  "routing": { /* same as event */ },
  "detect": { "routing": { /* same as event */ }, "event": { /* the event payload */ } },
  "detect_id": "f1e2d3c4-aaaa-aaaa-aaaa-123456789abc",
  "detect_mtd": { "level": "low" }
}
```

If you can read those three objects fluently you can read every example in this article.

### The opinionated mental model

Every MSSP customer = **exactly one organization**. Don't share orgs across customers, don't try to sub-divide a customer into multiple orgs unless they have hard data-residency or legal-entity reasons. Customer-as-tenant is the architectural unit you will base every other decision on.

Your *staff* don't get permissions per-customer; they get permissions through **Organization Groups** that contain N customer orgs. You'll have a handful of groups by job function (administrators, analysts, viewers, auditors, and a break-glass group for incident responders; see Part 10) and you'll add every new customer org to each relevant group at onboarding time. After that, staff onboarding/offboarding is a one-line operation.

Every config that matters is **a YAML file in a Hive**. The Infrastructure extension reads/writes those files; the Git Sync extension applies the config types you enable from a Git repository to every org that includes them (Part 15 lists the few records that stay out of Git because they hold credentials). If you treat that Git repo as the source of truth from day one, you'll never have to "figure out" what's deployed where — you read the repo.

That's the model. The rest of this article is filling it in.

---

## Part 2 — Day 0: accounts, regions, and billing

### Pick one region and stick with it for now

When you create an organization, the region (e.g. `usa`, `europe`, `india`) is **permanent**. Pick the region that matches the majority of your customers' data-residency expectations. If you'll have customers in both EU and US, that's fine — you'll just create their orgs in different regions. The CLI and the web app handle multi-region transparently; cross-region operations are normal.

For Northwind Security in our worked example, we'll put everything in `usa` for simplicity.

### Create your "control" organization first

Before you create any customer org, create one organization that will be your **internal control plane**. Call it something obvious like `northwind-control`. This org:

- Is *not* a customer tenant. No customer EDR sensors land here.
- Holds your IaC templates, your demo data, your training material, your `ai_agent` definitions, your shared `lookup` records, your shared YARA rules.
- Is the org you point Git Sync at first, before you replicate to customers.
- Is the place where your staff can experiment without touching customer data.

Creating this org puts you on the free tier (2 sensor quota). That's enough to validate everything in this walkthrough end-to-end — no credit card required until you scale beyond two real EDR sensors or enable a paid extension.

### Decide on Unified Billing now

If your team's emails all share a domain, opt into [Unified Billing](../7-administration/billing/options.md#unified-billing) immediately. With it, every customer org under your billing domain rolls up into one monthly invoice — paid by ACH or one card — and your billing cycle is the same across tenants. Without it, every customer org is its own billing relationship with its own credit card and its own cycle. **Set up Unified Billing before you onboard your first customer.** Migrating later is a support ticket, not a self-serve operation.

### Understand how you're billed

LimaCharlie's pricing is usage-based across two main axes:

- **EDR endpoints** — flat per-endpoint per-month ([[price:edr]] list price), all telemetry included, with one year of Insight retention bundled in by default.
- **External telemetry** (everything from adapters: M365, Okta, CloudTrail, etc.) — standard sources are metered on the bytes received and billed once at ingestion in organization-level GB blocks ([[price:telemetry]] per GB at list price), with one year of retention included by default. A source on a subscription plan follows that plan.

A few helpful order-of-magnitude estimates so you can quote customers credibly:

| Source | Small (≤100 endpoints) | Medium (100–500) | Large (500+) |
| --- | --- | --- | --- |
| AWS CloudTrail | 0.5–2 GB/day | 2–10 GB/day | 10–50 GB/day |
| Azure / GCP combined | 1–3 GB/day | 4–15 GB/day | 20–80 GB/day |
| Identity (Okta / Entra / Duo) | 0.2–1 GB/day | 1–5 GB/day | 5–20 GB/day |
| Email / collab (M365 / Workspace / Slack) | 0.3–1.5 GB/day | 1.5–8 GB/day | 8–35 GB/day |
| Network / firewall / IDS | 2–10 GB/day | 10–55 GB/day | 55–290 GB/day |
| Third-party EDR / EPP logs (CrowdStrike, Defender, etc.) | 1–5 GB/day | 5–25 GB/day | 25–100 GB/day |
| **Typical total** | **5–25 GB/day** | **25–140 GB/day** | **140–500 GB+/day** |

See [Estimating Data Ingestion](../7-administration/billing/data-estimation.md) for the up-to-date detail. Three rules of thumb that always pay off:

1. **Start with identity + cloud + EDR.** Highest signal, lowest volume.
2. **Filter at the source.** Don't ingest "all firewall traffic" — ingest "denies + threat-tagged + anomalous". The customer's firewall is almost always the noisiest source.
3. **Use the [Usage Alerts extension](../5-integrations/extensions/limacharlie/usage-alerts.md) (covered in Part 16)** to fire a detection when output data, artifact downloads or replay events cross a threshold, and review ingestion in each org's Billing & Usage page.

### Enable Strict SSO on your domain

Before you invite a single staff member, enable [Strict SSO Enforcement](../7-administration/access/sso.md#strict-sso-enforcement) on `@northwindsec.com`. This forces every authentication from your domain through your IdP (Okta / Entra / Google Workspace / etc.), which means: when an analyst leaves, disabling them in your IdP locks them out of every customer org instantly. This is the single most impactful access-control control you can apply. Do it on day zero, while you only have one user (you), so you can prove the flow works before relying on it.

Strict SSO disables login+password, GitHub auth, and Microsoft auth for users on your domain — they go through your IdP only. It works on `app.limacharlie.io` and any custom-branded portal.

---

## Part 3 — The control-org bootstrap

In the control org, do the following one-time setup. You'll get value from each of these immediately, and they'll be the foundation for every customer onboarding to come.

### Install the CLI and authenticate

```bash
pip install limacharlie
limacharlie auth login --oauth
```

`auth login --oauth` signs you in through your browser (Google or Microsoft) and stores the credentials in `~/.limacharlie.d/config.yaml`. Add `--no-browser` on a headless machine to get the URL printed instead; over SSH, sign in on your own computer and paste the address the browser ends up on back into the terminal (see [Sign in on a remote computer](../6-developer-guide/cli-quickstart.md#sign-in-on-a-remote-computer)). For scripts and CI, log in with an Organization API key instead: `limacharlie auth login --oid <OID> --api-key <KEY>`, or set the `LC_OID` and `LC_API_KEY` environment variables. Organization keys are scoped to a single org and a specific permission set — not to your user — which is the right default for automation. See [API Keys](../7-administration/access/api-keys.md) for the full pattern.

Confirm it works:

```bash
limacharlie auth whoami            # who you are authenticated as
limacharlie auth list-orgs         # orgs you can reach
limacharlie auth use-org <OID>     # make one the default for later commands
limacharlie sensor list            # in the control org, returns an empty list for now
```

### Create a baseline Organization API key for automation

Eventually you'll have webhooks, CI scripts, and automation calling the API on behalf of an organization. Use an Organization API key for those, never a user API key — the permission scope is narrower and the key dies with the org, not with the human.

With the CLI, pass the permissions as a comma-separated list. `--store-secret` writes the new key straight into the `secret` hive, because the key value is only shown once:

```bash
limacharlie api-key create --name automation-readonly \
  --permissions "org.get,sensor.list,sensor.get,dr.list,insight.det.get,insight.evt.get,investigation.get" \
  --store-secret automation-readonly-key
```

The same call over REST takes form fields, not JSON: `key_name` and a comma-separated `perms`. Seeing the REST shape is useful when you build the call into your own tooling:

```bash
curl -X POST "https://api.limacharlie.io/v1/orgs/$YOUR_OID/keys" \
  -H "Authorization: Bearer $LC_JWT" \
  -d "key_name=automation-readonly" \
  -d "perms=org.get,sensor.list,sensor.get,dr.list,insight.det.get,insight.evt.get,investigation.get"
```

Creating keys needs the `apikey.ctrl` permission, and `--store-secret` also needs `secret.set`.

To exchange an API key for a JWT (everything in LimaCharlie speaks JWT-Bearer):

```bash
# Organization-scoped JWT (the most common case)
curl -X POST "https://jwt.limacharlie.io" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "oid=$YOUR_OID&secret=$YOUR_API_KEY"
```

The JWT is valid for one hour; cache it and refresh on a 401. The CLI and SDKs handle this for you.

A couple of useful flairs for advanced cases:

- `orchestration-key[bulk]` — for high-volume API call workloads.
- `integration-key[segment]` — segment isolation, the key only sees its own resources.

### Create your first Hive Secret

You'll be storing secrets (Anthropic API keys, GitHub deploy keys, third-party tokens, output credentials) in the [Hive `secret`](../7-administration/config-hive/secrets.md) namespace. Even before you need one, prove it works:

```bash
limacharlie secret set --key example-secret --value "test-value" --enabled
limacharlie secret list --metadata-only
limacharlie secret delete --key example-secret --confirm
```

`--value` puts the secret in your shell history, so use it for this test only. For real credentials, pipe the value in from stdin or point `--input-file` at a YAML file containing `secret: <value>`. `--enabled` activates the record; new hive records are disabled by default in most hives. `secret list --metadata-only` lists names without returning the values.

Anywhere a config field would normally take a credential, you'll instead use the syntax `hive://secret/<name>`. This means rules, outputs, and adapter configs **never** contain a literal credential — they contain a reference. That's the only way an IaC repo of these configs can be committed to Git without leaking.

### Subscribe to the standard MSSP extension kit

In the [Marketplace](https://app.limacharlie.io/add-ons), subscribe (in the control org first; you'll repeat per customer) to:

| Extension | Why every MSSP wants it |
| --- | --- |
| [Infrastructure](../5-integrations/extensions/limacharlie/infrastructure.md) | IaC machinery — fetch / push / dry-run / selective sync. |
| [Git Sync](../5-integrations/extensions/limacharlie/git-sync.md) | Applies a Git repository to an org (pull) and exports an org to Git (push). The recommended way to run IaC. |
| [Cases](../5-integrations/extensions/limacharlie/cases.md) | Case queue, SLA timers, investigation evidence, reporting. |
| [Exfil](../5-integrations/extensions/limacharlie/exfil.md) | Tune what events sensors send (volume / cost control). |
| [Lookup Manager](../5-integrations/extensions/limacharlie/lookup-manager.md) | Auto-refresh threat-feed lookups. |
| [Usage Alerts](../5-integrations/extensions/limacharlie/usage-alerts.md) | Bill-runaway protection. |
| [Sensor Cull](../5-integrations/extensions/limacharlie/sensor-cull.md) | Auto-remove stale sensors. |
| [Artifact](../5-integrations/extensions/limacharlie/artifact.md) | Collect Windows Event Logs, Mac Unified Logs, PCAPs. |
| [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md) | Guarantee a sensor command runs when the sensor next checks in. |

Five minutes of clicking. Part 15 and the [Git Sync tutorial](mssp-iac-tutorial.md) turn them into code.

---

## Part 4 — Designing the customer-org template

You will onboard customers many times. Every onboarding should produce a tenant that's already 90% configured. The way to make that happen is to define one **template org configuration**, in YAML, that Git Sync applies to every new customer org on creation.

The template comprises:

1. **Connectivity primitives**: installation keys (one per environment / role).
2. **Adapter scaffolding**: the cloud/SaaS/identity adapters every customer is likely to want.
3. **Detection coverage baseline**: a curated set of D&R rules + subscriptions to managed rulesets.
4. **Alerting**: Cases extension config, Slack/Teams/PagerDuty webhooks, severity & SLA mapping.
5. **Outputs**: forward `detect` to the customer's SIEM (or yours); forward `audit` to long-term storage.
6. **Cost guardrails**: usage alerts, sensor cull, sleeper defaults.
7. **AI agent definitions**: triage / investigation / responder agent configs with empty per-customer credentials.
8. **Saved query library**: baseline hunts that ship with every customer.
9. **Lookup feeds**: Tor exit nodes, AlienVault reputation, etc.

We'll build each of these in the next several sections. Keep in mind: at this point you are configuring the *control* org so the configurations exist as records you can later export and replicate. You are not yet onboarding a customer.

---

## Part 5 — What to connect in (telemetry)

Telemetry is the foundation. You can't write detections — let alone offer detection-and-response services — without it. LimaCharlie has two kinds of telemetry sources, both of which produce events flowing into the same `event` stream.

### EDR sensors (endpoints)

The LimaCharlie sensor runs on Windows, macOS, Linux, ChromeOS, and via browser extensions on Chrome and Edge. Feature parity is high across desktop OSes. Install via [Installation Keys](../2-sensors-deployment/installation-keys.md) — one key per role, **with role tags baked in**:

```bash
# server-class hosts: all production servers
limacharlie installation-key create \
  --description "Production servers" --tags "server,prod"

# workstation-class hosts: knowledge-worker machines
limacharlie installation-key create \
  --description "Workstations" --tags "workstation"

# VIP hosts: executives, on-call, devs with prod access
limacharlie installation-key create \
  --description "VIP" --tags "vip"

# pre-deployed sensors held in sleeper mode
limacharlie installation-key create \
  --description "Sleeper / pre-deployed" --tags "lc:sleeper"
```

Tags are sticky — anything installed with that key inherits the tags forever. Your D&R rules and Exfil profiles will key off these tags (`vip` sensors get more aggressive collection; `server` sensors get FIM on `/etc/`).

For ACME, our 200-seat customer, we'll create three keys: `acme-server`, `acme-workstation`, `acme-vip`. The IaC version of those (which is what actually ships in the template) is:

```yaml
version: 3
installation_keys:
  acme-server:
    tags: [server, prod]
  acme-workstation:
    tags: [workstation]
  acme-vip:
    tags: [vip, workstation]
```

The name of each key in the file (`acme-server`) becomes its description in the org, and it is how later pulls find the key again.

#### Windows install (interactive)

```batch
:: Run as Administrator
rphcp.exe -i YOUR_INSTALLATION_KEY_GOES_HERE
```

#### Windows install (silent MSI for SCCM/Intune/GPO)

```batch
msiexec /i "C:\Downloads\hcp_win_x64.msi" /qn ^
  INSTALLATIONKEY="YOUR_INSTALLATION_KEY_GOES_HERE"
```

#### Windows install (self-contained PowerShell)

This is the one to send to customer IT — it auto-detects architecture, downloads the right installer, installs silently, and verifies the service is running:

```powershell
#Requires -RunAsAdministrator
param([Parameter(Mandatory=$true)][string]$InstallationKey)

$CpuArch = (Get-CimInstance -ClassName Win32_Processor).Architecture
$Arch = switch ($CpuArch) {
    0  { "32" }
    9  { "64" }
    12 { "arm64" }
    default { if ([Environment]::Is64BitOperatingSystem) { "64" } else { "32" } }
}

$InstallerUrl  = "https://downloads.limacharlie.io/sensor/windows/$Arch"
$InstallerPath = Join-Path $env:TEMP "rphcp.exe"

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri $InstallerUrl -OutFile $InstallerPath -UseBasicParsing
Start-Process -FilePath $InstallerPath `
  -ArgumentList "-i", $InstallationKey -Wait -NoNewWindow

$service = Get-Service -Name "rphcpsvc" -ErrorAction SilentlyContinue
if ($service -and $service.Status -eq "Running") {
    Write-Host "OK: LimaCharlie sensor installed and running." -ForegroundColor Green
} else {
    Write-Host "WARN: service may not be running; check manually." -ForegroundColor Yellow
}
```

#### Linux install (Debian / Ubuntu)

```bash
# Interactive
sudo dpkg -i limacharlie.deb
# or
sudo apt install ./limacharlie.deb

# Silent / scripted
echo "limacharlie limacharlie/installation_key string $INSTALLATION_KEY" \
  | sudo debconf-set-selections \
  && sudo apt install ./limacharlie.deb -y

# Uninstall
sudo apt remove limacharlie
```

#### Linux install (raw binary, init.d / non-deb distros)

```bash
wget https://downloads.limacharlie.io/sensor/linux/64 -O /tmp/lc_sensor
chmod +x /tmp/lc_sensor
sudo /tmp/lc_sensor -d $INSTALLATION_KEY
# Or via env var:
sudo LC_INSTALLATION_KEY=$INSTALLATION_KEY /tmp/lc_sensor -d -
```

#### macOS install

```bash
# Intel: https://downloads.limacharlie.io/sensor/mac/64
# Apple Silicon: https://downloads.limacharlie.io/sensor/mac/arm64
chmod +x lc_sensor
sudo ./lc_sensor -i $INSTALLATION_KEY

# macOS will prompt the user to approve the system extension and the
# network filter, then to grant Full Disk Access, in System Settings.
# All three are needed. Document this step in your customer
# onboarding email — it's the #1 cause of "the sensor isn't seeing
# anything" tickets.

# Verify:
sudo launchctl list | grep com.refractionpoint.rphcp
```

For larger customers, ship via [Jamf](../2-sensors-deployment/endpoint-agent/macos/jamf.md) or [Intune](../2-sensors-deployment/enterprise-deployment/intune.md). Send the customer's IT a short doc that contains the PowerShell or shell snippet plus your installation key — that's the entirety of the customer-side work.

### Sleeper-mode pre-deployment — the MSSP cheat code

The `lc:sleeper` tag pattern above is worth its own paragraph. A sleeper sensor stops its normal telemetry collection and is billed only for its connected time ([[price:sleeper]] per 30 days at list price) while it stays installed, which is a small fraction of a full endpoint. Sleeper mode needs billing enabled on the org first. Your customer's IT team can roll the agent out to thousands of machines now. When you need real telemetry from a subset, raise the quota, then remove the tag through the console or the API. The sensors resume normal operation within about 10 minutes. That wake-up time counts against any incident-response SLA, so confirm telemetry is arriving before you start the clock. A dormant sensor collects nothing, so a D&R rule on host telemetry cannot be the thing that wakes it.

End-to-end sleeper flow:

1. Create the customer's org. Set Quota to 3 to enable billing.
2. Create an installation key with the `lc:sleeper` tag.
3. Customer's IT installs the agent on every endpoint they want to pre-deploy.
4. Sensors enter sleeper mode within about 10 minutes of connecting. Each one is billed for connected time only.
5. When an incident happens: raise the quota to cover the N sensors you want awake, remove the `lc:sleeper` tag from them, wait up to 10 minutes, and confirm telemetry is arriving.
6. When done, re-tag `lc:sleeper`, drop quota back. Costs revert.

Sleeper changes don't touch the binary on disk — only the in-memory profile changes. No reboot needed. While in sleeper mode, things like YARA scans (which require process memory access) are paused.

See [Sleeper Mode](../2-sensors-deployment/endpoint-agent/sleeper.md) for the full mechanics. Build the sleeper-deploy path into your customer onboarding documentation; do not save it for "advanced users".

### Adapters (logs, cloud, SaaS, third-party EDR)

Anything that's not a LimaCharlie sensor lands via an [Adapter](../2-sensors-deployment/adapters/index.md). The catalogue is large; the ones an MSSP almost always wants on a customer's first day:

| Customer asset | Adapter | Notes |
| --- | --- | --- |
| Microsoft 365 mailboxes | [Microsoft 365](../2-sensors-deployment/adapters/types/microsoft-365.md) | Audit, login, file-share events. |
| Identity provider | [Okta](../2-sensors-deployment/adapters/types/okta.md), [Microsoft Entra ID](../2-sensors-deployment/adapters/types/microsoft-entra-id.md), or [Duo](../2-sensors-deployment/adapters/types/duo.md) | This is where your account-takeover detections live. |
| Cloud control plane | [AWS CloudTrail](../2-sensors-deployment/adapters/types/aws-cloudtrail.md), [Azure Event Hub](../2-sensors-deployment/adapters/types/azure-event-hub.md), [GCP Pub/Sub](../2-sensors-deployment/adapters/types/google-cloud-pubsub.md) | Customers running in a public cloud — connect this on day 1. |
| Google Workspace | [Google Workspace](../2-sensors-deployment/adapters/types/google-workspace.md) | Same role as M365 for non-Microsoft shops. |
| Existing EDR | [CrowdStrike](../2-sensors-deployment/adapters/types/crowdstrike.md), [Defender for Endpoint](../2-sensors-deployment/adapters/types/microsoft-defender.md), [SentinelOne](../2-sensors-deployment/adapters/types/sentinelone.md), [Carbon Black](../2-sensors-deployment/adapters/types/carbon-black.md), [Sophos](../2-sensors-deployment/adapters/types/sophos.md) | Customer already has an EDR? Don't fight it — ingest its events as a parallel data source. See [Use LimaCharlie With an Existing EDR](../2-sensors-deployment/adapters/bring-your-own-edr.md). |
| Network / firewall | [Syslog](../2-sensors-deployment/adapters/types/syslog.md) | Long-tail visibility. Filter at source aggressively. |
| Anything weird | [JSON adapter](../2-sensors-deployment/adapters/types/json.md), [File adapter](../2-sensors-deployment/adapters/types/file.md), [Webhook adapter tutorial](../2-sensors-deployment/adapters/tutorials/webhook-adapter.md) | If a system can write JSON to disk or HTTP-POST a payload, you can ingest it. |

**Opinion:** for your first three customers, connect: EDR + identity (Okta/Entra) + M365/Workspace + cloud control plane (if applicable). That's the minimum-viable telemetry surface to credibly run detections. Everything else is gravy and can be added in week 2+.

#### Microsoft 365 adapter — concrete config

```yaml
sensor_type: office365
office365:
  tenant_id:     hive://secret/acme-o365-tenant-id
  client_id:     hive://secret/acme-o365-client-id
  client_secret: hive://secret/acme-o365-client-secret
  publisher_id:  hive://secret/acme-o365-publisher-id
  domain: acme.onmicrosoft.com
  endpoint: enterprise
  start_time: "2026-01-01T00:00:00Z"
  # A comma-separated string, not a YAML list. Omit it to ingest all five.
  content_types: "Audit.AzureActiveDirectory,Audit.Exchange,Audit.SharePoint,Audit.General,DLP.All"
  client_options:
    identity:
      oid: <CUSTOMER_OID>
      installation_key: <INSTALLATION_KEY>
    hostname: ms-o365-adapter
    platform: office365
    sensor_seed_key: office365-audit-sensor
```

Always set `platform: office365` for this adapter. The `office365` parser pulls the event type (`Operation`) and timestamp (`CreationTime`) out of the audit records for you, so there is no `mapping` block, and the events show up under `plat == office365` in D&R rules and queries.

The customer's M365 admin creates an Azure AD App Registration with the `ActivityFeed.Read` permission from the Office 365 Management APIs (plus `ActivityFeed.ReadDlp` if you want `DLP.All`) and gives you four values: tenant ID, client ID, client secret, and publisher ID (for single-tenant apps the publisher ID is the tenant ID). Your `secret` hive holds the actual values; this YAML carries only references. The `domain` is not sensitive and stays inline.

#### Okta adapter — concrete config

```yaml
sensor_type: okta
okta:
  apikey: hive://secret/acme-okta-api-key
  url: https://acme.okta.com
  client_options:
    identity:
      oid: <CUSTOMER_OID>
      installation_key: <INSTALLATION_KEY>
    hostname: okta-systemlog-adapter
    platform: json
    sensor_seed_key: okta-system-logs-sensor
    mapping:
      event_type_path:      eventType
      event_time_path:      published
```

#### AWS CloudTrail adapter — S3-based config

!!! warning "The S3 adapter deletes files after reading them"
    Unless `single_load` is `true`, each object is deleted from the bucket once it is ingested. If the customer needs to keep the logs, point the adapter at a copy of the data. See [S3](../2-sensors-deployment/adapters/types/s3.md).

```yaml
s3:
  client_options:
    hostname: aws-cloudtrail-logs
    identity:
      installation_key: <INSTALLATION_KEY>
      oid: <CUSTOMER_OID>
    platform: aws
    sensor_seed_key: cloudtrail-seed
  bucket_name: globex-cloudtrail-logs
  region: us-east-1
  access_key:  hive://secret/globex-aws-access-key
  secret_key:  hive://secret/globex-aws-secret-key
```

If the customer has an SQS event-notification on the bucket, prefer SQS — lower latency, no polling cost:

```yaml
sqs:
  client_options:
    hostname: aws-cloudtrail-logs
    identity:
      installation_key: <INSTALLATION_KEY>
      oid: <CUSTOMER_OID>
    platform: aws
    sensor_seed_key: cloudtrail-seed
  region: us-east-1
  queue_url: https://sqs.us-east-1.amazonaws.com/123456789012/cloudtrail-events
  access_key: hive://secret/globex-aws-access-key
  secret_key: hive://secret/globex-aws-secret-key
```

#### Adapters as a Service vs self-hosted

You have five deployment options for adapters; pick by customer size and operational appetite:

| Option | When to use | How |
| --- | --- | --- |
| **Cloud Adapter** | Default for cloud-to-cloud sources (M365, Okta, CloudTrail). LC runs the adapter for you. | Web app → Adapters → "Cloud" tab. |
| **On-prem, cloud-managed** | Default for on-prem sources at customer sites. The adapter runs on the customer's host, you manage its configuration from LimaCharlie. | Create an External Adapter record, run `lc_adapter cloud conf_guid=... oid=...`. See [Cloud-Managed Adapters](../2-sensors-deployment/adapters/cloud-managed.md). |
| **On-prem binary** | Customer has on-prem log sources and the configuration must stay on the host. | Download `lc_adapter`, run with config file. |
| **As a Windows service** | On-prem Windows host. | `./lc_adapter.exe -install:service-name <type> param1=value1 ...` |
| **As a Linux systemd service** | On-prem Linux host. | Drop a unit file in `/etc/systemd/system/limacharlie-<name>.service`, see template below. |

Reusable systemd unit template:

```ini
[Unit]
Description=LC Adapter <NAME>
After=network.target

[Service]
Type=simple
ExecStart=/opt/limacharlie/lc-adapter <type> client_options.identity.installation_key=<KEY> client_options.identity.oid=<OID> ...
WorkingDirectory=/opt/limacharlie
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=lc-adapter-<name>

[Install]
WantedBy=multi-user.target
```

#### Choosing the adapter pattern for each source

The table above lists the ways to run an adapter. These are the patterns an MSSP uses most, and when to pick each.

**Cloud-to-cloud first.** If the source is a cloud service LimaCharlie can reach directly (Microsoft 365, Okta, Entra ID, Google Workspace, an S3 bucket), use a Cloud Adapter. Nothing is installed at the customer: their admin creates an app registration or API credential and you store it as a Hive secret. A Cloud Adapter configuration can reference [Hive secrets](../7-administration/config-hive/secrets.md), so it can live in Git with only references in it. Use an on-prem adapter only when the source is not reachable from the internet (a firewall, a file, a Windows host) or when the customer wants a bastion box in between. See [Adapter Deployment](../2-sensors-deployment/adapters/deployment.md).

**Manage on-prem adapters from the cloud.** Run every on-prem adapter as a [cloud-managed adapter](../2-sensors-deployment/adapters/cloud-managed.md). The host gets one command, with the org ID and the record's GUID, and everything else lives in an External Adapter record in the customer org. You change the configuration in the web app, the CLI or Git Sync (`hives: external_adapter:`), and the running adapter applies it within about a minute. Nobody goes back to the customer. The same command deploys any adapter type, so the customer's IT team has a single install step to follow. The documented limitations you should plan around:

- The record holds the installation key and any credentials in clear text, because `hive://secret/...` references are not resolved for External Adapters. Anyone with `externaladapter.get` on the org can read them. Restrict that permission, decide on purpose whether these records go through Git Sync, and prefer a Cloud Adapter for sources that need third-party API credentials.
- The GUID is the only thing protecting the record from being read by someone who knows the org ID. Treat it like a password and never commit it.
- Disabling or deleting the record does not stop a running adapter. To stop collecting, stop or uninstall the adapter on the host first, then delete the record.
- A change to `sensor_type`, or removing an option from the record, takes effect only after the adapter process restarts. Keep `sensor_seed_key` and `hostname` the same when you edit, or events move to a new sensor.
- The adapter loads its record when it starts, so the host needs outbound HTTPS to `api.limacharlie.io` at that moment. Run it as a service that restarts on failure.

**One syslog collector per customer site.** Do not point each firewall at LimaCharlie separately. Run one adapter on a small host at the site, as a [syslog](../2-sensors-deployment/adapters/types/syslog.md) listener (TCP, optionally with TLS or mutual TLS), and send all the site's firewalls to it. Pick the platform that matches the firewall, or `text` with a grok pattern. Parsers such as `fortigate` and `cef` create one sensor per device found in the logs; if you would rather have one sensor for the whole collector, set a constant sensor key and hostname as described in [Using One Sensor for All Devices](../2-sensors-deployment/adapters/usage.md#using-one-sensor-for-all-devices).

**Filter at the source, not later.** Standard external telemetry is metered on the bytes LimaCharlie receives from the adapter and billed once at ingestion, in organization-level GB blocks. A source on a subscription plan follows that plan. Data that is never sent is never billed, so cut noise as close to the source as you can:

- On the firewall or device itself, send only the events you will detect on (denies and threat events, selected facilities and severities) instead of all traffic. The [data estimation guide](../7-administration/billing/data-estimation.md) shows how much smaller threat-only logs are. When a device can't be changed, the syslog adapter can drop whole senders or matching lines on the collector before anything is sent; see [Filtering before data is sent](../2-sensors-deployment/adapters/types/syslog.md#filtering-before-data-is-sent).
- On the [Windows Event Log adapter](../2-sensors-deployment/adapters/types/windows-event-log.md), give each channel an XPath filter in `evt_sources`, for example only logon events from `Security`, instead of the whole channel.
- On the [macOS Unified Logging adapter](../2-sensors-deployment/adapters/types/mac-unified-logging.md), use the `predicate` option. On the Microsoft 365 adapter, list only the `content_types` you need. On the [file adapter](../2-sensors-deployment/adapters/types/file.md), match only the log files you need with `file_path`.

The `client_options.mapping` options (`drop_fields`, `transform`, the parsers) run in LimaCharlie after the data is received. Mapping changes the event that is stored. Dropping fields can make the stored event smaller, but the received bytes are already metered, so never rely on mapping to save cost.

Data that LimaCharlie has already ingested can still be kept out of an output with the output filters in [Part 9](#filter-outputs-before-they-leave-the-platform). That saves output egress, not ingestion.

**Adapter or EDR on a very high-volume Windows host.** The EDR sensor can stream Windows Event Logs, and those events are included in the endpoint's flat price. They are not on by default: you enable the `WEL` event in an Exfil rule and add an Artifact Collection rule with a `wel://` pattern ([Ingesting Windows Event Logs](../2-sensors-deployment/tutorials/windows-event-logs.md)). macOS Unified Logs work the same way with `mul://`. For almost every host, that is the right choice. A busy domain controller is the exception. A sensor that falls behind queues events up to a limit, and a sustained burst can make it drop events and log an error ([Throughput Limits](../5-integrations/extensions/limacharlie/exfil.md#throughput-limits)). There is no published events-per-second limit, so for sustained very high log volume on one host, deploy the [Windows Event Log adapter](../2-sensors-deployment/adapters/examples/windows-event-logs.md) on it instead. The adapter reads the logs natively, with XPath filters to keep the volume down, and is billed as external telemetry per GB. It appears as its own sensor, separate from the EDR agent, so you can keep the agent for process and network telemetry and turn off `WEL` collection in the agent for that host, so the logs are not ingested twice.

### Tag-based segmentation, not org-based

A common mistake: separating environments (dev/prod) into different orgs. Don't. Use **sensor tags** (`prod`, `nonprod`, `dmz`, `pci`, `hipaa`) and write D&R rules that key off `tags`. One org = one customer; tags are how you express structure inside that customer. The [sensor selector grammar](../8-reference/sensor-selector-expressions.md) reads naturally:

```text
plat == windows                                  # all Windows sensors
plat == linux and production in tags             # Linux production
plat == windows and not isolated                 # non-isolated Windows
hostname matches '^prod-.*'                      # by name
plat == windows and int_ip matches '^10\.3\..*'  # by network range
"vip" in tags or "exec" in tags                  # tag union
ext_plat == windows                              # third-party EDR adapters reporting Windows
```

You'll use these in `limacharlie sensor list --selector`, Sensor Cull rules, Reliable Tasking requests, Velociraptor collections, and anywhere else a sensor selector is accepted.

### Tune what you collect with the Exfil extension

Some events are gold (`NEW_PROCESS`, `DNS_REQUEST`, `NETWORK_CONNECTIONS`, `CODE_IDENTITY`, `WEL` for relevant channels). Some are firehoses (`MODULE_LOAD`, `FILE_CREATE` events on a build server). Subscribe to the [Exfil extension](../5-integrations/extensions/limacharlie/exfil.md) and use **Watch Rules** to get fine-grained. The rules live in the `ext-exfil` record of the `extension_config` hive. Add the ones below to that record's `data`, and keep the rules already there.

The most useful Watch Rule pattern: collect `MODULE_LOAD` only when the loaded DLL is interesting:

```yaml
exfil_rules:
  watch:
    wininet-loading:
      event: MODULE_LOAD
      operator: ends with
      value: wininet.dll
      path:
        - FILE_PATH
      filters:
        platforms:
          - windows
        tags:
          - server
```

For VIP-tagged hosts, send everything — the volume is small and the value of full telemetry on an executive's laptop dwarfs the cost. The console does not offer these high-volume events in its event collection form, so set this rule in the record:

```yaml
exfil_rules:
  list:
    vip-full-collection:
      events:
        - NEW_TCP4_CONNECTION
        - NEW_TCP6_CONNECTION
        - MODULE_LOAD
      filters:
        platforms:
          - windows
        tags:
          - vip
```

For sensors with extreme I/O (build servers, SQL hosts), use **Performance Rules** (Windows-only) and the `ir` tag pattern. Tagging a sensor `ir` activates [IR Mode](../5-integrations/extensions/limacharlie/exfil.md#ir-mode) — full event collection without running every D&R rule, which is what you want both during incident response and on hosts with extreme event rates.

### Day-1 telemetry smoke test

Before declaring telemetry "working", run this 5-minute smoke test on each connected source:

| Source | What to do | What to look for |
| --- | --- | --- |
| Windows EDR | Run `cmd.exe /c whoami /all` on the host | A `NEW_PROCESS` event with that command line in the sensor's Live Feed within ~5 seconds. |
| Linux EDR | `cat /etc/passwd` | A `NEW_PROCESS` event for `cat` in Live Feed. |
| macOS EDR | `id` from a Terminal | `NEW_PROCESS` event. If nothing appears, check in System Settings that the system extension is approved and that Full Disk Access is granted. Both are needed. |
| M365 adapter | Sign in to the customer's M365 portal as a test user | A `UserLoggedIn` event under platform `office365` within ~5 minutes (M365 has API delay). |
| Okta adapter | Trigger an Okta event (e.g., MFA challenge) | `user.session.start` event within ~2 minutes. |
| CloudTrail adapter | `aws sts get-caller-identity` (or any API call) | A CloudTrail event in the platform within ~5 minutes (S3 batch delivery time). |

Don't proceed to Part 6 until each connected source has produced at least one event you can see in the Timeline view.

---

## Part 6 — Detections: getting useful coverage in 30 minutes

You don't write rules from scratch on day one. Start from a managed ruleset, ask AI for rules that match what each customer cares about, and test every rule before it reaches a tenant.

### Step 1: Subscribe to the Soteria rulesets

[Soteria EDR](../3-detection-response/managed-rulesets/soteria/edr.md) is the baseline for every customer with endpoints. It covers Windows, Linux and macOS, and the extension is `soteria-rules-edr`. It bills [[price:soteria_edr_rules]] per endpoint per month at list price, so make sure each customer's contract covers it. Subscribe from the marketplace, or with `limacharlie extension subscribe --name soteria-rules-edr`. For the customers who buy EDR monitoring, add `limacharlie --oid "$NEW_OID" extension subscribe --name soteria-rules-edr` to the [onboarding script](#automate-the-new-customer-onboarding).

Where a customer runs those clouds, add [Soteria AWS](../3-detection-response/managed-rulesets/soteria/aws.md) (`soteria-rules-aws`) or [Soteria M365](../3-detection-response/managed-rulesets/soteria/m365.md) (`soteria-rules-o365`). They need the matching adapter feeding events first. For an AWS-heavy customer like Globex, Soteria AWS covers CloudTrail and GuardDuty events.

You can't read or edit Soteria's rules. The rules land in the `dr-managed` hive, and the rules your team owns stay in `dr-general`. To see what Soteria EDR covers, use the ATT&CK Navigator layers linked from its page.

### Step 2: Generate rules for what your customers care about

A managed ruleset covers common behavior. It can't know that Initech runs a custom ERP, or that ACME's board wants coverage for ransomware precursors. Ask AI for rules that fit. Start from a short list per customer: the business risks they named, plus the MITRE ATT&CK techniques you want covered. Common day-1 picks:

- `T1059.001`: PowerShell encoded commands
- `T1003.001`: LSASS access (credential dumping)
- `T1218`: LOLBin abuse (e.g., rundll32, regsvr32)
- `T1486`: ransomware-like file operations
- `T1136`: new local-account creation

Then run this loop for each one:

```bash
# 1. Generate the detection and the response as separate files
limacharlie ai generate-detection \
  --description "PowerShell launched with an encoded command (ATT&CK T1059.001) on Windows" \
  --output yaml > detect-raw.yaml
limacharlie ai generate-response \
  --description "Report the detection with ATT&CK tag T1059.001 and the host, user and command line" \
  --output yaml > respond-raw.yaml

# 2. Keep only the `response` field of each file (not the outer envelope), review it,
#    and save the results as detect.yaml and respond.yaml. Put the same two
#    parts under `detect:` and `respond:` keys in rule.yaml for the test below.

# 3. Check syntax
limacharlie dr validate --detect detect.yaml --respond respond.yaml

# 4. Run it over sample events that should and should not match
limacharlie dr test --input-file rule.yaml --events events.json --trace

# 5. Replay it over the last 7 days of a real tenant before enabling it
limacharlie replay run --detect-file detect.yaml --respond-file respond.yaml \
  --start "$(date -d '7 days ago' +%s)" --end "$(date +%s)"
```

Passing validation only proves the syntax. A replay with no hits doesn't prove the rule works either: the tenant may not have the telemetry. Read the matches, add the sample events as [unit tests](#step-9-unit-test-the-rules-you-care-about) in a `tests:` block, then commit the rule to your IaC repo and let Git Sync roll it out. `limacharlie ai generate-rule --prompt "..."` writes a whole rule in one step if you prefer. The [Writing and Testing Rules](../3-detection-response/tutorials/writing-testing-rules.md#using-ai-to-build-a-detection) tutorial has the full procedure, and Parts 14 and 15 show how to have an AI agent open the pull request for you.

### Step 3: Browse the Community Rules library

In the web app, **Automation → D&R Rules → New Rule → Community Library**. Thousands of third-party rules from Anvilogic, Sigma, Panther, and Okta. Search by ATT&CK technique, CVE, or keyword, click "Load Rule", and the AI converter renders it as native LimaCharlie YAML in your editor. Use it for one-off additions and as a source of ideas for Step 2, and run the same validate, test and replay steps before you keep a rule. See [Community Rules](../3-detection-response/managed-rulesets/community-rules.md).

### EDR event types you'll detect on most often

You'll see hundreds of event types. The 10 you'll write rules against most often:

| Event | What it captures |
| --- | --- |
| `NEW_PROCESS` | Process creation: full file path, command line, user, parent process. |
| `NETWORK_CONNECTIONS` | TCP/UDP connections with source/destination IP, port, protocol. |
| `DNS_REQUEST` | DNS queries with hostname, type, response IPs. |
| `FILE_CREATE` | File creation events. |
| `CODE_IDENTITY` | DLL/module loading with hash and signature. |
| `REGISTRY_WRITE` | Registry modifications. |
| `WEL` | Windows Event Log entries (per channel). |
| `PROCESS_ENVIRONMENT` | Process env vars and details (handy for cloud-IAM exfil detection). |
| `NETSTAT_REP` | Snapshot of network sockets. |
| `OS_PROCESSES_REP` | Full process-list snapshot. |

The full catalogue is in [EDR Events](../8-reference/edr-events.md).

### Step 4: A detection pattern catalogue

Below are eight detection rule patterns covering the categories an MSSP will touch first. Each is production-grade — copy them into your global `dr-general.yaml`, customize names, and ship.

#### Pattern 1: simple file-path match (executable from Downloads)

```yaml
detect:
  event: NEW_PROCESS
  op: matches
  path: event/FILE_PATH
  case sensitive: false
  re: .:\\(users|temp)\\.*\\downloads\\.*\.(exe|scr|dll|js|vbs|cmd|bat|ps1|hta)
respond:
  - action: report
    name: exec-from-downloads
    metadata:
      level: medium
      tags: [attack.execution, mssp.baseline]
```

#### Pattern 2: encoded PowerShell

```yaml
detect:
  event: NEW_PROCESS
  op: contains
  path: event/COMMAND_LINE
  value: -encodedcommand
  case sensitive: false
respond:
  - action: report
    name: encoded-powershell
    metadata:
      level: high
      tags: [attack.execution, attack.t1059.001]
```

#### Pattern 3: nested boolean — Control Panel item from a non-Windows directory

```yaml
detect:
  op: and
  event: CODE_IDENTITY
  rules:
    - op: is windows
    - op: ends with
      path: event/FILE_PATH
      value: .cpl
      case sensitive: false
    - op: not contains
      path: event/FILE_PATH
      value: "C:\\windows\\"
      case sensitive: false
respond:
  - action: report
    name: suspicious-cpl-execution
    suppression:
      max_count: 1
      period: 1h
      is_global: false
      keys:
        - "{{ .event.FILE_PATH }}"
```

#### Pattern 4: stateful — parent-then-child (cmd.exe → calc.exe)

The `with child` operator says "this event matches AND a subsequent event matches the nested condition". It's how you express attack chains.

```yaml
detect:
  event: NEW_PROCESS
  op: ends with
  path: event/FILE_PATH
  value: cmd.exe
  case sensitive: false
  with child:
    op: ends with
    event: NEW_PROCESS
    path: event/FILE_PATH
    value: calc.exe
    case sensitive: false
respond:
  - action: report
    name: cmd-spawned-calc
```

#### Pattern 5: stateful — N events within a window (5 failed logins in 60s)

```yaml
detect:
  event: WEL
  op: is windows
  with events:
    event: WEL
    op: is
    path: event/EVENT/System/EventID
    value: '4625'
    count: 5
    within: 60
respond:
  - action: report
    name: brute-force-attempt
    metadata:
      level: high
```

#### Pattern 6: behavioral — first-time domain on a host

Suppression with a long period acts as a "remember this happened" mechanism — the report only fires the first time per host per domain, then suppresses for 30 days.

```yaml
detect:
  event: DNS_REQUEST
  op: exists
  path: event/DOMAIN_NAME
respond:
  - action: report
    name: new-domain-for-host
    suppression:
      max_count: 1
      period: 720h
      is_global: false
      keys:
        - first-domain
        - "{{ .event.DOMAIN_NAME }}"
```

#### Pattern 7: behavioral — first login from a new country (uses geo lookup)

```yaml
detect:
  event: SSH_LOGIN          # macOS endpoints only
  op: and
  rules:
    - op: is
      path: event/LOGIN_SUCCESSFUL   # refused attempts send 0
      value: 1
    - op: lookup
      path: event/LOGIN_SOURCE_ADDRESS
      resource: lcr://api/ip-geo
respond:
  - action: report
    name: first-login-from-country
    suppression:
      max_count: 1
      period: 720h
      is_global: true
      keys:
        - first-country
        - "{{ .event.LOGIN_USERNAME }}"
        - '{{ (index .mtd "api_ip-geo").country.iso_code }}'
```

The lookup's metadata is under a [name taken from the resource](../3-detection-response/behavioral-detection.md#metadata-key-naming). Copy it exactly: a wrong name still saves, and the country silently drops out of the key.

#### Pattern 8: threat-feed-driven (lookup against a managed feed)

```yaml
detect:
  event: NETWORK_CONNECTIONS
  op: lookup
  path: event/NETWORK_ACTIVITY/?/DESTINATION/IP_ADDRESS
  resource: hive://lookup/crimeware-ips
respond:
  - action: report
    name: connection-to-crimeware-ip
    metadata:
      level: high
```

The `crimeware-ips` lookup comes from a threat feed you subscribe to in the marketplace; see [Create a D&R Rule Using a Threat Feed](../3-detection-response/tutorials/threat-feed-rule.md). To use a feed that the Lookup Manager extension refreshes instead, point `resource` at one of the lookups set up in Part 13, for example `hive://lookup/alienvault`.

### Step 5: Sensor variables — share state across rules

Sometimes a detection needs to remember something a previous detection saw. [Sensor variables](../3-detection-response/sensor-variables.md) live per-sensor and can be set by one rule and consumed by another.

```yaml
# Rule A: when an admin logs in, set a per-sensor var
detect:
  event: WEL               # needs the Security log collected (wel://Security:*)
  op: and
  rules:
    - op: is
      path: event/EVENT/System/EventID
      value: '4624'
    - op: is
      path: event/EVENT/EventData/TargetUserName
      value: Administrator
respond:
  - action: add var
    name: admin-active
    value: <<routing/sid>>   # remember which sensor it was
    ttl: 1800                # expires after 30 minutes
```

```yaml
# Rule B: process spawn that's only suspicious while admin-active is set
detect:
  op: and
  event: NEW_PROCESS
  rules:
    - op: contains
      path: event/COMMAND_LINE
      value: net localgroup administrators /add
    - op: is
      path: routing/sid
      value: '[[admin-active]]'   # true while this sensor's ID is in the variable
respond:
  - action: report
    name: privilege-escalation-while-admin-active
    metadata:
      level: critical
```

### Step 6: Push the rule via CLI

Save any of the above as `exec-from-downloads.yaml`, then:

```bash
limacharlie dr set --key exec-from-downloads --input-file exec-from-downloads.yaml --enabled
limacharlie dr list --metadata-only
limacharlie dr get --key exec-from-downloads
```

New rules are created disabled unless you pass `--enabled` (or set `usr_mtd.enabled` in the file), so a rule you forgot to enable looks exactly like a rule that never fires. The input file holds the whole rule, with `detect` and `respond` keys.

To deploy rules from your IaC repo to many orgs, use Git Sync (Part 15).

### Step 7: Replay against historical data before you trust it

The cleanest feedback loop is the [Replay service](../5-integrations/services/replay.md). Two flavors:

```bash
# Replay the saved rule against the last 24h of events in this org
limacharlie replay run --name exec-from-downloads \
  --start "$(date -d '24 hours ago' +%s)" \
  --end "$(date +%s)"

# Replay a rule that is not saved yet, from separate detect and respond files
limacharlie replay run --detect-file ./detect.yaml \
  --respond-file ./respond.yaml \
  --start "$(date -d '24 hours ago' +%s)" --end "$(date +%s)"

# Run a rule file against a local file of sample events (CI-friendly)
limacharlie dr test --events events.json --input-file rule.yaml --trace

# Same, against a rule that is already saved
limacharlie dr test --events events.json --name exec-from-downloads
```

A replay returns the number of events processed and the detections the rule would have produced, plus any errors. `dr test --trace` adds a step-by-step evaluation trace. Read the trace, especially for noisy rules. It tells you *why* a non-malicious event matched.

### Step 8: Layer false-positive rules instead of editing detections

When something noisy fires, the wrong move is to add an exception inside the detection rule. The right move is to write a [false-positive rule](../3-detection-response/false-positives.md) in the `fp` hive that suppresses the matching detection. This keeps detections portable across customers and makes per-customer tuning explicit:

```yaml
# fp/acme-vendor-installer.yaml — applied only to ACME's tenant
op: and
rules:
  - op: ends with
    path: detect/event/FILE_PATH
    value: this_is_fine.exe
  - op: is
    path: routing/hostname
    value: ACME-DEPLOY01
```

That rule lives only in ACME's tenant; the underlying detection lives globally. The platform discards any detection that matches an `fp` rule before it hits Cases.

### Step 9: Unit-test the rules you care about

For rules where regression risk is real, embed a `tests:` block. It lives next to the rule in the same hive record, and LimaCharlie simulates the rule against it every time the rule is created or updated, including through `dr set` and `sync push`. A failing test rejects the change.

```yaml
detect:
  op: and
  event: CODE_IDENTITY
  rules:
    - op: is windows
    - op: ends with
      path: event/FILE_PATH
      value: .cpl
      case sensitive: false
    - op: not contains
      path: event/FILE_PATH
      value: "C:\\windows\\"
      case sensitive: false
respond:
  - action: report
    name: suspicious-cpl-execution
tests:
  match:
    - [{
        "routing": {"event_type": "CODE_IDENTITY", "plat": 268435456},
        "event": {"FILE_PATH": "C:\\Users\\Admin\\Downloads\\malicious.cpl"}
      }]
  non_match:
    - [{
        "routing": {"event_type": "CODE_IDENTITY", "plat": 268435456},
        "event": {"FILE_PATH": "C:\\Windows\\System32\\legitimate.cpl"}
      }]
```

To check the rule before it reaches an org, compile it with `dr validate` and run it against sample events with `dr test`:

```bash
limacharlie dr validate --detect detect.yaml --respond respond.yaml
limacharlie dr test --input-file rule.yaml --events events.json
```

Because a failing `tests:` block rejects the save, it also fails the CI sync push. Rules that use stateful operators (`with child`, `with events`) cannot carry `tests:`; cover those with Replay. See [Unit Tests](../3-detection-response/unit-tests.md) for the assertion grammar.

### Common pitfalls when writing rules

These bite everyone at least once:

1. **Timestamp units.** Detections and events carry timestamps in **milliseconds** (13 digits). API parameters that take time ranges expect **seconds** (10 digits). Divide by 1000. Many tools wrap this for you (the CLI does), but raw API and SDK calls don't.
2. **`gjson` vs Go templates in `extension request`.** When you reach into nested data inside an `extension request:` block, paths resolve as `gjson` paths (e.g. `routing` returns the entire `routing` object). If you wrap them in `{{ }}`, they get stringified and you'll lose nested structure. Don't quote them.
3. **`detect: detect` is not the same as `detect: '@this'`.** When passing detections to AI agents or extensions, `@this` gives you the entire detection (with `detect_id`, `cat`, etc.); `detect` gives you only the inner event payload.
4. **`case sensitive: false` is not the default.** String comparisons are case-sensitive unless you say otherwise.
5. **Suppression `is_global: true` vs `false`.** `false` (the default) means per-sensor suppression; `true` means org-wide. Don't `is_global: true` a per-host pattern — you'll suppress the second host's detection.

### Translating from other platforms

If you're an MSSP coming from Splunk / Sigma / Kusto / Sentinel and have an existing rule library, the [Sigma Converter](../3-detection-response/managed-rulesets/sigma-converter.md) and [uncoder.io](https://uncoder.io/) cover most of what you need. Convert in batch, review, then commit to your IaC repo.

---

## Part 7 — Queries and threat hunting (LCQL)

Detections are the streaming layer; queries are the batch / interactive layer. As an MSSP you need both — a detection fires when a known pattern matches in real time, but a *query* answers the question "did this thing — that we just learned about — happen anywhere in our customer base in the last 30 days?" That's where LimaCharlie's query language, [LCQL](../4-data-queries/lcql-examples.md), earns its keep.

LCQL runs against the `event`, `detection`, and `audit` streams (the `--stream` flag in the CLI), which Insight retains for a year by default. No SIEM required.

### The shape of an LCQL query

LCQL is pipe-separated. Five segments, each narrowing the result:

```text
<time-range> | <sensor-selector> | <event-types> | <filter> | <projection>
```

Concrete:

```text
-24h | plat == windows | NEW_PROCESS | event/COMMAND_LINE contains "psexec" | event/FILE_PATH as path event/COMMAND_LINE as cli routing/hostname as host
```

That's: last 24 hours → only Windows sensors → only `NEW_PROCESS` events → command line contains `psexec` → project these three columns. The earlier you narrow, the faster and cheaper the query.

### Where you'll run queries

- **Query Console UI** ([Query Console UI](../4-data-queries/query-console-ui.md)). The interactive console in the web app is where analysts run hunts, save them, and right-click any matching event to **Build a D&R Rule** — turning a one-off finding directly into a recurring detection. This is the fastest path from "I noticed something" to "we now detect it everywhere".
- **CLI** for scripting and CI:

    ```bash
    limacharlie search run \
      --query "-24h | plat == windows | NEW_PROCESS | event/COMMAND_LINE contains 'psexec'" \
      --start "$(date -d '24 hours ago' +%s)" \
      --end "$(date +%s)" \
      --stream event --limit 1000
    ```

    Full reference: [Query CLI](../4-data-queries/query-cli.md).
- **REST / SDK** when you're embedding hunts in your own tooling. See [Data & Queries — Programmatic Management](../4-data-queries/index.md#running-queries-programmatically) for Python and Go examples.

### Estimate cost before you run a hunt

Queries are billed per million events evaluated ([[price:replay]] per million at list price), not per result returned. Before you launch a 30-day hunt across a 200-sensor customer, estimate it:

```bash
limacharlie search estimate \
  --query "-720h | * | NEW_PROCESS | event/FILE_PATH ends with '.bat'" \
  --start "$(date -d '30 days ago' +%s)" \
  --end "$(date +%s)"
```

The console UI shows the estimate live as you type. The cure for an expensive query is almost always tightening the early segments — sensor selector and event type — not the filter.

### A 15-query MSSP-baseline hunt library

Commit these as saved queries in `query.yaml` in your IaC repo (the `query` hive) so they ship with every customer:

```text
# 1. DNS prevalence — domains that appear on many sensors are usually benign;
#    ones that appear on one sensor and contain odd patterns are not
-24h | plat == windows | DNS_REQUEST | event/DOMAIN_NAME contains 'pastebin' | event/DOMAIN_NAME as domain COUNT_UNIQUE(routing/sid) as hosts GROUP BY(domain)

# 2. Unsigned binaries seen in user-land
-24h | plat == windows | CODE_IDENTITY | event/SIGNATURE/FILE_IS_SIGNED != 1 | event/FILE_PATH as Path event/HASH as Hash event/ORIGINAL_FILE_NAME as OriginalFileName COUNT(event) as Count GROUP BY(Path Hash OriginalFileName)

# 3. Process command lines mentioning psexec
-1h | plat == windows | NEW_PROCESS EXISTING_PROCESS | event/COMMAND_LINE contains "psexec" | event/FILE_PATH as path event/COMMAND_LINE as cli routing/hostname as host

# 4. Stack children of cmd.exe (catches LOLBin abuse from interactive shells)
-12h | plat == windows | NEW_PROCESS | event/PARENT/FILE_PATH contains "cmd.exe" | event/PARENT/FILE_PATH as parent event/FILE_PATH as child COUNT_UNIQUE(event) as count GROUP BY(parent child)

# 5. WEL — service installations (T1543.003 persistence)
-12h | plat == windows | WEL | event/EVENT/System/EventID == "7045" | event/EVENT/EventData/ServiceName as svc event/EVENT/EventData/ImagePath as path routing/hostname as host COUNT(event) as count GROUP BY(host svc path)

# 6. WEL — %COMSPEC% in service path (cmd-as-service trick)
-12h | plat == windows | WEL | event/EVENT/System/EventID == "7045" and event/EVENT/EventData/ImagePath contains "COMSPEC"

# 7. WEL — Overpass-the-Hash signatures
-12h | plat == windows | WEL | event/EVENT/System/EventID == "4624" and event/EVENT/EventData/LogonType == "9" and event/EVENT/EventData/AuthenticationPackageName == "Negotiate" and event/EVENT/EventData/LogonProcessName == "seclogo"

# 8. WEL — failed logins by source
-1h | plat == windows | WEL | event/EVENT/System/EventID == "4625" | event/EVENT/EventData/IpAddress as SrcIP event/EVENT/EventData/LogonType as LogonType event/EVENT/EventData/TargetUserName as Username event/EVENT/EventData/WorkstationName as SrcHostname

# 9. WEL — stack logon types per user (helps spot weird auth)
-24h | plat == windows | WEL | event/EVENT/System/EventID == "4624" | event/EVENT/EventData/LogonType AS LogonType event/EVENT/EventData/TargetUserName as UserName COUNT_UNIQUE(event) as Count GROUP BY(UserName LogonType)

# 10. GitHub — branch-protection bypass from outside US
-12h | plat == github | protected_branch.policy_override | event/public_repo is false and event/actor_location/country_code is not "us" | event/repo as repo event/actor as actor COUNT(event) as count GROUP BY(repo actor)

# 11. Org-wide psexec usage
-24h | * | NEW_PROCESS EXISTING_PROCESS | event/COMMAND_LINE contains "psexec" | routing/hostname as host event/COMMAND_LINE as cmd COUNT(event) as count GROUP BY(host cmd)

# 12. Network: connections to high destination ports, rarest first
#     (an IP/port pair seen from one host is more interesting than one seen from fifty)
-6h | plat == windows | NETWORK_CONNECTIONS | event/NETWORK_ACTIVITY/?/DESTINATION/PORT > 1024 | event/NETWORK_ACTIVITY/?/DESTINATION/IP_ADDRESS as ip event/NETWORK_ACTIVITY/?/DESTINATION/PORT as port COUNT_UNIQUE(routing/sid) as hosts GROUP BY(ip port) ORDER BY(hosts asc) LIMIT 100

# 13. Hash prevalence: how many hosts loaded each hash (low numbers are the interesting tail)
-24h | plat == windows | CODE_IDENTITY | event/HASH exists | event/HASH as hash COUNT_UNIQUE(routing/sid) as prevalence GROUP BY(hash) ORDER BY(prevalence asc) LIMIT 100

# 14. Registry writes to Run keys (persistence)
-24h | plat == windows | REGISTRY_WRITE | event/REGISTRY_KEY contains "Run" | event/REGISTRY_KEY as key routing/hostname as host COUNT(event) as count GROUP BY(host key)

# 15. M365: users signing in from the most distinct IP addresses. Use it to pick
#     accounts for impossible-travel review; LCQL has no geo lookup (Pattern 7 does it in D&R)
-24h | plat == office365 | UserLoggedIn | event/UserId exists | event/UserId as user COUNT_UNIQUE(event/ClientIP) as distinct_ips GROUP BY(user) ORDER BY(distinct_ips desc) LIMIT 50
```

Manage like any hive record:

```bash
limacharlie search saved-create --name lolbin-stacked-by-parent --stream event \
  --query "-12h | plat == windows | NEW_PROCESS | event/PARENT/FILE_PATH contains \"cmd.exe\" | event/PARENT/FILE_PATH as parent event/FILE_PATH as child COUNT_UNIQUE(event) as count GROUP BY(parent child)"
limacharlie search saved-list
limacharlie search saved-get --name lolbin-stacked-by-parent
```

`saved-run` replays the query with the `--start` and `--end` stored in the record, which go stale. For a reusable library, leave them off and run the stored text with fresh times:

```bash
Q=$(limacharlie search saved-get --name lolbin-stacked-by-parent --output json | jq -r '.data.query')
limacharlie search run --query "$Q" --stream event \
  --start "$(date -d '12 hours ago' +%s)" --end "$(date +%s)"
```

### Template strings and projections

Most rule and query work uses [Go-style template strings](../4-data-queries/template-strings.md). Quick reference of the helpers you'll reach for:

```text
{{ .routing.hostname }}                 # field reference
{{ .event.FILE_PATH }}                  # nested
{{ token .event.USER_NAME }}            # MD5 anonymization
{{ anon .event.IP_ADDRESS }}            # anon with secret seed
{{ json .event.OBJECT }}                # serialize to JSON
{{ prettyjson .event.OBJECT }}          # serialize indented
{{ base .event.FILE_PATH }}             # filename only
{{ dir .event.FILE_PATH }}              # directory only
{{ join "," .event.PACKAGES }}          # join array
{{ split "," .event.LIST }}             # split string
{{ replace "old" "new" .event.FIELD }}  # substitute
```

### Hunting workflows that pay off for an MSSP

- **IOC sweeps.** A peer or feed gives you an IP, hash, or domain. Run one query across each customer's last 30 days. Anything that lights up gets escalated to a Cases entry with the IOC attached.
- **Cross-customer prevalence.** "Has this binary been seen anywhere in our fleet?" Loop the CLI over your customer OIDs, or use the [Cases cross-case entity search](../5-integrations/extensions/limacharlie/cases.md#cross-case-entity-search) for IOCs already attached to cases.
- **Detection prototyping.** Hunt first, write rule second. Iterate the filter in the console until the signal-to-noise is clean, then promote to a D&R rule with one click. Replay it across a week of history before deploying.
- **Replay vs. query — know the difference.** [Replay](../5-integrations/services/replay.md) tests a *rule* against historical events to validate matches and noise. [Query](../4-data-queries/index.md) returns *events* that match a filter. You'll use both: query to investigate and prototype, replay to vet a rule before it's enabled.

### Hand queries to AI agents

Saved queries are addressable from D&R-driven AI sessions. The pattern that compounds: an agent's prompt instructs Claude to "run the saved query `m365-multi-ip-signins` over the last 24 hours" via the LimaCharlie MCP server. The agent reads the result, decides whether to escalate, and writes a note on the case. Every saved query you commit becomes a tool every AI agent can wield — your hunting library is your agent toolbox.

---

## Part 8 — Alerting and case management

Detections are only half the loop. Your analysts need a queue with SLA timers, audit trails, and somewhere to write their findings. That's the [Cases extension](../5-integrations/extensions/limacharlie/cases.md).

### Subscribe to Cases

Subscribe via the marketplace (per customer org). On subscription, Cases:

1. Installs D&R rules in `dr-managed` that forward detections into the case system.
2. Initializes the org with default severity mapping, SLA targets, and retention.
3. Begins emitting `case_created`, `case_status_changed`, `case_note_added`, etc. events that your AI agents and downstream automations can subscribe to.

### Configure Cases — the canonical YAML

Default config is sensible. Here's what we ship in our customer template, with the changes most MSSPs make:

```bash
curl -s -X PUT "https://cases.limacharlie.io/api/v1/config/$YOUR_OID" \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "severity_mapping": {
      "critical_min": 8,
      "high_min": 5,
      "medium_min": 3
    },
    "sla_config": {
      "critical": {"mtta_minutes": 15,  "mttr_minutes": 240},
      "high":     {"mtta_minutes": 30,  "mttr_minutes": 480},
      "medium":   {"mtta_minutes": 60,  "mttr_minutes": 1440},
      "low":      {"mtta_minutes": 240, "mttr_minutes": 4320},
      "info":     {"mtta_minutes": 480, "mttr_minutes": 10080}
    },
    "retention_days": 90,
    "auto_close_resolved_after_days": 7,
    "auto_grouping_enabled": true,
    "auto_grouping_include_sensor": true,
    "auto_grouping_include_category": false,
    "auto_grouping_window_minutes": 240,
    "auto_grouping_window_mode": "sliding",
    "auto_grouping_reopen_closed": true
  }'
```

Or via CLI:

```bash
limacharlie case config-set --input-file cases-config.yaml
```

The two settings that move the needle most:

- **`auto_grouping_enabled: true`** — without it, every detection is its own case. With it, detections from the same sensor (and optionally same category) within a sliding window collapse into one case. For a noisy customer, this can reduce case volume 5–10×.
- **`sla_config`** — match your contracts. If your highest-tier customer has a 15-minute MTTA SLA on critical, set it here so the case list and the case page mark the cases that are over or close to it.

### Case lifecycle

```text
new → in_progress → resolved → closed
                    └────────→ closed
       └────────────────────→ closed
```

States transition via:

```bash
# Acknowledge (start of TTA)
limacharlie case update --case-number 42 --status in_progress \
  --assignees alice@northwindsec.com

# Resolve with classification
limacharlie case update --case-number 42 --status resolved \
  --classification true_positive \
  --conclusion "Confirmed lateral movement; isolated host and reset password."

# Close
limacharlie case update --case-number 42 --status closed
```

Bulk operations for FP cleanups:

```bash
limacharlie case bulk-update --numbers 100,101,102,103 \
  --status closed --classification false_positive
```

### Tailored ingestion mode — only some detections become cases

The default mode (`all`) creates a case for every detection. As alert volume grows you'll want to select which detections go to Cases via D&R rules — that's `tailored` mode. Set it from the extension config page in the web UI, then add a forwarding rule:

```yaml
# Only send "high-priority encoded PowerShell" detections into Cases
detect:
  target: detection
  event: encoded-powershell
  op: exists
  path: detect

respond:
  - action: extension request
    extension name: ext-cases
    extension action: ingest_detection
    extension request:
      detect_id:  detect_id
      cat:        cat
      source:     source
      routing:    routing
      detect:     detect
      detect_mtd: detect_mtd
```

Note: `detect_id`, `cat` etc. are bare names — they extract the actual field value. Don't wrap them in `{{ }}` — the value resolution treats them as gjson paths, and templating would stringify nested objects.

### Wire alert delivery

Cases tracks the queue; it does not page humans. Pages happen via D&R rules (or webhook subscriptions) that fanout to where humans are. The patterns:

- **Slack / Teams / Telegram channels for human-readable alerts.** Use [Slack output](../5-integrations/outputs/destinations/slack.md), [MS Teams output](../5-integrations/outputs/destinations/ms-teams.md), or [Telegram output](../5-integrations/outputs/destinations/telegram.md) on the `detect` stream.
- **PagerDuty for paging.** The [PagerDuty extension](../5-integrations/extensions/third-party/pagerduty.md) speaks the right protocol.
- **SMS via Twilio** ([extension](../5-integrations/extensions/third-party/twilio.md)) for the 3am page.
- **Email via SMTP** ([SMTP output](../5-integrations/outputs/destinations/smtp.md)) for daily summaries.

Don't fan everything out everywhere. The pattern that scales: low/medium goes to Slack, high goes to Slack + PagerDuty, critical goes to Slack + PagerDuty + SMS. Customer-specific overrides via tags or per-customer outputs.

### Slack output — concrete config

```yaml
slack_api_token: hive://secret/acme-slack-bot-token
slack_channel: "#acme-detections"
```

Slack provisioning (one-time per workspace):

1. api.slack.com/apps → Create New App → From scratch.
2. OAuth & Permissions → add scope `chat:write`.
3. Install to workspace, copy the **Bot User OAuth Token** (`xoxb-…`).
4. In the Slack channel: `/invite @<your-app-name>`.
5. Store the token in your `secret` hive; reference it from the output config.

### Webhook integration to the customer's own ITSM

Customers will eventually ask "can you push this into our Jira / ServiceNow / Zendesk?" You have two clean paths:

1. **Webhook output on the `detect` stream** — generic, fast to set up, you control the payload with `custom_transform` (see the [Webhook output](../5-integrations/outputs/destinations/webhook.md)).
2. **Cases webhook notifications** — Cases emits structured events (`case_created`, `case_status_changed`, `case_assigned`, `case_classified`, `case_note_added`) via the configured webhook adapter. This is what you want when the customer's ticketing system needs the full case lifecycle, not just first-fire alerts. See [Cases → Webhook Notifications](../5-integrations/extensions/limacharlie/cases.md#webhook-notifications).

#### Webhook output config

```yaml
dest_host: https://acme-itsm.example.com/webhooks/lc
secret_key: hive://secret/acme-webhook-shared-secret
auth_header_name: x-northwind-auth
auth_header_value: hive://secret/acme-webhook-bearer
```

Every webhook LC sends includes a `lc-signature` header containing `HMAC-SHA256(body, secret_key)`. Verify it on the receiving side — that's how the customer's ITSM proves the call came from LimaCharlie and not a forgery. There is no static IP CIDR to allowlist (LC auto-scales), so HMAC verification is the right control.

### Real-time SOC dashboards

Cases offers a [WebSocket endpoint](../5-integrations/extensions/limacharlie/cases.md#real-time-updates-websocket) that streams case events as they happen. If you build a custom analyst console (most large MSSPs eventually do), this is the integration point. For day-1 MSSPs, the Cases UI in `app.limacharlie.io` is enough.

---

## Part 9 — Outputs: getting your data where it needs to go

Telemetry retention in Insight is one year by default and is included free. [Extended retention](../7-administration/extended-retention.md) keeps it longer, at [[price:retention_extended]] per GB-month of data kept beyond 12 months (list price). You don't *need* a SIEM to use LimaCharlie. But your customer might already have one, or you might want to build long-term archives or a billing-grade audit trail. That's where Outputs come in.

### Pick the right stream

Every output is bound to one stream. The four main ones are `event`, `detect`, `audit` and `deployment`. There is also `tailored`, which carries only the events a D&R rule forwards with the [`output`](../8-reference/response-actions.md#output) action. The cost shape is different — `event` is voluminous, `detect` is sparse. Pick deliberately.

| Need | Output module | Stream |
| --- | --- | --- |
| Customer's existing SIEM | Splunk / Elastic / OpenSearch / Humio / Kafka | `event` + `detect` |
| Cold storage / compliance archive | [Amazon S3](../5-integrations/outputs/destinations/amazon-s3.md), [GCS](../5-integrations/outputs/destinations/google-cloud-storage.md), [Azure Blob](../5-integrations/outputs/destinations/azure-storage-blob.md) | `event` + `audit` |
| Big-data analytics | [BigQuery](../5-integrations/outputs/destinations/bigquery.md) | `event` (filtered) |
| SOAR / playbook orchestration | [Tines](../5-integrations/outputs/destinations/tines.md), webhook | `detect` |
| Tamper-evident audit trail | S3 with object-lock, or syslog to an append-only collector | `audit` |
| Human-readable alerting | Slack, Teams, Telegram | `detect` |

The `audit` stream is the one MSSPs forget about and regret. It's where every administrative action — user added, rule changed, output added, secret rotated — is logged. **Forward `audit` to immutable storage on every customer org.** Reading it back later is non-negotiable when a customer or auditor asks "who changed what".

### Concrete output configs

#### S3 (cold archive)

```yaml
bucket: acme-lc-archive
key_id:  hive://secret/acme-aws-access-key-id
secret_key: hive://secret/acme-aws-secret-access-key
sec_per_file: 300         # roll a new file every 5 min
is_compression: "true"
is_indexing: "true"
region_name: us-east-1
dir: lc-exports/
is_no_sharding: false
```

The bucket needs an IAM policy granting LimaCharlie's writer principal `s3:PutObject`:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "PermissionForObjectOperations",
    "Effect": "Allow",
    "Principal": { "AWS": "<<USER_ARN_FROM_LC_DOCS>>" },
    "Action": "s3:PutObject",
    "Resource": "arn:aws:s3:::acme-lc-archive/*"
  }]
}
```

For a tamper-evident archive: enable S3 Object Lock in compliance mode on the bucket. The customer's auditor will thank you.

#### Syslog over TLS

```yaml
dest_host: siem.acme.example.com:6514
is_tls: "true"
is_strict_tls: "true"
is_no_header: "false"
structured_data: ""
```

#### BigQuery

```yaml
project: acme-lc-analytics
dataset: limacharlie_data
table: events
schema: event_type:STRING, oid:STRING, sid:STRING, hostname:STRING
secret_key: hive://secret/acme-bq-service-account-json
sec_per_file: 60
custom_transform: |-
  {
    "oid":        "routing.oid",
    "sid":        "routing.sid",
    "hostname":   "routing.hostname",
    "event_type": "routing.event_type"
  }
```

The `custom_transform` reshapes events into your BigQuery schema before write — crucial for keeping the table schema stable when LC adds new event fields.

#### Webhook (generic)

```yaml
dest_host: https://acme-soar.example.com/webhooks/lc-detect
secret_key: hive://secret/acme-webhook-secret
auth_header_name: Authorization
auth_header_value: hive://secret/acme-webhook-bearer
```

### Filter outputs before they leave the platform

An output can filter its stream before delivery, rather than shipping everything and filtering on the receiver side. The filters depend on the stream. For event telemetry, filter by event type (`event_white_list`, `event_black_list`) and by sensor tag (`tag`, which takes a single tag, and `tag_black_list`). For detections, filter by category (`cat_white_list`, `cat_black_list`) and by rule tag (`rule_tag_white_list`, `rule_tag_black_list`). See [Filtering and Transforming Streams](../5-integrations/outputs/stream-structures.md#filtering-and-transforming-streams). Each list is a multiline string with one item per line, not a YAML array. For a noisy event type such as `MODULE_LOAD`, put it in `event_black_list`. For `event` to BigQuery, put the event types your dashboards consume in `event_white_list`. (The separate [Output Allowlisting](../5-integrations/outputs/allowlisting.md) page is about verifying webhook senders and IP allow lists, not about filtering.)

### Ingest a superset, route out in the cloud

A pattern that works well for MSSPs: send LimaCharlie a superset of the customer's telemetry, then use outputs to decide who gets what, instead of trimming at the customer's edge.

- Ingest the sources you may need. Standard external telemetry is billed once at ingestion, in organization-level GB blocks, and it includes a year of retention in LimaCharlie by default (a source on a subscription plan follows that plan) ([Estimating Data Ingestion](../7-administration/billing/data-estimation.md)). Filter noise at the source first (Part 5), since data that is never sent is never billed. Routing with outputs, as described here, does not reduce ingestion billing, only what you send onward.
- Send an unfiltered copy of the `event` stream to a cheap, long-term home: a cold storage bucket **in the same cloud region as the customer's LimaCharlie datacenter**. A [Google Cloud Storage](../5-integrations/outputs/destinations/google-cloud-storage.md) bucket works well for this, because a GCS, Pub/Sub or BigQuery output whose destination is in the datacenter's own region is not billed for output (see below). Outputs are best effort, with no durable queue, so watch for `output_drop` events and check coverage where the archive has a retention requirement ([Output Delivery](../5-integrations/outputs/delivery.md)).
- Send only the security-relevant subset to the tool that charges by volume, such as a downstream SIEM or an AI triage tool: a second output on the `event` stream with `event_white_list` or sensor-tag filters, or an output on the `detect` stream, which is small by nature and can filter by category or rule tag.
- Do the routing in the cloud, in output configuration, and not at the customer's site. A change to what the SIEM receives is then one edit to a record in Git, with no firewall change, no collector reconfiguration and no troubleshooting on the customer network.

How output egress is billed, in shape: outputs are billed at cost, [[price:outputs]] per GB sent at list price, and the volume you send is what drives it. The exception is a GCS, Pub/Sub or BigQuery output whose destination is in the same region as the LimaCharlie datacenter the org lives in, which is not billed ([Output Billing](../5-integrations/outputs/billing.md) lists the datacenter regions). Any other output is billed at cost. So the same-region cold bucket is the cheap leg, and the filtered leg to the SIEM is the one you size and watch with a Usage Alert on `output_data` (Part 16).

---

## Part 10 — Multi-tenant access (your team, your customers)

Now we wire up the access model that you'll live with for the rest of the company's life. The reference page is [Designing Access for Multi-Org Deployments](../7-administration/access/designing-access.md) — it's the concrete how-to. Below is the opinionated short version.

### Three rules, repeated until you're tired of them

1. **One organization per customer.** No exceptions you'll regret.
2. **Staff get access via Organization Groups, by job function.** Never invite a staff member directly to a customer org.
3. **Customers get added directly to their own org only.** Never put a customer's user into a multi-tenant group.

### The "root account" pattern

Have one normal user account dedicated as the ultimate authority across every org you manage — the "root account". Nobody logs in with it day-to-day; it exists for high-level management tasks. It creates each customer org, which makes it that org's `Owner`. It creates and owns the staff Organization Groups. It is the last-resort recovery path. Organization Groups can only be managed with a user's credentials, never with an Organization API key, so run the onboarding script below while signed in as the root account. Recurring automation, such as CI, uses Organization API keys (see below). One account creating many orgs needs Unified Billing or a raised [organization limit](../7-administration/org-lifecycle.md#organization-limit).

Protect the root account with strict SSO + a hardware key on the IdP side, and use it via documented runbook only. See [The root account](../7-administration/access/designing-access.md#the-root-account) for the full pattern.

### The five-Organization-Group baseline

A pragmatic starter set. [Designing Access](../7-administration/access/designing-access.md#granting-access-to-your-internal-staff) describes the same five groups in more detail.

| Organization Group | Members | Permissions | Orgs |
| --- | --- | --- | --- |
| **Administrators** | Senior detection engineers, platform admins | Every permission a group can hold | Every customer org + control org |
| **Analysts** | All analysts (L1, L2) | All permissions **except** `apikey.ctrl`, `billing.ctrl`, `user.ctrl`, and `sensor.task` if you use the break-glass group | Every customer org |
| **Viewers** | Sales, leadership, customer success | Read-only: `org.get`, `sensor.list`, `sensor.get`, `dr.list`, `insight.det.get`, `insight.evt.get`, `investigation.get` | Every customer org |
| **Auditors** | Compliance | `audit.get` (read audit and error logs, dismiss errors), `sensor.list` | Every customer org |
| **Break-Glass: active-responders** | Empty by default; populated during an active incident | `sensor.task` only | Every customer org |

Strengths of this layout:

- **Membership in `Administrators` is the gate for Organization API keys, billing and user management.** Only a group's owners can change its members, so keep ownership with the root account and require approval for additions.
- **`active-responders` membership is the audit point** for every IR engagement. Add the responder when the engagement starts, remove when it ends. The group's activity log (`limacharlie group logs --gid <gid>`) records when each responder was added and removed; the org's audit log records what they did. Removal applies to new sessions: a token issued before it keeps working until it expires, one hour by default. The group only gates something if `Analysts` doesn't already hold `sensor.task`, so take `sensor.task` out of `Analysts` when you adopt it. Analysts then also need the group to save Host Posture rules or make full changes to mitigation records (`mitigation.set`), which require `sensor.task` too (see [Permissions](../8-reference/permissions.md)).
- **`Analysts` cannot create Organization API keys, change billing, or manage users.** That's the point — the hard-to-undo operations stay with `Administrators`.
- **`Viewers` is the one to give to anyone who needs visibility but should never touch anything.** Sales demos, customer success calls, leadership reviews.

Workflow once the groups exist:

1. Create each group once: `limacharlie group create --name <name>`. Use lowercase names (`administrators`, `analysts`, `viewers`, `auditors`, `active-responders`) so the onboarding script below can find them.
2. Find each group's ID: `limacharlie group list`. It lists the groups you own.
3. Add every customer org to each relevant group: `limacharlie group org-add --gid <gid> --oid <customer_oid>`.
4. Set the group's permissions in the **Groups** page or with `limacharlie group permissions-set --gid <gid> --permissions "sensor.list,sensor.get,dr.list"`.
5. Add a user to exactly the group(s) matching their job: `limacharlie group member-add --gid <gid> --email <address>`.
6. When you onboard a new customer, just add the new org to each staff group — every staff member instantly has the right access on the new tenant.

### Customer access goes directly on their org

`limacharlie --oid <customer_oid> user invite --email <address> --role Viewer` (or Operator). The customer contact does not need a LimaCharlie account first: the command creates one and emails them a link to set a password. If their company enforces SSO sign-in, they get an email asking them to sign up instead; run the invite again after they have signed in once. Don't add customer users to any group, ever.

If a customer needs access to multiple of their own orgs (multi-business-unit shops), create a **customer-specific Organization Group** that contains *only* that customer's orgs and *only* that customer's users. Don't mix tenants inside a single group — groups are additive, and a leak there leaks across customers.

### Use Organization API keys for automation, never user keys

Every CI pipeline, every webhook, every adapter, every recurring IaC job should authenticate with an [Organization API key](../7-administration/access/api-keys.md#privileges) scoped to the *minimum* permissions it needs and *only* on the org it operates against. A user API key has the user's full reach across every org they can see. It keeps working after the person leaves, until you remove them from your groups and orgs, and if it leaks, you've exposed every customer.

Permission groupings to use as starting points:

```text
# Reader — for monitoring scripts, dashboards
org.get, sensor.list, sensor.get, dr.list,
insight.det.get, insight.evt.get, investigation.get

# Investigator — for an automated investigation pipeline
above + sensor.task, ext.request, investigation.set

# Detection-engineer — for IaC sync push
above + dr.set, dr.del, plus the .set permission of every hive and
resource type the sync touches, for example fp.ctrl, lookup.set,
query.set, secret.set, ai_agent.set, ext.conf.set,
output.set, ikey.set

# AI-agent operator — what an unattended AI agent's API key needs
org.get, sensor.list, sensor.get, sensor.task, dr.list,
insight.det.get, insight.evt.get, investigation.get,
investigation.set, ext.request, ai_agent.operate, sop.get,
org_notes.get, org_notes.set

# Add lookup.get, lookup.set for a responder that maintains block-lists
```

### Automate the new-customer onboarding

The full checklist is in [Designing Access](../7-administration/access/designing-access.md#new-customer-onboarding-checklist). The condensed version, scriptable today. It assumes the IaC repository and `gitsync.yaml` from the [Git Sync tutorial](mssp-iac-tutorial.md), and that the customer's `orgs/<OID>/index.yaml` is added to the repository by pull request (Part 15).

```bash
#!/usr/bin/env bash
set -euo pipefail

CUSTOMER_NAME="$1"
NEW_OID="$2"
PRIMARY_CONTACT="$3"

# 1. Add the new org to every staff group
for GROUP_NAME in administrators analysts viewers auditors active-responders; do
  GID=$(limacharlie group list --output json \
    | jq -r --arg n "$GROUP_NAME" '.[] | select(.name == $n) | (.gid // .group_id)')
  limacharlie group org-add --gid "$GID" --oid "$NEW_OID"
done

# 2. Subscribe to the standard extension kit
for EXT in ext-infrastructure ext-git-sync ext-cases ext-exfil ext-lookup-manager ext-usage-alerts ext-sensor-cull ext-artifact ext-reliable-tasking; do
  limacharlie --oid "$NEW_OID" extension subscribe --name "$EXT"
done

# 3. Connect the org to the IaC repository: deploy key as a secret, then the Git Sync configuration
jq -Rs '{secret: .}' ~/.ssh/gitsync/id_ed25519 \
  | limacharlie --oid "$NEW_OID" secret set --key gitsync-deploy-key --enabled
limacharlie --oid "$NEW_OID" extension config-set --name ext-git-sync \
  --input-file iac-repo/gitsync.yaml

# 4. Write the secrets that the customer's Email Security and Cloud Security
#    connection records refer to (hive://secret/<name>), from your CI's secret
#    store, before the first pull. One per connection, for example:
#    your-secret-store read acme-m365 | jq -Rs '{secret: .}' \
#      | limacharlie --oid "$NEW_OID" secret set --key acme-m365 --enabled

# 5. Invite the customer's primary contact directly on their own org, and check
#    the outcome: "added", "invite_sent" (they must sign up, or sign in once with
#    their company SSO, then you run the invite again) or "already_member" (their
#    existing role was kept)
INVITE_OUTCOME=$(limacharlie --oid "$NEW_OID" user invite --email "$PRIMARY_CONTACT" \
  --role Viewer --output json | jq -r '.[0].outcome')
if [ "$INVITE_OUTCOME" != "added" ]; then
  echo "Invite for $PRIMARY_CONTACT: $INVITE_OUTCOME. Follow up before handing the tenant over." >&2
fi

echo "Customer $CUSTOMER_NAME connected. OID: $NEW_OID"
echo "Next: merge the pull request that adds orgs/$NEW_OID/index.yaml, then run"
echo "  limacharlie extension request --name ext-git-sync --action apply --oid $NEW_OID"
```

The pull applies your global rules, false-positive rules, outputs, extension settings and per-tier installation keys. Keep the installation keys in `global/installation_keys.yaml` so every customer gets the same tiers. Git Sync never deletes records. It does replace each record it pulls as a whole, so a change made in the org to a record that Git also defines is overwritten on the next pull.

Once that script lives in your team's repo, onboarding a new customer is a 10-minute job, not a 10-hour one.

### Verify access on a cadence

Every quarter, run the [verification checklist](../7-administration/access/user-access.md#verifying-and-reviewing-access) on every production org. Wrap it in a script that posts to a Slack channel, review the same week each quarter:

```bash
for OID in $(limacharlie auth list-orgs --output json | jq -r '.[].oid'); do
  echo "=== $OID ==="
  limacharlie --oid "$OID" user list
  limacharlie --oid "$OID" user permissions list
done
```

---

## Part 11 — Sensor commands and live response

Telemetry's the foundation, detections fire on what you collect — but eventually you'll need to *do* something on a host. That's what the [sensor command catalog](../8-reference/endpoint-commands.md) is for. The commands are designed with restraint: no arbitrary code execution, no covert upload paths. Everything is auditable in the `audit` stream.

### The commands you'll use most

| Command | What it does |
| --- | --- |
| `os_processes`, `os_services`, `os_version`, `netstat` | Enumerate processes, services (Windows), OS version and architecture, and network connections. |
| `os_kill_process` | Kill a process by ID. |
| `deny_tree` | Block a process tree. Used from D&R rules, for example `deny_tree <<routing/parent>>`. |
| `file_get`, `file_hash`, `file_del`, `dir_list` | Pull, hash, or delete a file, and walk a directory. |
| `mem_map`, `mem_strings`, `mem_find_string` | Memory map of a process, strings in its memory, and a string search. |
| `dns_resolve` | Resolve a name from the sensor's point of view. |
| `segregate_network`, `rejoin_network` | Isolate the host and un-isolate it. |
| `yara_scan` | Scan a file or a process with a YARA rule, for example `yara_scan hive://yara/malware-rule --pid 4812`. |
| `history_dump` | Dump events from the sensor's local cache. |
| `fim_add`, `exfil_add` | Add a file-integrity pattern, or start sending an event type, at runtime. |

The arguments differ per command and are listed in the [Endpoint Commands reference](../8-reference/endpoint-commands.md). Run any of them from the **Console** view in the web app, or from the CLI:

```bash
# Fire and forget: the response arrives as an event in the sensor's timeline
limacharlie task send --sid <SID> --task "os_processes"
limacharlie task send --sid <SID> --task 'file_hash "C:\\suspect.exe"'
limacharlie task send --sid <SID> --task "yara_scan hive://yara/malware-rule --pid 4812"

# Wait for the answer (30 seconds by default)
limacharlie task request --sid <SID> --command "os_version" --timeout 60
```

### Cross-fleet tasking

There is no fleet-wide form of `task send`. To run a command on many sensors (say, an audit-time `file_hash` of `/etc/sudoers` on every Linux production host), let the server filter with a [sensor selector](../8-reference/sensor-selector-expressions.md) and loop over the result:

```bash
limacharlie sensor list --online \
  --selector 'plat == linux and "prod" in tags' --output json \
  | jq -r '.[].sid' \
  | while read -r SID; do
      limacharlie task send --sid "$SID" \
        --task 'file_hash /etc/sudoers' \
        --investigation-id audit-2026-Q2
    done
```

`--online` skips sensors that are offline right now, and `--investigation-id` tags every response so you can find them together in the timeline.

For sensors that may be offline at command time, use [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md). It queues the task and executes it when the sensor checks in. It takes a selector itself, so no loop is needed:

```bash
limacharlie extension request --name ext-reliable-tasking --action task \
  --data '{"context":"audit-2026-Q2","selector":"plat==linux and prod in tags","task":"file_hash /etc/sudoers","ttl":172800}'
```

`ttl` is in seconds. The task waits up to `ttl` for an offline sensor to check in. Use a unique `context` per audit or IR engagement so you can correlate results. For a single known sensor, `limacharlie task reliable-send --sid <SID> --command "<task>" --ttl 172800` does the same thing.

### Network isolation as a response action

The most common live-response action is "isolate this host from everything except LimaCharlie". You can task it manually:

```bash
limacharlie endpoint-policy isolate --sid <SID>
limacharlie endpoint-policy rejoin --sid <SID>
```

Or trigger it automatically from a D&R rule:

```yaml
detect:
  event: NEW_PROCESS
  op: contains
  path: event/COMMAND_LINE
  value: ransom-payload.exe

respond:
  - action: report
    name: ransomware-suspected
    metadata:
      level: critical
  - action: isolate network
  - action: extension request
    extension name: ext-dumper
    extension action: request_dump
    extension request:
      target: '{{ "memory" }}'
      sid: '{{ .routing.sid }}'
      retention: 30
```

This is the kind of automation that earns an MSSP its keep at 3am.

---

## Part 12 — Forensics and IR extensions

For the moments when "look in the timeline" is not enough.

### Artifact collection

[Artifact extension](../5-integrations/extensions/limacharlie/artifact.md) collects entire log channels and stores them centrally for IR. Three sources you'll use most:

- **Windows Event Log** — `wel://Security:*`, `wel://System:*`, `wel://Microsoft-Windows-Sysmon/Operational:*`. These stream as `WEL` events in the sensor's timeline and are included in the sensor's flat price. To store the log file itself as an artifact, give the path of the `.evtx` file instead.
- **Mac Unified Log** — `mul://` followed by a macOS log predicate, for example `mul://process == "Safari"`. These stream as `MUL` events in the timeline, also included in the flat price.
- **Network packet capture (Linux)** — tcpdump rules

Configure once per customer; files kept as artifacts are billable per GB-month stored ([[price:artifact_storage]] at list price).

### Memory dumps on demand

The [Dumper extension](../5-integrations/extensions/limacharlie/dumper.md) works on Windows hosts only. It has one action, `request_dump`, and two targets: `memory` (a full memory dump of the host) and `mft` (the NTFS Master File Table, converted to CSV). The dump is uploaded to the [Artifact](../5-integrations/extensions/limacharlie/artifact.md) system for the retention you set, and the local copy is deleted. There is no single-process target. For one process, use `mem_map`, `mem_strings`, or `yara_scan` from Part 11. Common D&R-driven pattern: when a critical detection fires, dump and isolate.

```yaml
respond:
  - action: extension request
    extension name: ext-dumper
    extension action: request_dump
    extension request:
      target: '{{ "memory" }}'    # or '{{ "mft" }}'
      sid: '{{ .routing.sid }}'
      retention: 30               # days to keep
```

Add `ignore_cert: true` only when the host sits behind a TLS-intercepting proxy. The extension does not check for free disk space before a full dump, and the uploaded dumps are billed as external logs, so a multi-gigabyte dump on every detection adds up. Pair the rule with a `suppression` block.

### Velociraptor for deep DFIR

[Velociraptor](../5-integrations/extensions/third-party/velociraptor.md) is the open-source DFIR collector; LimaCharlie can trigger Velociraptor artifacts as a response action. Useful when you want a structured forensic collection (KAPE-style triage, browser history, scheduled tasks, etc.) on demand:

```yaml
respond:
  - action: extension request
    extension name: ext-velociraptor
    extension action: collect
    extension request:
      artifact_list: ['Windows.Triage.Targets']
      sid:  '{{ .routing.sid }}'
      args: '{{ `"Targets=[\"EventLogs\"]"` }}'  # keep the backticks, quotes and backslashes
      collection_ttl: 3600
      retention_ttl: 7
      ignore_cert: false
```

Velociraptor runs on the endpoint through the LimaCharlie sensor. It zips what it collects, and the ZIP is ingested into the [Artifact](../5-integrations/extensions/limacharlie/artifact.md) system, where you can download it. Follow the collection on the `ext-velociraptor` sensor timeline.

### Atomic Red Team for testing detections

The [Atomic Red Team extension](../5-integrations/extensions/third-party/atomic-red-team.md) drives MITRE ATT&CK technique tests on a host so you can verify your detections actually fire. Three steps per test target:

1. **Prepare host** — installs the framework + dependencies on the test host.
2. **Run tests** — executes selected ATT&CK techniques sequentially.
3. **Cleanup host** — removes the framework and reverses prepare changes.

Watch the `ext-atomic-red-team` adapter timeline for `prepare_started`, `test_result`, `run_success`, `cleanup_success` events. Schedule a monthly run against a non-production sensor and treat each missing detection as a backlog item.

### YARA Manager

[YARA Manager](../5-integrations/extensions/limacharlie/yara-manager.md) lets you load YARA rule sets via URL or [ARL](../8-reference/authentication-resource-locator.md). Common pattern:

```text
URL: https://raw.githubusercontent.com/Yara-Rules/rules/master/email/Email_generic_phishing.yar

Or as ARL (directory of rules):
[github,Yara-Rules/rules/email]
```

Once loaded, scan from a D&R rule:

```yaml
respond:
  - action: task
    command: yara_scan hive://yara/malware-rule --pid "{{ .event.PROCESS_ID }}"
    suppression:
      is_global: false
      keys: ["{{ .event.PROCESS_ID }}", "yara-scan"]
      max_count: 1
      period: 1m
```

The suppression block is non-optional — without it, a runaway can YARA-scan the same PID hundreds of times.

### Payload Manager

[Payload Manager](../5-integrations/extensions/limacharlie/payload-manager.md) stores binaries (response tools, custom collectors) that sensors can fetch and execute. Useful for distributing your own incident-response binary fleet without baking it into the sensor.

---

## Part 13 — Threat intelligence and lookups

Threat feeds turn your detection coverage from "what we wrote" into "what the world knows". The [Lookup Manager extension](../5-integrations/extensions/limacharlie/lookup-manager.md) auto-refreshes lookups from URLs (or ARLs) every 24 hours; D&R rules consume those lookups via the `lookup` operator.

### Auto-refresh feeds

The IaC entry — drop this into your global `extension_config` hive:

```yaml
hives:
  extension_config:
    ext-lookup-manager:
      data:
        predefined_lookup_manager_rules:
          - name: alienvault
            arl: '[https,storage.googleapis.com/lc-lookups-bucket/alienvault-ip-reputation.json]'
            tags: [alienvault]
          - name: tor
            arl: '[https,storage.googleapis.com/lc-lookups-bucket/tor-ips.json]'
            tags: [tor]
      usr_mtd:
        enabled: true
```

Every 24 hours the manager re-fetches each feed and updates the corresponding `lookup` hive record. A newly added feed is not fetched until the next cycle unless you click **Manual Sync** on the extension page, so do that after the first deploy.

### Lookup-driven D&R

```yaml
detect:
  event: NETWORK_CONNECTIONS
  op: lookup
  path: event/NETWORK_ACTIVITY/?/DESTINATION/IP_ADDRESS
  resource: hive://lookup/tor

respond:
  - action: report
    name: tor-egress
    metadata:
      level: medium
```

The `?` in the path is the wildcard — match any element of the array. The rule checks the destination of each connection, so it covers outbound traffic. To check both ends, use `event/NETWORK_ACTIVITY/?/?/IP_ADDRESS`. That form also matches inbound connections from a listed address, which an internet-facing host sees often.

### Your own block-lists

When your responder agent (Part 14) confirms a malicious IP, it adds the IP to a `soc-blocked-ips` lookup. A lookup is one hive record holding all of its entries, and `lookup set` writes the whole record, so create it once with its first entry:

```bash
cat > soc-blocked-ips.yaml <<'EOF'
data:
  lookup_data:
    "203.0.113.42": {mtd: "Blocked by SOC - case 142"}
usr_mtd:
  enabled: true
EOF
limacharlie lookup set --key soc-blocked-ips --input-file soc-blocked-ips.yaml
```

To add an entry later, read the record, add the key, and write it back. Passing the `etag` makes the write fail instead of silently overwriting if another agent changed the lookup in between; re-run the command if that happens:

```bash
limacharlie lookup get --key soc-blocked-ips --output json \
  | jq --arg k "198.51.100.7" \
       '{data: (.data | .lookup_data[$k] = {mtd: "Blocked by SOC - case 143"}),
         usr_mtd: .usr_mtd, etag: .sys_mtd.etag}' \
  | limacharlie lookup set --key soc-blocked-ips
```

A standing rule:

```yaml
detect:
  event: NETWORK_CONNECTIONS
  op: lookup
  path: event/NETWORK_ACTIVITY/?/DESTINATION/IP_ADDRESS
  resource: hive://lookup/soc-blocked-ips

respond:
  - action: report
    name: connection-to-soc-blocked-ip
    metadata:
      level: high
```

Same pattern for `soc-blocked-hashes` and `soc-blocked-domains`. This is how an MSSP turns a one-time investigation into ongoing protection automatically.

The rule reports and stops there on purpose. An AI agent fills these lists, and one wrong entry (a shared CDN address, a cloud egress IP, an internal resolver) would cut off every host that talks to it. Let the responder decide on isolation, or gate it behind a human approval (the Feedback extension, below). If you do add `isolate network` here, scope it to a tag such as `vip` or `server`, put a per-sensor `suppression` on it, and tell your analysts that an entry in this list can take a host offline.

### Threat-feed-rule pattern

Many feeds publish signatures, not just IOCs. To use one, fetch the feed on a schedule from your own CI, convert its signatures to D&R rules, and commit them to your IaC repo. Treat the converted rules as untrusted — replay each before enabling, suppress aggressively, classify outcomes for tuning. For IOC feeds, the [threat feed tutorial](../3-detection-response/tutorials/threat-feed-rule.md) shows the lookup rule.

---

## Part 14 — AI: agentic SOC capabilities

LimaCharlie is built to be operated by AI. The API and the CLI cover the platform, and the MCP server exposes a set of platform tools for agents. Where an operation is not available over MCP, such as the file-based `limacharlie sync push`, use the CLI or the API. Any assistant that can run a terminal or use an MCP server can work in your orgs (see [Using the CLI with other Frontier Models](../6-developer-guide/frontier-models.md)). There is no separate charge for using the API, the CLI or the MCP server. Metered operations, such as searches, Playbook runtime and AI Session runtime, bill the same whichever interface starts them. On top of that, [AI Sessions](../9-ai-sessions/index.md) is a managed runtime: it runs agents in isolated containers, started by D&R rules, by schedules, or by your analysts. You bring the model credentials (Claude by default, with Bedrock and Vertex available; see [Bring your own provider](#bring-your-own-provider) below), and the model provider bills you for tokens. LimaCharlie bills the session runtime. See [AI Sessions billing](../9-ai-sessions/index.md#billing).

### Three ways to use it

- **D&R-driven sessions** ([guide](../9-ai-sessions/dr-sessions.md)). A detection fires; a D&R rule's `respond:` block has `action: start ai agent`; an isolated session spins up with the prompt and event context you specify, runs to completion, posts findings (typically to a Cases note), and exits. The agent is an `ai_agent` Hive record, so it is configuration you keep in Git like any other. This is the unattended path and the one this part builds.
- **User sessions** ([guide](../9-ai-sessions/user-sessions.md)). Your analysts *interactively* drive a session that has access to the org through the LimaCharlie CLI. Used for ad-hoc investigation when an analyst wants AI-assisted reasoning over the org's data.
- **SOC Bots** ([guide](../9-ai-sessions/soc-bots.md)). Named AI specialists in the web app, built on user sessions, that keep their own conversations and can work together in a group. There is a ready-made **service provider team**: a practice lead, a tenant onboarding engineer, a multi-tenant detection engineer, a SOC analyst and more. Bots act as the user who owns them, with that user's permissions, and the ready-made ones ask before doing anything that changes the environment. They belong to a person, not to an org, so they are a tool for your staff, not something you deploy through your IaC repo. SOC Bots are rolling out to accounts gradually.

Use D&R-driven agents for the work every customer gets, and SOC Bots or user sessions for the work an analyst or engineer starts by hand.

### Pre-built agent recipes

The [`refractionPOINT/lc-ai`](https://github.com/refractionPOINT/lc-ai) repo ships **AI team** recipes you deploy as IaC. Two fit a first MSSP deployment:

- **[Lean SOC](https://github.com/refractionPOINT/lc-ai/tree/master/ai-teams/lean-soc)** — four agents (triage / investigator / responder / reporter). Simple. The right starting point for an MSSP whose SOC capacity is "me and one other person".
- **[Tiered SOC](https://github.com/refractionPOINT/lc-ai/tree/master/ai-teams/tiered-soc)** — eight agents: triage, L1 investigator, L2 analyst, containment, malware analyst, threat hunter, SOC manager, and shift reporter. Right when you have a real analyst team and want AI to amplify each tier.

The repo has other teams too, such as a baselining SOC for orgs with noisy detections and an intel team. Each team is a set of `ai_agent` and `dr-general` records. To deploy one, ask Claude Code with the lc-ai plugins installed to install it (the `lc-deployer` skill does this), or commit the team's YAML to your IaC repo and let [Git Sync](../5-integrations/extensions/limacharlie/git-sync.md) apply it. The recipes use persistent [AI Memory](../9-ai-sessions/memory.md) so an agent keeps slow-changing facts about a customer between runs.

### Lean SOC architecture in detail

Each of the four recipe agents configures a per-run budget cap (`max_budget_usd`), a value you choose (see [Cost guardrails](#cost-guardrails-on-every-ai-agent)). The cap is optional in the product, so set it on every agent you write. A cheaper model does the high-volume triage, and the stronger model only sees what triage did not dismiss.

```mermaid
flowchart TD
    det[EDR Detection] --> triage["TRIAGE<br/>sonnet, per-run cap"]
    triage -->|Obvious FP| dismissed["Dismissed<br/>cheapest path"]
    triage -->|creates case| inv["INVESTIGATOR<br/>opus, per-run cap"]
    inv -->|FP confirmed| closed["Closed<br/>false_positive"]
    inv -->|"case note: @responder"| resp["RESPONDER<br/>sonnet, per-run cap"]
    resp --> actions[Actions documented on case]
    inv -->|Resolved/Escalated| human["Human review<br/>full documentation"]

    schedule["Every 24h"] --> reporter["REPORTER<br/>sonnet, per-run cap"]
    reporter --> metrics[SOC metrics + SLA monitoring]
```

The design intends most alerts to end at triage or after one investigation, so most of the model spend goes to the few cases that deserve it. How many do depends on your prompts and your tenants' data, so measure it. Measure what your agents cost and what analyst work they took over with [Cost Tracking & Savings](../9-ai-sessions/cost-tracking.md), which works from your own case data and has a fleet view across all your tenants.

### The triage agent — full IaC YAML

This is the agent definition you commit to your control org's `ai_agent` hive. Every customer's triage agent then references it by name (`hive://ai_agent/lean-triage`).

```yaml
version: 3
hives:
  ai_agent:
    lean-triage:
      data:
        anthropic_secret: hive://secret/anthropic-key
        lc_api_key_secret: hive://secret/lean-triage
        prompt: |
          You are the Triage agent in a lean automated SOC. You process all recent
          detections in batch, dismiss obvious false positives, and route remaining
          detections into the correct cases (existing or new) for investigation by
          downstream agents.

          Sessions are serialized via debounce -- only one triage session runs at a
          time per org. When your session ends, any detections that arrived during
          processing will trigger a new session. Process ALL recent detections, not
          just the one that triggered you.

          ## Standard Operating Procedures (SOPs)
          Before starting, check if the org has SOPs (`limacharlie sop list`). If a
          relevant SOP exists, follow it.

          ## Workflow
          1. List recent detections (last hour):
             END=$(date +%s); START=$((END - 3600))
             limacharlie detection list --start $START --end $END --oid <oid> --output yaml
          2. List existing open cases.
          3. Identify unprocessed detections (compare the two lists).
          4. For each, decide: obvious FP (skip), or worth a case.
          5. Group related detections (same sid + related cat).
          6. Route each group to an existing case OR create a new case.
          7. Output a summary: total, in-cases, dismissed, routed, created.

          ## Important Rules
          - NEVER fabricate data. Only report what you actually find.
          - Always use --oid <oid> and --output yaml for CLI commands.
          - Detection timestamps are MILLISECONDS (13 digits). API parameters are
            SECONDS (10 digits). Divide by 1000.
        name: "Lean Triage Batch"
        data:
          oid: routing.oid
        debounce_key: lean-triage
        model: sonnet
        max_turns: 50
        max_budget_usd: <per-session-budget-usd>  # placeholder: set your own per-session budget
        ttl_seconds: 1200
        one_shot: true
        permission_mode: bypassPermissions
      usr_mtd:
        enabled: true
        tags:
          - ai-team:lean-soc:triage
```

The triggering D&R rule (in `dr-general`) is dead simple:

```yaml
version: 3
hives:
  dr-general:
    lean-triage-on-detect:
      data:
        detect:
          target: detection
          op: exists
          path: /
        respond:
          - action: start ai agent
            definition: hive://ai_agent/lean-triage
            suppression:
              is_global: true
              keys: [lean-triage-rate-limit]
              max_count: 20
              period: 1m
      usr_mtd:
        enabled: true
        tags: [ai-team:lean-soc:triage]
```

The combination of `debounce_key: lean-triage` (one session at a time per org) plus `suppression` (rate-limit at 20/min globally) means the agent can never spawn 200 sessions at once during an alert storm — and never miss an alert either, since debounced sessions queue.

### The investigator agent — full IaC YAML

```yaml
version: 3
hives:
  ai_agent:
    lean-investigator:
      data:
        anthropic_secret: hive://secret/anthropic-key
        lc_api_key_secret: hive://secret/lean-investigator
        prompt: |
          You are the sole Investigator in a lean automated SOC. You handle the full
          investigation lifecycle -- from initial triage through deep analysis to
          conclusion. Combine L1 + L2: systematic evidence gathering, timeline
          reconstruction, scope assessment, lateral movement hunting, root cause.

          You will receive a case_number and an oid (organization ID).

          ## Workflow
          1. Mark investigating:
             limacharlie case tag add --case-number <n> -t investigating --oid <oid>
             limacharlie case update --case-number <n> --status in_progress --oid <oid>
          2. Get case details.
          3. For each linked detection, get the full record.
          4. Investigate the context: process tree, network, file ops, registry,
             other detections in the same time window on the same sensor.
          5. Assess scope: same IOCs / same detection on other sensors / lateral
             movement signs / affected accounts.
          6. Root-cause analysis if suspicious: trace the chain back to initial
             access, map techniques to MITRE ATT&CK.
          7. Document findings — fill EVERY case section: Summary, Conclusion,
             Analysis notes, Entities (IOCs), Telemetry references.
          8. Signal containment if confirmed malicious — add a note tagged
             @responder with sensors to isolate, IOCs to block, accounts to disable.
          9. Determination + close out:
             - clearly FP → classification false_positive, status closed
             - confirmed malicious → classification true_positive, status in_progress,
               tag needs-escalation
             - suspicious but unclear → classification pending, status in_progress,
               tag needs-escalation
        name: "Lean Investigator Case"
        data:
          oid: routing.oid
          case_id: event.case_id
          case_number: event.case_number
          event_id: event.event_id
        model: opus
        max_turns: 50
        max_budget_usd: <per-session-budget-usd>  # placeholder: set your own per-session budget
        ttl_seconds: 1800
        one_shot: true
        permission_mode: bypassPermissions
      usr_mtd:
        enabled: true
        tags:
          - ai-team:lean-soc:investigator
```

Triggered on case creation:

```yaml
version: 3
hives:
  dr-general:
    lean-investigator-on-case-created:
      data:
        detect:
          event: case_created
          op: exists
          path: event/case_id
        respond:
          - action: start ai agent
            definition: hive://ai_agent/lean-investigator
            suppression:
              is_global: true
              keys: [lean-investigator-rate-limit]
              max_count: 10
              period: 1m
      usr_mtd:
        enabled: true
        tags: [ai-team:lean-soc:investigator]
```

### The responder agent: what it actually does

The responder starts when the investigator adds a case note that mentions `@responder` (the recipe's D&R rule also checks that the note's author holds `ai_agent.exec`). For a critical-severity case with confirmed malicious activity, the recipe's prompt tells the responder to isolate sensors and block IOCs on its own, without waiting for a human. For every other case it only documents recommended actions.

The recipe is designed for autonomous containment, not an approval-gated flow. The recipe prompt can ask for approval through the Feedback extension, but it says to keep auto-containing critical cases even when an SOP directs approval, so an SOP does not turn this off. If your service requires a human to approve isolation, take the capability away from the agent instead of asking it to hold back:

- Do not give the responder's API key `sensor.task` (the permission that isolates a sensor), and drop `lookup.set` if blocking IOCs also needs approval.
- Add the isolation and lookup commands to the agent's `denied_tools` ([Tool Permissions](../9-ai-sessions/tool-permissions.md)).
- Have the agent record its recommendation on the case, then let an analyst, or a separate step that holds the permission, carry it out after approval.

These are the CLI commands the recipe's responder prompt uses for these actions (CLI 5.13.0):

```bash
# Network isolation
limacharlie endpoint-policy isolate --sid <sid> --oid <oid>

# Block hashes / IPs / domains via SOC-managed lookups
# (the get | jq | set pattern from Part 13, once per lookup: soc-blocked-hashes,
#  soc-blocked-ips, soc-blocked-domains)
limacharlie lookup get --key soc-blocked-ips --output json --oid <oid> \
  | jq --arg k "<ip>" \
       '{data: (.data | .lookup_data[$k] = {mtd: "Blocked by SOC - case <n>"}),
         usr_mtd: .usr_mtd, etag: .sys_mtd.etag}' \
  | limacharlie lookup set --key soc-blocked-ips --oid <oid>

# Optional human approval, if the prompt directs the agent to use it
limacharlie feedback request-approval \
  --channel <slack-channel> \
  --question "Case #<n>: Isolate sensor <hostname> (<sid>)?" \
  --destination case --case-id <n> \
  --timeout 300 --timeout-choice denied --oid <oid>
```

The [Feedback extension](../5-integrations/extensions/limacharlie/feedback.md) `request-approval` is the right hook for "AI is about to do something irreversible — get a human nod first". Default the timeout to a denial. It only gates what the agent's prompt tells it to gate, so pair it with the permission limits above.

### The reporter agent — sample output

The reporter runs once per day per customer and posts a summary into the case stream (and optionally to Slack). The format the lean-soc reporter produces:

```text
## SOC Daily Report — 2026-05-08

### Health Check
- Stale tags cleaned: 7
- SLA breaches detected: 1 (case #142, MTTR exceeded by 32m)
- Abandoned cases flagged: 2

### Key Metrics (Last 24 Hours)
| Metric                | Value |
|-----------------------|-------|
| Total Cases Created   | 47    |
| Cases Closed (FP)     | 38    |
| Cases Closed (TP)     | 5     |
| Open Backlog          | 4     |
| Mean Time to Acknowledge | 8m  |
| Mean Time to Resolve     | 47m |

### Severity Breakdown
| Severity | New | Closed | Open |
|----------|-----|--------|------|
| Critical | 1   | 1      | 0    |
| High     | 6   | 5      | 1    |
| Medium   | 14  | 11     | 3    |
| Low      | 26  | 26     | 0    |

### Notable Incidents
- Case #142: Confirmed PowerShell encoded-command from ACME-WS-014.
  Investigation found credential theft attempt; reset password, blocked
  destination IP. MTTR 4h 32m (SLA: 4h).

### Recommendations
- Detection "exec-from-downloads" fired 18× in 24h; 17 closed FP. Review
  for tuning (likely vendor installer pattern).
```

### Cost guardrails on every AI agent

Every D&R-driven agent should set:

- `max_budget_usd` — hard cap on model spend per session, in USD. You choose it per agent. The Lean SOC recipe gives the investigator a larger cap than triage, responder and reporter; start from those and adjust from what [Cost Tracking & Savings](../9-ai-sessions/cost-tracking.md) shows. Enabled agents with no cap are flagged in the fleet view.
- `max_turns` — limits conversation length even if the budget allows more.
- `ttl_seconds` — wall-clock kill switch (cap is 24h).
- `permission_mode: bypassPermissions` — for unattended automation, otherwise tool calls block on a non-existent human approver.
- `one_shot: true` — finishes the task and exits (default for D&R-triggered).
- `idempotent_key` and/or `debounce_key` — so a detection storm doesn't trigger 200 sessions at once. `idempotent` drops duplicates; `debounce` queues them.
- D&R `suppression` block on the triggering rule — global rate limit (20/min for triage, 10/min for investigator).
- For a view across tenants, **Fleet Billing → AI Spend** rolls AI spend and savings up for every managed org. Per-tenant detail is on each org's AI Agents usage page.

### Bring your own provider

Agents run on Claude by default. To route Claude through your own AWS or GCP account instead of Anthropic directly (compliance, billing consolidation), use the `bedrock:` or `vertex:` block on the `ai_agent` record instead of `anthropic_secret`. See [Alternative AI Providers](../9-ai-sessions/alternative-providers.md). Same agent, different transport. User sessions and SOC Bots can also run on OpenAI, Google Gemini or OpenRouter with the user's own credentials ([AI Providers](../9-ai-sessions/providers.md)). To run an unattended agent on another vendor, set `provider` and `credentials` on its `ai_agent` record.

### Event data is untrusted

A command line, a file name or an email subject is chosen by whoever caused the event, and that is not always you. Pass event fields to an agent through `data:`, never by templating them into `prompt:`. The platform labels the extracted `data:` values as untrusted in the prompt, and the agents above pass only what they need (`data: oid: routing.oid`). That label is an instruction to the model, not a security boundary. Limit what the agent can do separately: give each agent only the API key permissions its job needs, and keep destructive actions behind a human approval step or out of its permissions. The sample responder, for one, contains critical cases on its own (see [the responder section](#the-responder-agent-what-it-actually-does)). See [Untrusted event data](../9-ai-sessions/dr-sessions.md#untrusted-event-data).

### Turn repeated investigation steps into a Playbook

The cheapest token is the one the model never reads. When you see an agent run the same steps in the same order on every case (pull the process tree, resolve the parent hash, check a lookup, list the other sensors with that hash), stop paying for the model to rediscover them. Ask the AI to write those steps as a deterministic Python [Playbook](../5-integrations/extensions/limacharlie/playbook.md) and call it instead. A Playbook is a Python function stored as a record in the `playbook` hive, so it is code you review and keep in Git, and a run is billed for its execution time (whole seconds, one-second minimum), not for tokens. The agent then reads the structured result and spends its tokens on the judgement.

A good first prompt for a user session or a SOC Bot:

```text
Look at the last 20 cases the triage agent closed. List the investigation
steps that were identical every time. Write them as one Python playbook
that takes a sensor ID, runs those steps with the
LimaCharlie SDK, and returns the results as a dictionary. Dry-run it on
three of those cases and show me the output before saving it.
```

Then save it (the record's data is a `python` field holding the code, as in the [Playbook IaC example](../5-integrations/extensions/limacharlie/playbook.md#infrastructure-as-code)) and call it from an agent or from a rule:

```bash
limacharlie playbook set --key enrich-detection --input-file enrich-detection.yaml --enabled

# From an agent (the session's CLI) or by hand:
limacharlie extension request --name ext-playbook --action run_playbook \
  --data '{"name": "enrich-detection", "credentials": "hive://secret/playbook-key", "data": {"sid": "<sid>"}}'
```

```yaml
# From a D&R rule. The request is asynchronous: the rule does not get the
# returned data. Use this when the playbook acts on its own, for example
# by returning a detection (see the notes below).
- action: extension request
  extension name: ext-playbook
  extension action: run_playbook
  extension request:
    name: '{{ "enrich-detection" }}'
    credentials: '{{ "hive://secret/playbook-key" }}'
    data:
      sid: routing.sid
```

Notes on how this works:

- The request carries the playbook `name`, an API key `credentials` reference (the key becomes the `sdk` the playbook runs with, so give it only the permissions the steps need; without `credentials` the playbook gets no SDK) and a `data` object that arrives in `data["data"]`. The agent's own key needs `ext.request` to call it.
- A playbook returns a dictionary with optional `data`, `error`, `detection` and `cat` keys. Returning `detection` makes the playbook raise a detection, so the same code can enrich and alert. That is the only result a rule-triggered playbook can surface: a D&R rule does not receive the returned `data`, and a `start ai agent` action never sees it. To get a result into an agent, have the agent call the playbook itself with the CLI, as above.
- Playbooks are a LABS extension. A run is limited to 10 minutes. Do not rely on state surviving between runs: write each playbook to depend on its explicit inputs and current telemetry, and keep it to a single focused job.
- Keep the AI for the work that varies. Keep anything that is the same every time in a Playbook or a D&R rule.

### Day-1 deployment

If you only deploy *one* AI thing on day 1, deploy **triage**:

1. Store your Anthropic API key as a Hive Secret: `limacharlie secret set --key anthropic-key ...`
2. Create an Org API key with the AI-agent-operator permission set (Part 10) and store it as `lean-triage`. It must include `ai_agent.operate`, or the agent cannot work in the org.
3. Push the triage `ai_agent` record and the corresponding `dr-general` rule.
4. Optionally write your escalation rules as [SOPs](../9-ai-sessions/sops.md). The triage prompt above checks for them before it starts, so your triage policy (which detections to dismiss, which hosts matter most) is applied, not guessed. An SOP is guidance to the model, not an enforcement step. Enforce limits with API key permissions and `denied_tools`.
5. Wait for the next detection. Watch the Live Feed.

Even at low alert volumes, this saves your L1 hours per day and scales linearly because each session is independent.

---

## Part 15 — Infrastructure as Code: the part that makes you scalable

Up to this point you may have been clicking buttons. That works for experimentation. It does not work for an MSSP. The moment you have your second customer, every config you care about needs to be in a Git repo, and that repo needs to be the source of truth.

The [Git Sync extension](../5-integrations/extensions/limacharlie/git-sync.md) is the way to do it. It connects each org to one private repository over SSH with a deploy key. A merge to `main` is applied to every org on a schedule, or on demand. The `limacharlie sync` CLI does the same job from your own machine or from CI, and is covered at the end of the tutorial.

The step-by-step guide is its own page: **[Tutorial: Run Your MSSP from Git with Git Sync](mssp-iac-tutorial.md)**. It creates the orgs, the repository and the deploy key, bootstraps the repository from what you built by hand, splits it into shared and per-customer files, schedules the pulls, and onboards a new customer.

### What you need to know before you start

- **One repository, one folder per org.** An org reads only `orgs/<OID>/index.yaml`. That file includes shared files, usually from a `global/` folder, so a rule is written once and reaches every customer. Customer-specific files go next to that customer's `index.yaml`. A layout such as `customers/acme/main.yaml` cannot be read by Git Sync.
- **Use the `hives:` form.** Detection rules, false-positive rules, lookups, saved queries, YARA and AI agents live under `hives:`. The settings of Exfil, Integrity and Artifact are records of the `extension_config` hive (`ext-exfil`, `ext-integrity`, `ext-artifact`). The old top-level `rules`, `fps`, `integrity`, `exfil`, `artifact` and `yara` sections are ignored by Git Sync.
- **Product configuration goes through Git Sync too.** It syncs the hives that `limacharlie extension schema --name ext-git-sync` lists, which include Email Security (`mailsec_provider`, `mailsec_policy`, `dr-mail`), Cloud Security (`cloudsec_*`) and Host Posture (`host_posture_rule`, coming soon). Each hive has its own switch, off by default. An org subscribed to Git Sync before it carried these hives needs a one-time `limacharlie extension rekey --name ext-git-sync` by an Owner; see [Git Sync](../5-integrations/extensions/limacharlie/git-sync.md#email-security-cloud-security-and-host-posture).
- **A pull never deletes.** Git Sync adds and updates. A rule you remove from Git keeps running in the org until you delete it there. The tutorial shows the two-step removal.
- **Secrets stay out of Git.** Every credential in your YAML is a `hive://secret/<name>` reference. The secrets live in each org's `secret` hive and are created out-of-band, including the deploy key itself. Never enable the `secret` hive in Git Sync.
- **Schedules are hourly at the fastest.** Pull and push each take `-`, `1h`, `3h`, `6h`, `12h`, `24h` or `168h`. For a change that cannot wait, press **PULL FROM GIT** or run `limacharlie extension request --name ext-git-sync --action apply`.
- **Bootstrap with a push.** Configure Git Sync, press **PUSH TO GIT** in the control org, and the extension writes `exports/orgs/<OID>/` for you. Then move what you want to keep into `global/` and `orgs/<OID>/`.

Email Security and Cloud Security connections are records like any other: put them in the customer's folder and include them from its `index.yaml`. A connection's `credentials` field (on an IMAP connection, each mailbox's) is a `hive://secret/<name>` reference. Hive accepts nothing else there, so no credential reaches the repository. In CI, for each org, write the secrets those references name with `limacharlie secret set`, from your CI's secret store, before the first pull that includes the connection. Email Security refuses a connection whose secret does not exist yet. Each provider's setup page shows the secret's format, for example [Microsoft 365](../email-security/provider-setup/microsoft-365.md) and the Cloud Security [provider setup](../cloud-security/providers.md) pages. Leave Git Sync's own `secret` switch off.

A merge reaches only the orgs set up for it. Each org pulls on its own schedule, applies only the config types enabled in its Git Sync configuration, and reads only the files its `index.yaml` includes. A new org gets nothing until you subscribe it and add its folder. A merge also does not install sensors: the installation key definition can come from Git, but you create each customer's key in their org and hand it to their IT team.

That's the whole IaC loop. The Git repo is the source of truth, your IdP gates who can merge to `main`, every change is reviewed, every deploy is replayable.

---

## Part 16 — Cost guardrails and operational hygiene

Pay-as-you-go is great until a misconfigured adapter ingests terabytes in a weekend. Set the guardrails on day 1, in the template, so every customer gets them automatically. Filter at the source (Part 5) and review each org's **Billing & Usage** page on a schedule to catch ingestion spikes. Usage Alerts, below, do not watch ingestion volume.

### Subscribe Usage Alerts on every customer org

[Usage Alerts](../5-integrations/extensions/limacharlie/usage-alerts.md) creates managed D&R rules that fire detections (so they hit your existing alert pipeline) when a SKU exceeds a threshold over a window. The supported SKUs are `output_data` (data sent out through outputs), `artifacts_downloaded` and `replay_events`. It cannot alert on external ingestion volume or on sensor count. Useful presets to ship in the template:

- `output_data` over a threshold you choose, per 30 days → fire detection. This catches an output sending far more than planned.
- `artifacts_downloaded` over a threshold → fire detection.
- `replay_events` over a threshold → fire detection.

The IaC entry that creates one of these:

```yaml
hives:
  extension_config:
    ext-usage-alerts:
      data:
        usage_alert_rules:
          - enabled: true
            limit: 1024                        # MB
            name: Output data over threshold
            sku: output_data
            timeframe: 43200                   # minutes (30 days, the max)
      usr_mtd:
        enabled: true
```

Sync runs every hour; first sync is manual via the **Sync Usage Alert Rules** button or by running it again after deploying.

### Sensor Cull keeps fleets clean

The [Sensor Cull extension](../5-integrations/extensions/limacharlie/sensor-cull.md) automatically removes sensors that haven't checked in for N days. Without it, decommissioned hosts pile up in your sensor list and reports. Rules run once a day and live in the extension's config. Each rule has a `rule_name`, a `ttl` in days, and a `tag` or a `selector`. A sensor is culled as soon as *any* rule that matches it has expired, so rules must not overlap: a catch-all 30-day rule would cull VIP hosts at 30 days no matter what a longer VIP rule says. Default to 30 days for everything except VIP hosts, keep those 90, and deploy on every customer:

```yaml
hives:
  extension_config:
    ext-sensor-cull:
      data:
        rules:
          - rule_name: stale-30d
            selector: '"vip" not in tags'
            ttl: 30
          - rule_name: vip-stale-90d
            tag: vip
            ttl: 90
      usr_mtd:
        enabled: true
```

You can also run the rules on demand with the extension's `run` action.

### Audit trail review on a cadence

Once a quarter, sweep the audit log of every customer org and the activity log of every staff group: who added users, who changed permissions, who modified rules, who rotated secrets. The CLI commands are in [Verifying and Reviewing Access](../7-administration/access/user-access.md#verifying-and-reviewing-access). Wrap them in a script that posts a summary to a Slack channel; review it the same week each quarter.

### Sleeper everything you're not actively using

If a customer's onboarding has stalled, tag their installed sensors `lc:sleeper`. They are then billed for connected time only ([[price:sleeper]] per sensor per 30 days at list price) instead of the full endpoint rate. Billing must be enabled on the org. Raise the quota before you remove the tag to wake them (it takes up to about 10 minutes), once the customer's IT readiness is fixed.

### Replay before you trust a new rule in production

The [Replay service](../5-integrations/services/replay.md) lets you rerun a rule against the past N days of telemetry from an org. Always replay a new rule against at least 7 days of customer data before declaring it production-ready. Replay is cheap; tuning a noisy rule in production is expensive.

### Output billing — pay attention to volume

[Output billing](../5-integrations/outputs/billing.md) is at cost ([[price:outputs]] per GB at list price), on what you send out, except GCP outputs (`gcs`, `pubsub`, `bigquery`) delivered in the datacenter's own region, which are not billed. Heavy SIEM forwards on the `event` stream of a 500-sensor customer add up. For each customer, decide:

- Is `event` going off-platform? If yes, filter hard (see [Part 9](#filter-outputs-before-they-leave-the-platform)).
- Is `audit` going off-platform? Yes — always, to immutable storage. Audit volume is tiny, cost is irrelevant.
- Is `detect` going off-platform? Usually, to the customer's SIEM or your own SOAR. Volume is low.
- Is `deployment` going off-platform? Usually no — read it from the platform on demand.

### Feedback loop on detection quality

Every closed case carries a classification (`true_positive` / `false_positive`). Sort detection rules by FP rate quarterly. Anything above ~70% FP rate gets tuned or retired — it's costing your analysts attention they should be spending elsewhere. The Cases reporting endpoint surfaces this:

```bash
limacharlie case report \
  --from "$(date -d '30 days ago' -Iseconds)" \
  --to "$(date -Iseconds)"
```

---

## Part 17 — End-to-end smoke test

Before declaring a customer onboarding "done", run this 15-minute end-to-end smoke test. Each step should produce a visible, expected result.

### 1. Sensor connectivity

- Install the EDR sensor on a single test host (the customer's IT contact's own laptop is ideal — they want it tested anyway).
- In the web app: **Sensors → <hostname>** should show `Online` within ~30 seconds of install.
- Click **Live Feed**; you should see process / network / DNS events streaming.

### 2. Telemetry from each adapter

For each connected adapter, run the test from the table in Part 5's "Day-1 telemetry smoke test" and verify the event reaches the platform.

### 3. A test detection fires

On the test host, run:

```text
# Windows
cmd.exe /c whoami /all

# Linux
sudo cat /etc/passwd

# macOS
id
```

Expected: a detection from one of your own baseline rules appears in **Detections** within ~10 seconds. Push the `whoami-execution` rule from Part 1 first: save it as `whoami-execution.yaml` and run `limacharlie dr set --key whoami-execution --input-file whoami-execution.yaml --enabled` (see Part 6, Step 6). Then run the Windows command. The Linux and macOS commands only fire if you have a rule of your own that matches them. You can't read Soteria's rules, so don't count on a specific Soteria rule firing on these commands.

### 4. A case is created

If the Cases extension is subscribed in `all` mode, the detection above should create a case. Open **Cases** in the web app and find it.

### 5. The alert is delivered

If you wired Slack output on the `detect` stream, the detection should appear in the configured Slack channel within ~30 seconds. If you wired PagerDuty for high-severity, fire a high-severity test by tagging the test detection rule with `level: high` and re-running the trigger.

### 6. The output works

Check the destination — the S3 bucket has new files, the SIEM has new events, the BigQuery table is populating.

### 7. The AI agent runs (if deployed)

Trigger another detection. Watch the **AI Sessions** view (or `limacharlie ai session list`) for a new session. Open it, watch the live transcript. After a minute or two, check the case — you should see notes from the agent, status changed to `in_progress` or `closed`, classification set, IOCs attached as entities.

### 8. IaC round-trip

Run a pull from the customer's repository folder, twice:

```bash
limacharlie extension request --name ext-git-sync --action apply --oid <customer_oid>
limacharlie extension request --name ext-git-sync --action apply --oid <customer_oid>
```

Then read the latest `apply` event on the Git Sync sensor (the commands are in [Step 8 of the tutorial](mssp-iac-tutorial.md#step-8-pull-for-the-first-time-and-check-it-worked)). Expected: the second run lists no records under `changed` and every record under `unchanged`. The org matches Git. If records keep appearing under `changed`, something else is editing them, or two files define the same record. Find out why before declaring this done.

### 9. Audit log forwarding works

Make any visible change in the org (add a tag to the test sensor). The change should appear in `audit` stream within seconds, and within minutes in your audit-archive S3 bucket.

### 10. Access verification

Run the Part 10 access verification script. Confirm the user list matches what you intended.

If all 10 pass, the customer is genuinely production-ready. If any fail, fix before going live.

---

## Part 18 — Onboarding playbook (the one-page version)

Print this. Put it in your runbook.

```text
NEW CUSTOMER ONBOARDING — TARGET: <60 MINUTES

Pre-work (you, before kickoff):
  [ ] Confirm region (US/EU/etc.) with customer
  [ ] Confirm telemetry sources they want connected
  [ ] Confirm contact emails for direct access
  [ ] Confirm SIEM/storage destinations (if any)
  [ ] Customer assigns an IT contact for installs

The org:
  [ ] Create customer org in target region
  [ ] Run onboarding script (Part 10)
    - Adds to staff Organization Groups
    - Subscribes standard extension kit
    - Stores the Git Sync deploy key and configuration
    - Writes the secrets the customer's connection records refer to
    - Invites customer's primary contact
  [ ] Merge the PR adding orgs/<OID>/index.yaml to the IaC repo, then run a pull
      (baseline rules, outputs, extension settings and per-tier installation keys)
  [ ] Verify Strict SSO enabled on customer's domain (if applicable)

Telemetry:
  [ ] Hand customer the install commands + key strings
    - Windows PowerShell snippet
    - Linux .deb + debconf one-liner
    - Mac shell + reminder about the system extension, network filter and Full Disk Access prompts
  [ ] Set up M365 / Workspace adapter (if applicable)
  [ ] Set up identity adapter — Okta / Entra / Duo
  [ ] Set up cloud control plane — CloudTrail/Event Hub/Pub-Sub
  [ ] Verify first events arrive on each connected source (Part 5 smoke test)

Detection:
  [ ] Soteria EDR ruleset subscribed (and AWS/M365 if applicable)
  [ ] AI-generated rules for the customer's priorities and ATT&CK techniques,
      validated, unit-tested and replayed
  [ ] Baseline custom rules applied via IaC
  [ ] Replay all baseline rules over last 24h, review noise

Alerting:
  [ ] Cases enabled, severity & SLA mapped per contract
  [ ] Slack/Teams channel webhook configured
  [ ] PagerDuty (if SLA tier requires paging)
  [ ] Audit stream forwarded to immutable storage

AI (recommended):
  [ ] Anthropic key + LC API keys stored in secret hive
  [ ] Triage agent deployed (lean-soc/triage)
  [ ] Optional: investigator + responder + reporter

Hand-off:
  [ ] 10-step end-to-end smoke test (Part 17) all green
  [ ] Walkthrough call with customer (sensor view, detections, cases)
  [ ] Internal sign-off — engineers + analysts reviewed posture
  [ ] Customer-facing runbook delivered (sensor install, what to expect)
```

If your team can't run this list in under an hour by month two, you're missing automation. Invest there.

---

## Part 19 — A maturity ladder for the first year

A pragmatic path, not a marketing taxonomy.

**Month 1 — Visibility.** EDR + identity + M365/Workspace ingested for one or two friendly customers. Soteria EDR running, plus a first set of AI-generated rules for each customer's priorities. Cases on. Slack alerts. IaC repo exists, single org committed.

**Month 2 — Repeatability.** Onboarding script. Customer-org template. Git Sync pulling on every org, and exporting from the control org. Staff groups in place. Strict SSO enforced. Audit forwarded.

**Month 3 — Automation.** Triage agent live on every customer. Lean-SOC investigator on the highest-tier customers. False-positive rules per customer. Output allowlists deployed. Usage alerts deployed. Lookup Manager refreshing public threat feeds. End-to-end smoke test scripted for new onboardings.

**Months 4–6 — Differentiation.** Custom detections specific to your customer verticals (industry-specific, e.g. healthcare-MFA-bypass patterns, fintech transaction-anomaly). Per-customer AI agent specialization. Threat-feed-driven rules from your own intel. Tiered-SOC if your analyst headcount supports it. Atomic Red Team running monthly. SOPs documented per customer for the AI agents to follow.

**Months 7–12 — Scale and hardening.** Customer-facing dashboards (BigQuery + Looker Studio, or a custom portal driven by Cases WebSockets). Multi-region presence if your customer geography requires it. Dedicated `administrators-prod` group with CI-only writes; humans only break-glass. Quarterly access reviews automated. Sleeper-mode IR offering productized. SOC-as-a-Service offering bundled (lean-soc + your own ops on top).

You'll deviate. That's fine. The point is to have a direction.

---

## Part 20 — Suggested next steps

What to read next, in priority order, when you finish this article:

Start with [Recommended Deployment for MSSPs](mssp-deployment/index.md): which products to deploy in what order, how each is configured as code, and what they do together. Then:

1. **[Designing Access](../7-administration/access/designing-access.md)** — the operational details of staff/customer access at scale.
2. **[Cases](../5-integrations/extensions/limacharlie/cases.md)** — the case lifecycle, SLA mechanics, classification, reporting.
3. **[D&R Rule Building Guidebook](../3-detection-response/tutorials/dr-rule-building-guidebook.md)** — patterns and traps when writing rules that will live in production for years.
4. **[LCQL Examples](../4-data-queries/lcql-examples.md)** — a dense reference of working hunts. Skim to learn the language by analogy.
5. **[Git Sync tutorial](mssp-iac-tutorial.md)**, the **[Git Sync reference](../5-integrations/extensions/limacharlie/git-sync.md)** and **[Infrastructure](../5-integrations/extensions/limacharlie/infrastructure.md)** — the IaC details glossed over here.
6. **[AI Sessions: D&R-Driven](../9-ai-sessions/dr-sessions.md)** — once you have alert volume worth triaging.
7. **[Response Actions reference](../8-reference/response-actions.md)** + **[Endpoint Commands](../8-reference/endpoint-commands.md)** — the full `respond:` action grammar and the full sensor command catalog.
8. **[Permissions reference](../8-reference/permissions.md)** — when you outgrow the predefined roles.
9. **[lc-ai repo](https://github.com/refractionPOINT/lc-ai)** — pre-built AI agents and teams, and the Claude Code plugins that deploy them.

What to do next, in priority order, in your control org:

1. Follow the [Git Sync tutorial](mssp-iac-tutorial.md): bootstrap a Git repo from your control org and connect it with Git Sync.
2. Onboard a real friendly customer end-to-end with the playbook above. Time it. Improve the slow steps.
3. Wire `audit` stream forwarding on every org. Stop waiting until you need it.
4. Deploy the lean-soc triage agent. Get one full week of automated triage data before deciding whether to deploy the rest of the team.
5. Run the access-review checklist from [Verifying and Reviewing Access](../7-administration/access/user-access.md#verifying-and-reviewing-access) once. Then schedule it.
6. Schedule a monthly Atomic Red Team run against a non-prod sensor. Treat each missing detection as a backlog item.
7. Pick one customer-vertical-specific detection to build per quarter. Build expertise; differentiate.

Welcome to running an MSSP on a public-cloud security platform. The leverage is real — most of what historically took an MSSP weeks now takes hours — but the leverage cuts both ways. Set the guardrails, codify the configs, automate the onboarding, and the platform pays you back every month.

---

## See also

- [Security Service Providers (MSSP, MSP, MDR)](use-cases/mssp-msp-mdr.md) — the higher-level platform-fit overview for service providers.
- [What is LimaCharlie?](what-is-limacharlie.md) and [Core Concepts](core-concepts.md) — fundamentals.
- [Quickstart](quickstart.md) — single-tenant, get-something-running version.
- [Sleeper Mode](../2-sensors-deployment/endpoint-agent/sleeper.md) — the IR-SLA superpower.
- [Sensor Selectors](../8-reference/sensor-selector-expressions.md) — for tag-based segmentation as you grow.
- [LCQL Examples](../4-data-queries/lcql-examples.md), [Query Console UI](../4-data-queries/query-console-ui.md), [Query CLI](../4-data-queries/query-cli.md) — querying and threat hunting.
- [Endpoint Commands](../8-reference/endpoint-commands.md) and [Response Actions](../8-reference/response-actions.md) — the live-response and rule-response catalogs.
- [Permissions reference](../8-reference/permissions.md) — when you outgrow the predefined roles.
- [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md) and [Feedback](../5-integrations/extensions/limacharlie/feedback.md) — for offline tasking and human-in-the-loop approvals.
