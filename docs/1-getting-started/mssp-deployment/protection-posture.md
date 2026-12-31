---
description: How an MSSP should deploy LimaCharlie's proactive protection and posture products across many tenants, including Cloud Security, Email Security, Vulnerability Reporting, Application Control, Integrity, YARA, EPP, Host Posture, Deception and Mitigations.
---

# Protection and Posture

Part of [Recommended Deployment for MSSPs](index.md).

Detection tells you something happened. The products on this page work before that: they find the weak configuration, the unpatched package and the forwarding rule before an attacker does, and they stop programs that should never run. For a provider, they are also the easiest part of the service to show a customer, because each one produces a list of things to fix.

Three patterns repeat across all of them:

- **Each product is configured by records.** Policies, rules and connections are YAML you keep in Git and push to every tenant. Git Sync carries most of them: Application Control, Email Security, Cloud Security and Host Posture records, and the `extension_config` records of the others. Network Control and mitigation records are the exceptions: set those from CI. Credentials stay out of the repository. See [Operations](operations.md#what-to-keep-out-of-git-sync).
- **Sensor tags decide where each one applies.** App Control policies, Host Posture rules, Deception policies, the Mitigations scope and Integrity rules all target tags. Put the tags on the installation keys and a new machine falls under the right policies from enrollment. Each product then acts on its own schedule: App Control on the sensor's next sync, Host Posture on its next sweep, Deception at first connection when its policy places decoys on new sensors. Moving a machine between stages is a tag change.
- **Each product writes events into the same organization.** Findings and hits become events. D&R rules, shipped or yours, turn the ones you care about into detections, and Cases picks those up. See [What the products do together](synergy.md).

## Cloud Security

**What it is.** Agentless posture for the customer's cloud and SaaS accounts in the same tenant: inventory and misconfigurations, attack paths, identity and permission analysis, data you declare sensitive, compliance frameworks, a merged asset inventory with coverage gaps (CAASM), a User and Host directory (Entities), [mail posture rules](../../cloud-security/mail-posture-rules.md) and [Code Security](../../cloud-security/code-security/index.md). It connects to AWS, GCP, Azure, Okta, Entra ID, Google Workspace, GitHub, GitLab and more with read-only credentials. See [Cloud Security](../../cloud-security/index.md).

**When.** After the customer's cloud and identity accounts are known. Turn it on even for customers with little cloud: Entities and the asset inventory work from LimaCharlie sensors alone, and other products join on them.

**At scale.** Each connection is a `cloudsec_provider` record with its credential in the `secret` hive. Policies (classification, coverage expectations, suppressions, SLAs) are `cloudsec_policy` records. Git Sync carries all four `cloudsec_*` hives: keep the records in your repository and turn on their switches in each tenant's Git Sync settings (see [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#email-security-cloud-security-and-host-posture)). The provider records hold only `hive://secret/` references, so write each tenant's credentials into its `secret` hive from CI, not from Git. The docs show [onboarding a tenant](../../cloud-security/automation.md#onboarding-a-tenant), a [multi-tenant policy push](../../cloud-security/automation.md#multi-tenant-policy-push) and the [record reference](../../8-reference/cloud-security-api-iac.md). For the cross-tenant view, `limacharlie cloudsec fleet overview` rolls risk up across the organizations you manage (see [Cloud Security CLI](../../cloud-security/cli.md)).

**What it produces.** A worklist of findings ranked by risk, and `cloud_finding.created`, `.closed` and `.still_open` events in the tenant's event stream. The Cases toggle in Cloud Security's settings installs three D&R rules: one opens a case for each high or critical finding the feed emits, one resolves the case when the finding closes, and one reopens a case that was closed while its finding is still open. See [Findings and Cases automation](../../cloud-security/automation.md#findings-cases-automation).

**Billed.** A flat base fee of [[price:cloud_security]] per organization per month. Code Security adds [[price:code_security]] per protected repository per month, counted daily. Organizations on the free tier get a [perpetual free allowance](../../cloud-security/free-tier.md).

## Email Security

**What it is.** Post-delivery protection for mailboxes: Microsoft 365 and Google Workspace through their APIs, and other mailboxes over IMAP. No MX change and nothing in the mail path. Each message it ingests gets a verdict with the signals behind it, and you can quarantine, move, banner or restore at the provider. It does not replace the provider's own filtering. Coverage and remediation differ by provider; check the provider setup page for each. See [Email Security](../../email-security/index.md).

**When.** After the endpoints and identity sources are connected. Start with the default automations, which only alert, and turn on actions per customer once you trust the verdicts on their mail.

**At scale.** Every piece of configuration is a record: `mailsec_provider` for the connection, `mailsec_policy` for automations, exclusions, VIPs, thresholds, banners and retention, and `dr-mail` for custom mail rules. Records compose in name order, and unknown fields are refused, so a typo fails the write instead of turning off a control. Onboarding a tenant is a script. See [Configuration as code](../../email-security/automation.md#configuration-as-code). Git Sync carries all three hives (see [Git Sync](../../5-integrations/extensions/limacharlie/git-sync.md#email-security-cloud-security-and-host-posture)). The connection record holds only a `hive://secret/` reference, so the provider credential goes into each tenant's `secret` hive from CI, not into Git.

**What it produces.** Each mailbox is its own sensor on the `email` platform, with `EMAIL_MESSAGE`, `EMAIL_VERDICT`, `EMAIL_ACTION` and `EMAIL_USER_REPORT` events. Ordinary D&R rules act on them. The [opt-in Cases detection pack](../../email-security/groups.md#opt-in-cases-detection-pack) reports malicious, suspicious and user-reported messages and keys each detection to its message group, so a phish sent to forty people is one case, not forty.

**Mail posture is a separate thing.** Forwarding rules, delegates, transport rules and DMARC, DKIM and SPF are configuration, and Cloud Security's [mail posture rules](../../cloud-security/mail-posture-rules.md) check them. Email Security looks at messages. Run both.

**Billed.** [[price:email_security]] per protected mailbox per month, counted daily. Shared mailboxes count once. Analysis is included; the mail events the mailbox sensors send are billed as adapter data. Mailbox sensors do not count against the sensor quota. Free-tier organizations get up to ten mailboxes. See [Security products billing](../../7-administration/billing/security-products.md).

## Vulnerability Reporting

**What it is.** By default, a daily package inventory from each supported Windows, macOS and Linux sensor, matched to CVEs, enriched with CISA KEV and EPSS, and ranked with an LC Risk score that uses your asset tags. A finding closes when a later inventory shows it no longer applies. Analysts can also mark one mitigated, accepted or false positive. See [Vulnerability Reporting](../../5-integrations/extensions/limacharlie/vulnerability-reporting.md).

**When.** Once sensors are in.

**At scale.** Put [asset tags](../../2-sensors-deployment/asset-tags.md) (`lc:asset:criticality:*`, `lc:asset:exposure:*`, `lc:asset:env:*`) on the installation keys, so a production server is scored as one from its first scan, with no per-tenant work. The extension's settings are an `extension_config` record, and `criticality_tag_overrides` maps tags you already use to the canonical values for display and filters. It does not change the LC Risk score.

**What it produces.** `vuln_finding.created`, `.closed`, `.kev_match` and `.state_changed` events, and `vuln_host_finding.opened` and `.closed` for known-exploited CVEs on each host. They are events, not detections: route them with an Output, or write a D&R rule that reports the ones you care about (for example KEV matches on critical assets) so they reach Cases.

**Billed.** [[price:vulnerability_reporting]] per endpoint per month.

## Application Control

**What it is.** An allowlist or blocklist of programs, applied by the sensor. Four modes: off, audit (`permissive`), rehearsal (`permissive_sync`) and enforcing. Enforcing blocks a program when it starts; audit lets it run and reports what enforcing would have blocked. It needs the endpoint agent. See [Application Control](../../5-integrations/extensions/limacharlie/app-control.md).

**When.** Last, once the customer's normal software is known.

**At scale.** Policies are `app_control_policy` records and rules are `app_control_rule` records, both synced by Git Sync. The documented rollout is by tag:

```mermaid
flowchart LR
    A["1. Audit policy, no tag<br/>nothing is blocked"] --> B["Would-be blocks<br/>APP_CONTROL_DENIED, not enforced"]
    B --> C["2. Report and group them,<br/>write allow rules"]
    C --> D["3. Rehearsal policy<br/>on a pilot tag"]
    D --> E["4. Enforcing policy<br/>on app-control-enforce"]
    E --> F["Tag a few machines,<br/>then more"]
```

1. A broad audit policy with no tag. Programs it would block show up as `APP_CONTROL_DENIED` events marked not enforced, with repeats folded into summaries. Nothing is blocked.
2. Turn those would-be blocks into allow rules. Report them with a D&R rule, group them by signer or path, and add a `signer` rule for software that appears across many machines (see [Reading would-be blocks](../../5-integrations/extensions/limacharlie/app-control.md#reading-would-be-blocks)). Audit mode is how the customer's allow list gets built, from what their machines actually run.
3. A rehearsal policy on a pilot tag such as `app-control-soak`.
4. An enforcing policy on `app-control-enforce`. Tag a few machines, then more.

See [Rolling out](../../5-integrations/extensions/limacharlie/app-control.md#rolling-out) and the [staged rollout policies](../../7-administration/config-hive/app-control-policy.md#staged-rollout-by-tag). Keep the broad audit policy at the end: a sensor that stops matching every policy keeps enforcing the last one it received.

**Lockdown.** A reserved `lockdown` policy matches the tag `appctl-lockdown` and lets only OS-vendor software, the sensor and software allowed by your rules run. The rules that count are those that name `lockdown` and those with no `policies` list, which apply to every policy. Scope your everyday allow rules to their own policies if they must not apply during containment. Covers Windows, macOS and Linux once the policy names them; an older policy with no platform list covers Windows and macOS only until extended. Create the policy once per organization ("Set up lockdown" on the Policies tab); tagging alone does not create it. A D&R `add tag` action can then contain a host automatically. Check that the host applied the policy. See [Automate lockdown with D&R](../../5-integrations/extensions/limacharlie/app-control.md#automate-lockdown-with-dr).

**What it produces.** `APP_CONTROL_DENIED` and related events. Four managed alert rules (enforced block, break-glass, policy refused, resident terminated) are off by default; turn them on in your template (see [Managed alerts](../../5-integrations/extensions/limacharlie/app-control.md#managed-alerts)). A compliance evidence export gives the customer's auditor a report.

**Billed.** [[price:app_control]] per endpoint per month.

## Network Control

**What it is.** A host firewall the sensor enforces on Windows, macOS and Linux, part of the Application Control extension. Ordered allow, deny and monitor rules, and a default for each direction. It needs endpoint agent 5.6.0 or later, and kernel driver 5.6.0 or later on Windows. See [Network Control](../../5-integrations/extensions/limacharlie/network-control.md).

**When.** After Application Control, for customers who want default-deny outbound on servers. Cloud VMs need the metadata service and DNS allowed first: the page has ready-to-save records for Google Cloud, AWS and Azure.

**At scale.** Policies are `network_control_policy` records and rules are `network_control_rule` records. The rollout is the same by tag: a permissive policy first, a `monitor` default or `monitor` rules to soak, then enforcing on a pilot tag. Shared address and domain lists are org Lookups, so each tenant supplies its own resolvers without changing the rules. Git Sync does not carry these two hives yet. Tenants need the Exfil extension to collect the three Network Control events. For tenants that subscribed to Exfil before the events were added to its default lists, add the events to event collection. For tenants that subscribed to Application Control before it could read Lookups, re-key `ext-app-control` if rules use Lookups (see [Turning it on in an organization](../../5-integrations/extensions/limacharlie/network-control.md#turning-it-on-in-an-organization)). Roll back with an explicit `mode: off`, never by deleting the policy.

**What it produces.** `NETWORK_CONTROL_DENIED` and related events. Two managed alert rules (policy refused, enforced deny) are off by default.

## Integrity (FIM)

**What it is.** File and registry change monitoring by pattern, scoped by platform and tag. A match is a `FIM_HIT` event in the sensor's timeline. See [Integrity](../../5-integrations/extensions/limacharlie/integrity.md) and the [FIM use case](../use-cases/fim.md).

**When.** Early, for customers with compliance requirements or systems where any change matters.

**At scale.** Rules are the `ext-integrity` record in the `extension_config` hive. Write a D&R rule on `FIM_HIT` for the paths you alert on. Deception uses Integrity for its modify and delete alerts.

## YARA

**What it is.** [YARA Manager](../../5-integrations/extensions/limacharlie/yara-manager.md) keeps rule sets from your sources (URLs, public or private GitHub repositories, LimaCharlie's list) in the organization's `yara` hive, synced every 24 hours. D&R rules, the CLI and BinLib scans use them.

**At scale.** One shared source list in your template reaches every tenant. Scans from D&R rules need [suppression](../../8-reference/response-actions.md#suppression) so one process is not scanned again and again; the walkthrough has an [example](../mssp-walkthrough.md#yara-manager).

## EPP: Microsoft Defender

**What it is.** The [EPP extension](../../5-integrations/extensions/limacharlie/epp.md) shows Defender's status on each Windows host, streams the Defender log through the sensor, adds starter rules that alert on Defender detections, and lets you run Defender commands. It is for providers who manage the customer's Defender. The extension is free. It needs the LimaCharlie sensor on the host, and subscriptions to the [Exfil](../../5-integrations/extensions/limacharlie/exfil.md) and [Artifact](../../5-integrations/extensions/limacharlie/artifact.md) extensions.

## USB device control

The [DLP extension](../../5-integrations/extensions/limacharlie/dlp.md) controls USB mass storage: permissive, or enforcing with an allowlist of device serial numbers, by platform and tag. It is device control, not content inspection.

## Host Posture (coming soon)

Host Posture is not generally available yet, and its documentation is not published.

<!-- TODO(link): Host Posture -> ../../5-integrations/extensions/limacharlie/host-posture.md -->

**What it is.** Configuration checks that run on each Windows, macOS and Linux host inside the sensor, read-only: firewall off, SSH root login, disk encryption, SMB signing and similar. Each host gets pass, fail, error, not applicable or unsupported per rule. An error never counts as a pass, and an older sensor that cannot run a check shows as unsupported, not passing. Failures carry evidence and remediation text, mapped to standards such as CIS.

**At scale.** Rules are `host_posture_rule` records, each scoped by sensor tags. Subscribing checks nothing by itself: the default rule pack has to be installed in each tenant through the extension's install flow, so put that step in your onboarding script. After that, the extension keeps the pack current in each tenant. It adds the rules LimaCharlie adds to the pack and updates the ones it changes, never brings back a rule the tenant deleted, and never touches a rule whose check was changed. This is the `auto_deploy_new_rules` field of the extension's settings, on unless set to `false`. Tenants that installed Host Posture before this feature have automatic updates off, and `limacharlie host-posture status` shows `pack_sync.state` `older_install` within a day of the setting being on, once the tenant holds a pack rule. Until it installs the pack, it reads `no_pack`. An Owner turns them on by refreshing the extension's key once with `limacharlie extension rekey --name ext-host-posture`. Never unsubscribe and subscribe again instead. That deletes the tenant's results, and the rules released since its install would never be added. Declare it in every tenant's settings, because a settings record without it reads as on. Your own rules, and copies of the defaults you change, can live in Git as `host_posture_rule` records that Git Sync applies to every tenant. In tenants whose rules are all managed in Git and pushed with `--force`, set `auto_deploy_new_rules` to `false` and add new pack rules to your files. A forced push deletes the rules the extension added, and they are not added again. Sweeps run on a schedule you set in the extension's settings. A sensor that is offline during a sweep is scanned when it reconnects, as long as the sweep's task is still pending.

<!-- TODO(link): Host Posture rule records -> ../../7-administration/config-hive/host-posture-rule.md -->

**What it produces.** `config_finding` events for failures and `config_finding_closed` when one clears, and a shipped D&R rule that reports each finding as a detection. If the tenant also has Cloud Security, each failing rule shows up there as one rolled-up finding across its hosts. Cases for these detections are filed under the host the finding is about, not under the Host Posture adapter.

## Deception

**What it is.** Two kinds of traps that no user has a reason to touch, so a hit is a strong signal. Backup jobs, indexers and link-preview scanners can still touch them, which is what observe mode is for. See [Deception](../../5-integrations/extensions/limacharlie/deception.md) for how it works and how to set it up.

- **Decoys** are placed on endpoints by the sensor: credential files, service and MCP configurations, documents, notes that name decoy hosts. A policy chooses where by platform, tag or sensor ID, and can place them on new sensors as they enroll.
- **Tokens** are links, QR codes, hostnames and documents that you place yourself: in a wiki, a ticket queue, a file share. They need no sensor.

**At scale.** One `extension_config` record holds the templates, policies, allowlist and tokens, so Git Sync covers it. Policies default to `live`. Set a new policy to `observe` first. Reads and modifications of a decoy on its own host then report at low priority, marked `mode: observe`, and the extension lists who reads the decoys so you can allowlist backup and indexing software. Observe mode does not cover everything: use of a decoy credential, a copy of a decoy seen on another host, and an unapproved read of a test decoy still raise live hits. Deception never acts on a host by itself: to isolate, deploy your own response rule to every tenant with the rest of your rules ([Respond to a hit](../../5-integrations/extensions/limacharlie/deception/detections.md#respond-to-a-hit) has one that leaves observe-mode hits out). For an alert-only rollout, deploy it with only its `report` action first. Then set the policy to `live`: a policy in observe stays in observe until you do. Read and modify alerts need the Exfil and Integrity extensions subscribed; file decoys need sensor 5.5.0 or later on the host.

**What it produces.** The shipped rule pack reports a qualifying live decoy hit at priority 10. If Cases ingests it, the default severity mapping makes it a critical case under the endpoint that held the decoy. Observe-mode hits, reads by AI agents you sanctioned and unexpected deletes report at lower priority. A token has no endpoint, so its hits become cases with no sensor. Deception itself only reports: isolating the endpoint is a response rule of yours (see At scale above).

**Billed.** [[price:deception]] per endpoint per month, on the organization's sensor quota. Tokens are included.

## Mitigations

**What it is.** A small, reversible change on a host that is exposed to a known-exploited vulnerability and cannot be patched yet: block a kernel module, turn a service off, deny a port or a web path, set a registry value, refuse to run a program. The sensor applies the change and reads the host back to confirm it. The change comes off when the host is patched, when the mitigation expires or when someone removes it. It reduces what an attacker can reach and does not replace the patch. See [Mitigations](../../5-integrations/extensions/limacharlie/mitigations.md).

**When.** After Vulnerability Reporting has assessed the hosts. Vulnerability Reporting finds the exposed hosts, so that mitigations are proposed on their own and removed after the patch. Without it, you name the hosts and nothing is removed because a host was patched.

**At scale.** Two things to deploy per tenant:

- **The configuration** is the `ext-mitigation` record in the `extension_config` hive, so Git Sync covers it. It sets which sensor tags are in scope, who approves, the canary tag and the rollout wait. An empty scope selects no host, so a new tenant changes nothing until you name its tags.
- **The mitigations** are `mitigation` records: from the catalog LimaCharlie ships, written by you, or drafted by an AI agent you choose. Git Sync does not carry this hive yet, so install and activate them from CI with the [`limacharlie mitigation` commands](../../5-integrations/extensions/limacharlie/mitigations/requests.md).

Keep `mode: approve`, the default, until you trust the results: every proposal then waits for a person or an API key you gave `mitigation.approve`. Canary hosts get an enforced change first, and many mitigations can run in [monitor mode](../../5-integrations/extensions/limacharlie/mitigations/monitor.md), which reports what would have been blocked and blocks nothing. The [Reliable Tasking](../../5-integrations/extensions/limacharlie/reliable-tasking.md) extension is required, and monitor mode needs [Exfil](../../5-integrations/extensions/limacharlie/exfil.md) to see its hits. In organizations created before Mitigations was added to the roles, [grant the `mitigation.*` permissions](../../5-integrations/extensions/limacharlie/mitigations.md#before-you-start-permissions) first.

**What it produces.** A `mitigation.*` event for every step, such as a proposal, an approval, a host verified or a rollout halted. A rule the extension installs raises the detection `mitigation-event` for most per-host events, and Cases, if subscribed, files it under the host and the mitigation. See [Mitigations events](../../5-integrations/extensions/limacharlie/mitigations/events.md).

**Billed.** [[price:mitigations]] per endpoint per month, on the organization's sensor quota.

## Rolling posture out across tenants

Recommended order for a new customer:

1. Integrity rules where needed, YARA sources, EPP if you manage Defender.
2. Cloud Security connections and the Cases toggle; Email Security in alert-only mode with the Cases pack; Vulnerability Reporting with asset tags on the keys; Host Posture default pack when available.
3. Deception in observe mode. Mitigations with approvals on, for the known-exploited vulnerabilities the customer cannot patch yet. Email Security actions once verdicts are trusted.
4. Application Control: audit everywhere, rehearsal on a pilot tag, then enforce by tag.

Each step is a set of records in the customer's folder, or a shared file it includes, so the second customer takes the same commits as the first.
