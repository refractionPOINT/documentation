---
description: Deception plants unique decoy files on endpoints and gives you tokens (links, QR codes, hostnames and documents) to place anywhere. A decoy or token that is read or used is a high-fidelity sign of an intruder, human or AI.
---

# Deception

Deception plants unique decoys on your endpoints through the LimaCharlie sensor: credential files, service, MCP and LLM configuration files, crypto wallet files, documents, notes naming decoy hostnames, and notes holding phantom cloud accounts. It also gives you **tokens**: links, QR codes, hostnames and documents you put anywhere an intruder would look, such as a wiki page, a ticket or a file share. Nothing legitimate has a reason to touch a decoy, so a decoy that is read or used is a high-fidelity signal.

With the default rules, a real hit that is not a deletion becomes a priority 10 detection, and, if `ext-cases` is subscribed, opens a critical case. Deletion hits are priority 5, hits in observe mode priority 2, token hits that look like a link preview or a scanner priority 3, and test hits never open a case. Cases are optional: without `ext-cases` every hit is still a normal detection (see [Hits are detections first](deception/detections.md#hits-are-detections-first)). You can also write a rule that isolates the host, and it acts only on evidence the decoy's own sensor reported, never on a network address. The rules are yours to edit.

It is built mainly to catch AI-driven attackers early. An AI agent that lands on a host reads every credential file it finds, tries every key and follows every breadcrumb, usually within minutes. A human attacker who goes through the same files trips the same decoys.

## What it does

Every decoy raises alerts on one or both of two things:

- **Read.** The decoy file was opened, modified, or deleted. The sensor reports this.
- **Use.** A secret inside the decoy was used, or a decoy document was opened. Every secret carries its own destination, and the destination is LimaCharlie's: a decoy Kubernetes config points at a fake API server, a decoy AWS profile points its endpoint at a fake AWS API, a decoy `.env` names fake internal services. Phantom accounts are usernames that exist nowhere, so a sign-in attempt with one shows up in logs you already send to LimaCharlie.

[Tokens](deception/drops.md) need no sensor: a request to a token's link or host name, or a token document being opened, is the hit, and it names the label you gave the token.

Each secret in each decoy is generated per decoy and per host. A hit therefore names the machine the secret was planted on, even when the secret is used from somewhere else.

Nothing about a decoy is the same in every organization. Decoy file names, the names written inside the files, and what the fake services answer (server and tool names, bucket names, identities, pages) are derived per organization from a secret that only LimaCharlie holds, so seeing one decoy in one environment does not let an attacker recognize the decoys of another. The fake services also behave like the real ones over time: a decoy login session expires on the lifetime the fake service advertises, and an expired session is still attributed to the decoy.

Deception is self-serve. It never creates accounts, mailboxes, cloud keys, or DNS records in your systems, and it never subscribes your organization to another extension or changes a sensor's mode on your behalf.

## How it works

1. You subscribe to the extension and describe what you want in its configuration record: **templates** (what each decoy looks like), **policies** (which templates go on which sensors, whether they start in [observe mode](deception/configuration.md#observe-mode), and which touches alert), approved readers, and optionally [tokens](deception/drops.md#declare-tokens-in-the-configuration). Everything that changes what alerts is in that record, so it deploys the same way to one tenant or thousands. The default [template library](deception/decoys.md#default-template-library) is built into the extension and ships with each release. Nothing in it is placed until you copy a template into your own configuration, and the copy is yours to edit.
2. `deploy`, or any change to the record, starts a [rollout](deception/operations.md#rollouts) that places decoys through sensor tasking on every targeted sensor and finishes on its own, however large the organization. A decoy counts as covered only after the extension checks the file's hash on the host. A task acknowledgement alone is not proof. A folder with a generated name that the host does not have is created by the extension and removed again with its last decoy (see [File names and paths](deception/decoys.md#file-names-and-paths)).
3. Decoy reads reach LimaCharlie through Exfil watch rules and Integrity FIM rules the extension manages, which reach only the hosts that hold a decoy of their template. Decoy use reaches LimaCharlie through a public LimaCharlie-operated collector, or through the sign-in logs you already send.
4. Every candidate event is checked against a registry of the decoys the extension planted. Only a confirmed match becomes a `deception_hit` event. Everything else is dropped.
5. The default detection rules turn `deception_hit` events into detections. The extension takes no action on a host: you respond with your own D&R rule, for example to isolate the host on a live hit it saw itself (see [Respond to a hit](deception/detections.md#respond-to-a-hit)).

See [Decoys and coverage](deception/decoys.md), [Tokens](deception/drops.md), [Configuration](deception/configuration.md), [Requests](deception/requests.md), [Detections, cases and response](deception/detections.md), [Operations](deception/operations.md), [Managing many organizations](deception/board.md) and [Known limitations](deception/limitations.md).

## The web app

The **Deception** page of your organization in the web app is the way to manage Deception without the command line. It reads and writes the same configuration record and sends the same requests described on these pages, with the same permissions (see [Permissions](deception/operations.md#permissions)).

| Tab | What it does |
| --- | --- |
| Overview | Recent hits, alert paths, protected hosts and enabled policies. The health summary links to the issues that need attention. The setup checklist (subscribe what the decoys rely on, choose templates and a policy, place decoys) comes first until decoys are in place. |
| Health | [What needs attention](#investigate-an-issue), in one table. Expand an issue for the evidence and the next step. |
| Hits | Every hit the extension recorded, newest first, over the last 24 hours, 7 days, 30 days or 90 days. Filter by layer, template, host, class, coverage warnings, and decoys on hosts or tokens. A hit shows what happened, the evidence and the case it opened. |
| Host decoys | Every decoy, with filters for state, policy, template, kind and host, and **Verify**, **Rotate** and **Remove** on selected decoys or, through **All decoys of …**, on every live decoy of a policy, template or host. For example, **Verify all** checks every live decoy in that scope. Failed decoys are grouped by cause, and list what is not protected now: one row per host, template and path, with earlier attempts that were replaced hidden (see [Failed decoys](deception/decoys.md#failed-decoys)). **View: Hosts** lists every host your policies target, with or without a decoy, with its status (Protected, Partial, Pending, Failed, No decoy yet), the last rollout visit and **Place on this host now** (see [Host status](deception/decoys.md#host-status)). Test decoys are hidden unless you ask. |
| Tokens | Your [tokens](deception/drops.md): **Create token**, the link, QR code or document to put in place, **Send a test hit**, edit, disable, rotate and delete. |
| Coverage | Each alert path (a template on a layer) with its status and what is stopping alerts, the token alert paths, template tag gaps, the per-sensor watch-rule budget, the shipped detection rules, and the last [self-check](deception/board.md#the-self-check) with **Run self-check** (the latest test result of every path). |
| Policies | Your policies: **Create a policy** (the guided flow: choose templates, choose hosts, place), add one by hand, edit, enable, disable, deploy and delete. A policy's mode and what it alerts on are shown per row. |
| Templates | Your templates: add them from the **Template library** (**Add from library**), write a new one, view, edit (as a form or as its JSON), duplicate, enable, disable and delete them. Each row shows what the template alerts on. |
| Settings | The organization-wide settings, each in a form that checks what the extension checks: the reader allowlists (the organization's and each policy's), and the link previews of your tokens. **Configuration as code** copies the whole record as YAML, with the CLI lines that apply it. |

A hit, a decoy, a host and a coverage row open in a detail drawer: a full-height sheet over the page that you close to come back to the list, with the same actions as the row.

The **Overview** page of each sensor in the web app also has a **Deception** section for that sensor: the decoys planted on it, its policies, the last rollout visit, and the hits of the last 30 days. It shows why nothing is placed when that is the case (no policy targets the sensor, or placement is blocked and why), and links to the Deception page.

A policy's **Mode** (Live or Observe) is in the policy editor. The reader allowlists and link previews are on the **Settings** tab. Link previews are added from a token's hit (**Add as link preview**) and listed and removed on **Settings**. Tokens declared as code (`drops`) are edited in your configuration as code. Every save from the web app writes the whole record on the version you were shown and keeps every field the page does not show.

The **Deception** board, in the web app's top navigation, shows every organization you can see. Use it to [review issues across organizations](deception/board.md#review-issues-across-organizations).

**Deploy** in the page header shows a preview of what a deploy would do (hosts targeted, decoys to place and retire, shipped rules that are missing or differ) and starts it when you confirm. **Uninstall Deception** in the menu next to it runs the [uninstall](deception/operations.md#uninstalling-before-you-unsubscribe) and shows its status. If your configuration record is disabled, the page says so and offers **Enable configuration**.

### Investigate an issue

Open **Deception** > **Health** in the organization. Search for an issue, or filter by source and, when you have more than one policy, by policy. Expand a row to see which check found the problem, how it affects protection and what to do next. Use **Coverage** to inspect individual alert paths, and **Host decoys** > **View: Hosts** to check the last rollout result for a particular host.

Health groups related evidence, and the same host can appear in more than one row. For example, a sensor that cannot report file activity can appear both as a gap in read alerts and as a host where placement is paused. Do not add up the counts of different rows.

A host that was offline at rollout gets its decoys when it reconnects. A host whose inventory has not been read yet gets them once it has. Neither needs a policy change.

## Threat model

Deception is designed to detect an attacker who has a foothold on an endpoint and goes looking for credentials and infrastructure. It assumes:

- The attacker reads files on the host: credential files, config backups, notes, runbooks. AI agents do this systematically, and so do people.
- The attacker then tries what they find: a token against a URL, a kubeconfig against `kubectl`, a username and password against a login page or the identity provider.
- The attacker does not know which files are decoys. File names, the names inside files and the fake services' answers are generated per organization, so the defaults are not a public list of names to skip. Decoys are never placed at a tool's default path (such as `~/.kube/config` or `~/.aws/credentials`), because a normal tool would read them and raise false alerts. They sit at non-default paths that look like leftover copies, which no tool loads unless told to.

What it does not do:

- **It does not prevent anything.** It tells you early. Any response, such as isolating the host, is a rule you write.
- **It is not a defense against an attacker who ignores credential files.** A hit needs the attacker to touch a decoy.
- **It does not hide from someone with read access to your LimaCharlie organization.** Detections, the files on disk and placement events let such a person learn some decoys. No request returns the secret of a decoy placed on a host. (A [token](deception/drops.md)'s value is returned by the requests that hand it to you to paste.)
- **It does not catch a decoy secret used somewhere LimaCharlie cannot see.** For example, AWS decoy keys copied to another machine without their config file go to real AWS, where they are invalid and nothing is reported. The read of the file on the original host is still caught.

See [Known limitations](deception/limitations.md).

## Requirements

Deception works with what your organization already sends. The extension checks these before it plans a decoy and tells you exactly what is missing, instead of planting a decoy nobody is watching.

| For | You need |
| --- | --- |
| Placing any file decoy | A LimaCharlie sensor of version 5.5.0 or later on the host (Windows, Linux or macOS), in a supported mode (see [Sensor modes](deception/decoys.md#sensor-modes-and-what-they-cost)). The sensor places, checks and removes the files itself with its [file placement commands](../../../8-reference/endpoint-commands.md#file-placement-commands-file_place-file_verify-file_remove): no other extension and no payload are involved. An older sensor cannot place new decoys. A host can still show existing decoys as verified based on its last successful check. See [Sensor requirements for placement](deception/decoys.md#sensor-requirements-for-placement). |
| Linux sensors in a container, including Kubernetes DaemonSet sensors | A writable view of the host's files (`HOST_FS`). It is an opt-in with a few steps: see [Decoys and writable host mounts](../../../2-sensors-deployment/endpoint-agent/containers/clusters.md#decoys-and-writable-host-mounts). Without it the host shows "the sensor's container cannot see the host's files" or "sees them read-only" and gets no decoys. |
| Read, modify and delete alerts | `ext-exfil` (read) and `ext-integrity` (modify and delete) subscribed, sensors with the file collectors on, and a sensor that has kernel file events (see [Kernel file events](deception/decoys.md#kernel-file-events)): on Linux and macOS the sensor needs kernel monitoring (not available in an unprivileged container, or on a Mac whose system extension is not running), and on Windows its driver must be loaded. A host without them gets no decoys. Hosts that can't report file activity are counted on the [board](deception/board.md#hosts-that-cant-report-file-activity). |
| Permissions to place decoys | `sensor.task`, which the extension's key already holds. It needs no payload permission (`payload.ctrl` and `payload.use` are not used). See [Permissions](deception/operations.md#for-the-extension). |
| Use alerts for credential files, MCP and LLM configs, documents, and decoy hostnames | Nothing else. The destination is LimaCharlie's collector. |
| Tokens | Nothing: no sensor and no other extension. |
| Phantom cloud accounts | The Entra ID adapter with the `sign_ins` source (Entra ID P1 or P2), or the Okta adapter |
| Cases for hits | Optional. The `ext-cases` extension, if you want hits to open cases (token hits open cases with no sensor). Without it every hit is still a detection, in the Detections stream and in every output that sends detections. |
| Shared reader allowlists in a Lookup | On organizations subscribed before Lookup support, a one-time `limacharlie extension rekey --name ext-deception` |

The extension never subscribes these for you. `deploy` and `coverage` name any that are missing.

## Free tier limits

Community Edition applies when your organization's **configured sensor quota is 2 or less**. Deception can place decoys on **2 distinct endpoints** across all policies. Each endpoint counts once, even if it has several decoys.

You can also have **10 [tokens](deception/drops.md)** per organization. Active and disabled tokens both count. Delete a token to free a slot. Tokens work without an endpoint. The extension's internal test tokens and test decoys do not count. On the free tier, test decoys go only on the endpoints that already have decoys.

If you downgrade, existing protection stays in place. Each limit applies independently. For example, if you keep 12 tokens, you can create another once you have fewer than 10. You can still remove decoys, delete tokens and [uninstall](deception/operations.md#uninstalling-before-you-unsubscribe). Raising the sensor quota above 2 lifts both Community Edition limits.

## Enabling the extension

Subscribe to `ext-deception` from the Add-ons marketplace, selecting the organization.

Deception costs [[price:deception]] per endpoint per month, billed on the organization's sensor quota once subscribed. That is the standard list price; the [Pricing API](../../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `deception` product. See [Billing](deception/operations.md#billing).

On subscribe, the extension:

- creates a webhook adapter named `ext-deception` in the organization. Confirmed hits arrive through it as `deception_hit` events.
- writes its own rules in `dr-service` (names start with `ext-deception-`) and installs the default detection rules in your `dr-general` hive (names start with `deception-`). A default rule is installed only when missing. An edited rule is never overwritten.
- places nothing. No decoy goes on any host until you write and enable a policy that selects templates. After that, decoys are placed by [rollouts](deception/operations.md#rollouts) (started by `deploy`, by a configuration change, and by a weekly recheck in the daily run), and when a new sensor connects to a policy that sets `setup_on_new_sensors`.
- does not enable your configuration record. The extension never writes it. See [Enabling the configuration record](deception/configuration.md#enabling-the-configuration-record).

Then subscribe the extensions your decoys depend on (`ext-exfil`, `ext-integrity`, and optionally `ext-cases`).

## Quick start

The commands below use `limacharlie deception`, in the LimaCharlie CLI from version 5.14.0 (`pip install --upgrade limacharlie`; see the [command reference](https://github.com/refractionPOINT/python-limacharlie/blob/master/doc/cli/deception.md)). With an older CLI, send the same requests with `limacharlie extension request --name ext-deception --action <action>` (see [Requests](deception/requests.md)), and write the configuration with `limacharlie extension config-set --name ext-deception --input-file deception.yaml`, which stores a new record disabled: enable it with `limacharlie hive enable --hive-name extension_config --key ext-deception` (see [Enabling the configuration record](deception/configuration.md#enabling-the-configuration-record)).

1. Read the available kinds and the default library:

    ```bash
    limacharlie deception kinds --oid "$OID"
    ```

2. Copy the templates you want from the `library` array in the answer into the `templates` list of your `ext-deception` extension configuration, and add a policy that selects them. A minimal configuration:

    ```yaml
    schema_version: 1
    templates:
      - schema_version: 1
        kind: file
        kind_version: 1
        name: kubeconfig-backup
        tags: [credentials]
        enabled: true
        spec: {}   # replace with the spec from the library entry
    policies:
      - schema_version: 1
        name: linux-servers
        enabled: true
        targeting:
          platforms: [linux]
          tags: [prod]
        templates:
          select_tags: [credentials]
        setup_on_new_sensors: true
        mode: observe                          # start quietly and see who reads the decoys; stays in observe until mode: live
    ```

    `spec: {}` above is a placeholder: copy the full `spec` of the library entry. If you copy the entire [library entry](deception/requests.md#list_kinds), remove the library-only `recommended` field. See [Configuration](deception/configuration.md). In the web app, **Templates** > **Add from library** does the copy for you.

    ```bash
    limacharlie deception config set --input-file deception.yaml --oid "$OID"
    ```

    A new record saved this way is created enabled. A record first saved with `limacharlie extension config-set` is disabled until you enable it, and requests that read your policies refuse with "the ext-deception configuration is disabled" meanwhile. Enable it once (see [Enabling the configuration record](deception/configuration.md#enabling-the-configuration-record)):

    ```bash
    limacharlie deception config enable --oid "$OID"
    ```

3. See what `deploy` would do, then do it. The rollout continues on its own after `deploy` returns; follow it with `rollout-status` (or `plan`, under `plan.deploy.rollout`):

    ```bash
    limacharlie deception plan --oid "$OID"
    limacharlie deception deploy --oid "$OID"
    limacharlie deception rollout-status --oid "$OID"
    ```

4. Check what is covered, and check the synthetic detection path (`test_fire` does not prove your real-alert rules, cases or response rules, and a run with no detection is final about an hour after it starts; see [Test-fire](deception/detections.md#test-fire)):

    ```bash
    limacharlie deception coverage --oid "$OID"
    limacharlie deception test-fire --oid "$OID"
    ```

5. While the policy observes, list who reads the decoys and copy the benign readers into `reader_allowlist`, then set `mode: live` in your configuration. A policy in observe stays in observe until you do:

    ```bash
    limacharlie deception list-readers --oid "$OID"
    ```

6. Decide how to respond, and write it as your own D&R rule: for example, isolate the host on a live hit seen on that host, at most a few hosts an hour. Copy the example in [Respond to a hit](deception/detections.md#respond-to-a-hit).

Before you unsubscribe, run [`uninstall`](deception/operations.md#uninstalling-before-you-unsubscribe). Run it again every 30 minutes or so until the answer says `safe_to_unsubscribe: true`: each call moves the work along. If it is still false after 24 hours because hosts are offline, run it with `--force` to accept that the decoy files stay on them. `limacharlie deception uninstall-status` only shows where it stands.
