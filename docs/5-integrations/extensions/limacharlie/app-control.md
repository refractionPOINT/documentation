# Application Control

## Overview

Application Control lets you decide which programs may run on your endpoints. You write an allowlist (only approved software runs) or a blocklist (everything runs except what you deny), and the LimaCharlie sensor enforces it at the moment a process starts.

- Windows, macOS and Linux (endpoint agent 5.4.4 or later) are supported. Linux enforces differently and has no code signatures to match; see [Application Control on Linux](app-control/linux.md).
- The policy is declarative. You describe the desired state in two [Config Hive](../../../7-administration/config-hive/index.md) types, and the extension reconciles it onto every matching sensor each time that sensor syncs.
- The LimaCharlie cloud signs each policy before it reaches a sensor, and the sensor verifies the signature.
- Each policy has a mode, so you can watch what would be blocked before you block anything.

## Requirements

- The `ext-app-control` extension subscribed in the organization. See [Enabling the extension](#enabling-the-extension).
- Endpoint agent **5.4.0** or later, **5.4.4** on Linux. [Upgrade](../../../2-sensors-deployment/endpoint-agent/versioning-upgrades.md) older sensors first.
- For [trusted installers](#self-updating-software-and-trusted-installers) and for [`on_enable`](#programs-that-are-already-running), a sensor version that supports them. An older sensor applies the rest of the policy and ignores the installers. It does not act on `on_enable`.
- Windows, macOS, or Linux on a kernel that delivers exec permission events. See [Requirements](app-control/linux.md#requirements) on the Linux page.
- The `app_control.get` and `app_control.set` [permissions](../../../8-reference/permissions.md#application-control) to read and write policies.
- The [`ext-exfil`](exfil.md) extension subscribed, with its configuration enabled, to see what Application Control does. Policies are enforced without it, but sensors then send no `APP_CONTROL_*` events: Observations stay empty, alerts on blocks do not fire, and the `app_control_policy` command gets no reply. `limacharlie app-control status` shows whether the events are collected.

## Enabling the extension

Open the Application Control page in the Add-Ons marketplace, choose the organization and select **Subscribe**.

Application Control costs [[price:app_control]] per endpoint per month, billed on the organization's sensor quota once subscribed. That is the standard list price; the [Pricing API](../../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `app_control` product.

Subscribing installs a managed D&R rule named `ext-app-control-sync`. That rule reconciles policy onto each sensor every time it syncs. Leave it in place. The extension re-creates it if it drifts and removes it when you unsubscribe. It also installs three managed rules whose names start with `ext-app-control-observe`. They feed [Observations](#observations). Leave them in place too.

!!! note
    Subscribing changes nothing on its own. A sensor is left untouched until a policy matches it.

## Finding Application Control in the console

Go to **Sensors > Endpoint Control**. The **Applications** view opens by default. After you create a policy, use **Policies**, **Rules**, **Observations**, and **Fleet** to manage and review application enforcement. In earlier console versions, open **Sensors > Application Control**.

If the console shows the [Network Control](network-control.md) view for your organization, select **Network** to manage connections. The two views share a subscription and policy permissions. Each has its own policies, rules, and enforcement modes.

## How it works

Two hives hold the configuration. Both are partitioned by organization.

| Hive | One record is | Page |
| --- | --- | --- |
| `app_control_policy` | A policy. It says which sensors it covers (by platform and tag), the mode, the stance (allowlist or blocklist), whether to trust the OS vendor and what to do about programs that are already running. | [Policies](../../../7-administration/config-hive/app-control-policy.md) |
| `app_control_rule` | A rule. It allows or denies one path, signer, signing identifier, certificate-chain thumbprint or file hash, or names a trusted installer, for all policies or only the ones you name. | [Rules](../../../7-administration/config-hive/app-control-rule.md) |

A sensor gets the first enabled policy, ordered by `priority` and then by name, whose platform and tags match it. When the sensor starts a process, it checks the rules that apply to its policy in this order and stops at the first answer:

1. Deny rules.
2. Allow rules.
3. OS vendor trust (Apple platform binaries, the binaries of Windows itself, and on Linux files installed by a package the distribution signed), unless the policy turns it off.
4. Trusted installers: a process started by a trusted installer, or a file one wrote. See [below](#self-updating-software-and-trusted-installers).
5. The stance. An allowlist denies anything not allowed. A blocklist allows anything not denied.

A deny rule always wins, with one exception: on Windows and macOS, the sensor allows its own binaries, recognized by their code signature, before it checks any rule. A deny rule that matches one has no effect.

On Windows, OS vendor trust covers the operating system's own binaries: those whose signature chains through a Microsoft Windows production certificate authority. Other software that Microsoft signs is not vendor trusted. Under an allowlist it needs an allow rule of its own, such as a `signer` or `path` rule.

### Modes

The console and evidence reports use the following labels. Configuration and raw
JSON retain the API values.

| Console label | API value | What the sensor does |
| --- | --- | --- |
| Off | `off` | Evaluates nothing. |
| Audit | `permissive` | Evaluates executions asynchronously after the process starts. Reports would-be blocks. Blocks nothing and adds no latency. |
| Rehearsal | `permissive_sync` | Runs the same blocking path as `enforcing`, then always allows. The recommended last step before enforcing. |
| Enforcing | `enforcing` | Blocks executions the policy denies. |

!!! warning "Fail-open"
    Blocking depends on a running sensor. On Windows, the driver asks the sensor for each decision: when the sensor is not running, every execution is allowed, with no delay after the sensor stops, and an execution the sensor cannot answer in time, or that arrives while too many others are waiting, is allowed too. If the sensor keeps failing to answer in time, the driver stops asking and blocks nothing for at least five minutes. On macOS, the endpoint security extension holds the policy and keeps blocking for about two minutes after the sensor stops, then blocks nothing until the sensor runs again. For Linux, see [How it works on Linux](app-control/linux.md#how-it-works-on-linux).

### Programs the sensor cannot hash

A `sha256` rule, and the record of what a [trusted installer](#self-updating-software-and-trusted-installers) wrote, match a program by the hash of its content. The sensor does not always have that hash: it hashes a program of up to 50 MiB to judge it, and a file can also be unreadable, or not be hashed before the decision is due. On Linux, files from distribution packages and trusted installers are hashed up to 1 GiB.

With endpoint agent **5.6.0** and later, on Windows, macOS and Linux, the sensor decides such a program on everything else it knows: deny rules, `path`, `signer`, `signing_id` and `signer_root` rules, OS vendor trust and trusted-installer lineage.

| Without the hash | Result |
| --- | --- |
| A deny rule matches. | Denied, reason `10`. |
| Something else allows the program, or the policy is a blocklist. No `sha256` deny rule applies to the policy. | Allowed. |
| The same, but a `sha256` deny rule applies to the policy. | Allowed, and reported as `APP_CONTROL_UNRESOLVED`, reason `50`: the deny rule could not be checked. |
| Nothing else allows the program, the policy is an allowlist, and it has `sha256` allow rules or installer rules. | Denied, reason `13` (`no_match_unhashed`): the hash that could have allowed it was never compared. |
| Nothing else allows the program, and it is an allowlist with neither. | Denied, reason `11`, as for any program. |

As for other refusals where nothing matched, the sensor allows the program and reports it as unresolved when its information is incomplete, for example when it could not check a signature, or could not read a Linux file that a distribution package owns. On Windows, if the sensor does not answer the driver in time, the driver allows the execution.

What to do:

- **Allow a large program by `path`, `signer`, `signing_id` or `signer_root`**, not by `sha256`.
- **Do not rely on a `sha256` deny rule for a large program.** Deny it by `path` or signer.
- **Do not rely on an installer rule for a large file an updater writes** on Windows and macOS: files over 50 MiB are not recorded. Add a signer or path allow rule.
- **Look for reason `13` in Audit and Rehearsal** before you enforce.

## Self-updating software and trusted installers

A hash or path rule stops matching as soon as an updater ships a new binary. A `signer` rule survives updates, so prefer it. It cannot cover what an updater unpacks without a signature: helpers, installer custom actions, or in-house tools pushed by a deployment system. For those, add an **installer rule** that names the updater.

An installer rule is a record in the [`app_control_rule`](../../../7-administration/config-hive/app-control-rule.md#installer-rules) hive with `"action": "installer"`. It gives the named program two kinds of trust:

- **Processes it starts.** A process that matches the rule, and every process it starts after that, is a trusted installer. Whatever a trusted installer launches is allowed.
- **Files it writes.** A file a trusted installer wrote may run later, from any location and started by anyone. The sensor records the file by its digest, so a copy keeps the trust and a modified file loses it.

What it does not do:

- Deny rules still win.
- An installer rule does not allow the updater itself. The updater needs its own allow rule, or OS vendor trust, to run.
- It only has an effect under an `allowlist`. A blocklist already allows what no deny rule matches.
- Removing or editing the rule withdraws everything it trusted.
- An installer is named by `path`, `signer`, `signing_id` or `signer_root`, never by `sha256`. The hash of an updater is what its next update changes, so the hive refuses it.

An installer rule is broad: everything the updater starts, and everything it writes, is trusted. Name the narrowest identity that works, and review it like a signer rule.

Under an allowlist, a policy that names installers makes the sensor hash each program that nothing cheaper allowed, because only the digest says whether an installer wrote it. Those programs would be denied anyway, so the cost falls on executions that are about to be refused.

Caveats:

- The record of what installers wrote lives on the sensor. On macOS it is held in memory by the endpoint security extension, and it is lost when that extension restarts.
- Files an installer wrote before the policy arrived are not trusted, because the sensor did not see them written. See also [programs that are already running](#programs-that-are-already-running).

## Programs that are already running

A policy judges a program when it starts. Programs that were already running when the policy reached the sensor were never judged. The policy's `on_enable` setting says what the sensor does about them:

| Value | What the sensor does |
| --- | --- |
| `leave` | Nothing. The policy only applies to programs that start afterward. |
| `report` | Reports each running program the policy refuses, as an `APP_CONTROL_RESIDENT` event. Nothing is blocked or stopped. This is what the sensor does when the setting is omitted. |
| `terminate` | Reports them and stops them. It only stops anything while the policy's mode is `enforcing`. In any other mode it reports, like `report`. |

The sensor looks at running programs once for each policy generation it installs, and again when the sensor itself restarts. A change to the policy is a new generation. A mode of `off` does nothing.

The sensor checks the process creation time before it stops a process, so a reused process ID cannot be hit. Some programs are never stopped:

- Critical Windows processes, such as `csrss` and `wininit`, the sensor itself, and processes with a very low ID. With endpoint agent **5.6.0** and later, the sensor does not report itself either.
- On macOS, Apple platform binaries.
- A program that is refused only because no rule matched it, when the policy names installers. The lineage that would have allowed it is only held while the installer runs, so the sensor reports it and leaves it alone. This includes reason `13`. A deny rule still stops it.
- On Windows, with endpoint agent **5.6.1** and later, a program that is refused only because no rule matched it, when the sensor could not open its file to check the signature. The sensor reports it and leaves it alone. A deny rule still stops it.

With endpoint agent **5.6.0** and later, a running program that the sensor [cannot hash](#programs-the-sensor-cannot-hash) is judged too. In a policy without installer rules, `terminate` can therefore stop a large program that only a `sha256` rule was meant to allow.

!!! warning "Terminate stops programs"
    With `terminate` in an `enforcing` policy, saving the policy stops the running programs it refuses as soon as sensors receive it, and again whenever a sensor restarts. Read the `APP_CONTROL_RESIDENT` events from a `report` first, and only then switch to `terminate`.

## Telling users about blocks

Two policy settings, both off by default and independent of each other and of the mode, show blocks to the people at the computer on Windows and macOS:

- `notify_users: true` shows each block the sensor enforces as a desktop notification to the user who started the program. Permissive modes never notify, because nothing is blocked.
- `show_tray_icon: true` shows the sensor's tray icon, which opens the history of the notifications shown.

Neither has any effect on Linux, and a sensor too old to know them ignores them. See the [policy fields](../../../7-administration/config-hive/app-control-policy.md#format).

## Rolling out

Start in a mode that cannot block and move forward only once the reports are quiet. Tags make this easy because a policy can target a tag, and moving a sensor between stages is a tag change. The [policy page](../../../7-administration/config-hive/app-control-policy.md#staged-rollout-by-tag) has the three policies for this flow.

1. **Observe in Audit (`permissive`).** Create an allowlist policy for the platform with no tag filter. Add the rules you already know you need (your software publishers, your standard install locations). An execution that the policy would deny is reported as an `APP_CONTROL_DENIED` event with `APP_CONTROL_IS_ENFORCED` set to `0`. Repeats within five minutes are counted in one `APP_CONTROL_DENIED_SUMMARY` event. A very busy host can drop some reports, and counts them in `APP_CONTROL_N_LOST` of its status. Nothing is blocked and process start is not slowed.
2. **Fix the rules.** Read the would-be blocks (see [Reading would-be blocks](#reading-would-be-blocks)). For each legitimate program, add an allow rule. Prefer a `signer` rule for software that updates, and use a `path` rule only for locations ordinary users cannot write to. Repeat until the legitimate noise is gone. Use a [temporary exception](../../../7-administration/config-hive/app-control-rule.md#a-temporary-exception) for one-off cases.
3. **Soak a pilot in Rehearsal (`permissive_sync`).** Add a policy that targets a pilot tag, such as `app-control-soak`, in `permissive_sync`. These sensors run the full blocking path but still allow everything. This is the last chance to find a problem before blocking.
4. **Enforce the pilot.** Add a policy with a lower priority number than the other two that targets `app-control-enforce` in `enforcing`. Tag a small group of machines and watch them.
5. **Widen.** Tag more machines. Keep a broad `permissive` policy at the end of the order so that untagged machines keep reporting.

To step back at any point, set the policy to `permissive` or `off`, or remove the tag so that the sensor falls through to the broad `permissive` policy. A sensor that no longer matches any policy keeps the last policy it received, so keep that broad policy in place. The change reaches sensors on their next sync.

!!! warning "Deleting does not disarm"
    Removing a policy, or unsubscribing from the extension, does not disarm sensors that already hold a policy. They keep enforcing it. To stand enforcement down, set the policy to `mode: off` and let sensors sync before you remove anything.

!!! note
    An `enforcing` allowlist with `trust_os_vendor: false` is refused on save, because a sensor cannot apply it.

## Check one sensor

Where the console offers **Endpoint controls**, open the sensor's **Overview**. On Windows, macOS and Linux, the Application Control card shows the saved policy that matches the host's platform and tags, its mode and its allowlist or blocklist setting. **View matching rules** opens the organization's rules filtered to that policy. Changes to a shared rule can affect other hosts.

The saved policy is visible even when the sensor is offline. A host with no match may still hold its previous policy. For an online host, choose **Check sensor status** to compare the saved configuration with the policy that the sensor loaded and the mode its enforcement point reports. If [Network Control](network-control.md#check-what-a-sensor-is-running) is available, the same check reports both. Missing status cannot confirm that a control is off.

On Windows, Audit (`permissive`) does not use the driver: the sensor evaluates executions from its own process events. A healthy Windows sensor in Audit therefore reports mode `1` for itself and, for its enforcement point (`APP_CONTROL_ENFORCED`), mode `0` and `APP_CONTROL_IS_CONNECTED` `0`. This is expected and needs no action. Before endpoint agent 5.6.0, it also reports a lapsed lease (bit `0x040` of [`APP_CONTROL_DEGRADED`](../../../8-reference/edr-events.md#app_control_policy_rep)) from about two minutes after the policy is installed. On Linux and macOS, the enforcement point reports mode `1` in Audit.

Operators with the [required permissions](#permissions) can also start or end [install mode](#install-mode) or [lockdown](#lockdown) from this card.

## Install mode

Install mode lets you put one host, or a selection of hosts, in a temporary window where Application Control only reports and never blocks. Use it to install or update software on an endpoint that an `enforcing` policy would otherwise stop, then review what ran. When the window ends the host goes back to its normal policy on its own.

### Starting install mode

- **One host.** Open the sensor in the web console and select **App Control install mode...**.
- **Several hosts.** In the sensors list, select the hosts and choose **App Control install mode...** from the bulk actions. **End App Control install mode** is next to it.

Choose 1 hour, 4 hours, 24 hours, or a custom number of whole hours up to 168. Starting again on a host that is already in install mode restarts its window. While a window is on, the sensor page shows the time left, with **Restart window...** and **End install mode**.

The action appears only when the organization is subscribed to the `ext-app-control` extension and you hold `app_control.get`, `app_control.set` and `sensor.tag`. Install mode reaches Windows, macOS and Linux hosts once the `install-mode` policy names `linux`. The console creates it that way. An older policy with no platform list reaches Windows and macOS only until you extend it to Linux (**Extend to Linux…** on the Policies tab or in the dialog). The dialog checks each selected host against the policies the way the extension will, with that host's own tags. It skips any host where another policy wins, and names that policy. A change reaches each host at its next sync, usually within 5 minutes.

### How it works

Install mode uses nothing beyond what this page already describes. It is a policy and a sensor tag:

| Piece | What it is |
| --- | --- |
| The `install-mode` policy | A reserved policy record in `app_control_policy`: `mode: permissive`, `stance: allowlist`, `trust_os_vendor: true`, platforms `windows`, `macos` and `linux` (an older policy may list none, which covers Windows and macOS only), matching the tag `appctl-install-mode`. Its `priority` is one below every other policy except the [lockdown](#lockdown) policy, which is ordered before it, so a sensor resolves it first. |
| The `appctl-install-mode` tag | Added to the host with a time to live equal to the window. A host that carries it gets the `install-mode` policy. When the tag expires, the host matches its normal policy again. |
| The `appctl-install-mode-until-<epoch seconds>` tag | Added in the same call with the same time to live. It records when the window ends so the console can show the time left. It expires together with the tag that does the work. |

Because the `install-mode` policy is `permissive`, executions that your normal policy would have denied are reported as `APP_CONTROL_DENIED` events with `APP_CONTROL_IS_ENFORCED` set to `0`. Read them as described in [Reading would-be blocks](#reading-would-be-blocks) to decide which software to allow afterwards.

If you allow these programs from [Observations](#observations), set **Apply the rules to** to **Specific policies** and pick the host's normal policy (with the API, `scope` mode `policies`). The default applies rules to the policies a program was seen in, and it skips programs seen only under `install-mode`.

### The `install-mode` policy

The console creates the policy the first time you start install mode. It appears on the **Policies** tab with a **System: install mode** badge. For install mode to work the policy must stay enabled, in a mode that does not enforce, matching only the `appctl-install-mode` tag, listing Windows and macOS (Linux too once extended), or no platforms, and ordered before every other enabled policy except `lockdown`. If a policy is later created with a lower `priority` number, or the record is edited into something that would not work, the Policies tab flags it with **Needs attention**, and starting install mode lists what is wrong and offers to repair the policy. The console never starts a window on top of a policy that would still block.

Anyone who holds `sensor.tag` can add the `appctl-install-mode` tag to a host, with or without a time to live, and the `install-mode` policy then applies to that host ahead of every other policy. The `app_control.set` requirement is enforced by the console only. The **Policies** tab shows how many hosts carry the tag right now, so review that count and the hosts behind it regularly.

If another policy already has the lowest possible priority (`-2147483648`), no policy can be ordered before it. Raise that policy's `priority` number first.

Lockdown takes priority over install mode. A host that carries both the `appctl-lockdown` and `appctl-install-mode` tags stays in [lockdown](#lockdown) until the lockdown tag is removed.

Deleting the `install-mode` policy stops install mode from working until the policy exists again. Starting install mode on a host recreates it. Hosts that are in a window when you delete it return to their normal policy.

### Without the console

Install mode is not a separate feature, so you can do the same through the API. Create the `install-mode` policy with the fields above and a `priority` below your other policies (but above the `lockdown` policy, if you use it), then add the `appctl-install-mode` tag to a sensor with the `ttl` parameter of the sensor tag API, which is a number of seconds. See [Sensor tags](../../../2-sensors-deployment/sensor-tags.md). The countdown in the console needs the `appctl-install-mode-until-<epoch seconds>` tag as well. Without it the console still shows the host as in install mode, but reports that no end time is known.

## Lockdown

**Lock down host…** on a sensor page, or in the sensor list's bulk actions, requests incident-response containment through Application Control. The host can still use the network. The `lockdown` policy the console creates covers Windows, macOS and Linux. An older one with no platform list covers Windows and macOS only until you extend it to Linux. The console offers that and always asks first, because it applies to every Linux host that carries `appctl-lockdown`, now or later. The dialog skips hosts the policy does not reach, and hosts where another policy wins, which it names. A change reaches each host at its next sync, usually within 5 minutes.

The console creates a reserved, explicitly enabled `lockdown` policy in `app_control_policy` before adding the sensor tag `appctl-lockdown`:

```yaml
priority: -2  # Example only: must be lower than every other policy, including install-mode.
platforms: [windows, macos, linux]
tags: [appctl-lockdown]
mode: enforcing
stance: allowlist
trust_os_vendor: true
on_enable: terminate
```

The console chooses a priority strictly lower than every other policy, including disabled policies and the reserved `install-mode` policy. It refuses if the lowest possible priority is already occupied. It creates the record conditionally so an existing policy is not overwritten; an altered or disabled lockdown policy needs an explicit repair before containment starts. Repair affects all hosts carrying the lockdown tag.

When the policy reaches the host:

- OS-vendor software and the LimaCharlie sensor can keep running.
- Enabled, unexpired Application Control rules apply if their `policies` list is empty (every policy) or names `lockdown`. Allow rules authorize software; deny rules still take precedence. Rules scoped only to the host's ordinary policy do not carry over.
- Applicable trusted-installer rules can also allow installer descendants and files written by those installers. Review these rules when defining containment. Already-running installer descendants whose lineage is no longer retained are reported and left running unless a deny rule matches, as described in [Programs that are already running](#programs-that-are-already-running).
- Other running programs refused by the policy are reported and terminated, except the programs that are never stopped, as listed in [Programs that are already running](#programs-that-are-already-running). New executions refused by the policy are blocked.

On Linux, programs that did not come from the distribution's own packages are stopped and blocked unless a rule allows them, including Docker, software from third-party repositories, programs under `/opt` and snaps. The network stays up, and the distribution's own SSH server keeps working. Containers are not exempt. A container runtime from the distribution's own packages keeps running. One from a third-party repository, such as Docker CE, is stopped, and while it is stopped, containers already running may go on, but none can be started or managed. A Linux host where the sensor finds no package information only reports. Releasing lockdown does not restart what it stopped.

Use the Rules tab or rule editor to name `lockdown` when authorizing incident-response tools specifically during containment. A signer or path allow rule can authorize more software than a single-file hash rule; choose the scope deliberately.

The dialog requires a reason. It stores a short URI-encoded reason in a companion sensor tag, visible in sensor tags, events and tag audit records. The reason tag shares any chosen TTL and is removed on release. Do not put secrets in the reason. By default, containment has **no user-selected TTL** and requires an explicit release; you can choose a limited duration instead, as a whole number of hours up to 168. Changes take effect on the next sensor sync, usually within 5 minutes, so a tag is not immediate containment and its presence is not confirmation that the sensor has already applied containment. The sensor-page banner checks that the lockdown policy remains applicable.

**Release lockdown** removes the tag, checking the host's current tags even if the sensor list is stale. The host receives its next matching enabled policy on its next sync. If install mode is still tagged and matches, that policy can apply again; install mode cannot override lockdown while both tags are present. Terminated programs are not restarted.

!!! warning "Keep a fallback policy"
    Keep an enabled policy that matches the host after release. If no other policy matches, the sensor keeps enforcing the last policy it received, including lockdown. Deleting or disabling the lockdown policy does not guarantee release either. Use a matching replacement policy, or set enforcement to `off` and let the sensor sync before removing the policy.

### Automate lockdown with D&R

First create the reserved policy **once per organization** using **Set up lockdown** on the Policies tab. This only sets up the policy; it does not tag hosts. Starting lockdown from a host dialog also creates it. Keep the policy enabled and correctly configured before relying on automation: adding a tag alone does not create or repair the policy.

A D&R [add tag response](../../../8-reference/response-actions.md#add-tag-remove-tag) with `tag: appctl-lockdown` requests lockdown automatically. Use a sensor event as the trigger so the response can identify the host. The following example locks down a host executing a confirmed malicious file; replace the placeholder hash and adapt the trigger to your incident signal before enabling it:

```yaml
detect:
  event: NEW_PROCESS
  op: is
  path: event/HASH
  value: REPLACE_WITH_CONFIRMED_MALICIOUS_SHA256
respond:
  - action: add tag
    tag: appctl-lockdown
    ttl: 3600
```

Here `ttl: 3600` gives the tag a one-hour lifetime. `ttl` is optional and measured in seconds; **omit that line to require explicit release**. Adding the tag again with a `ttl` restarts its lifetime from that moment. Adding it again without a `ttl` does not remove a lifetime the tag already has. Automated tagging does not require the console dialog's reason or add its companion reason tag. Include incident context in your detection reports or case records. The tag also locks down Linux hosts once the policy covers Linux.

The console action needs `app_control.get`, `app_control.set`, and `sensor.tag`, and an Application Control subscription. Policy-only setup needs Application Control read/write access. Restrict `sensor.tag` access, and write access to D&R rules: anyone who can add or remove this tag, or who can create a rule that does, can request or release containment.

## Reading would-be blocks

Application Control reports through these events, available on Windows, macOS and Linux. See the [EDR events reference](../../../8-reference/edr-events.md#app_control_denied) for the full fields.

Application Control keeps its own rule, `ext-app-control-events`, in the organization's ext-exfil configuration, so sensors on Windows, macOS and Linux send the `APP_CONTROL_*` events: `APP_CONTROL_POLICY_REP`, `APP_CONTROL_DENIED`, `APP_CONTROL_UNRESOLVED`, `APP_CONTROL_DENIED_SUMMARY` and `APP_CONTROL_RESIDENT`. This needs the ext-exfil extension to be subscribed. Its `get_status` action reports whether the events are collected and what is missing. Do not delete or edit that rule.

`APP_CONTROL_DENIED` means the policy denied an execution. If `APP_CONTROL_IS_ENFORCED` is `1`, the sensor blocked it. If it is `0`, the sensor is in `permissive` or `permissive_sync` and only reports what it would have blocked.

`APP_CONTROL_UNRESOLVED` means the sensor could not evaluate an execution and allowed it. It is sent in `permissive_sync` and `enforcing`. In `permissive`, the sensor normally only counts these executions, in `APP_CONTROL_N_UNRESOLVED` of its [status](../../../8-reference/edr-events.md#app_control_policy_rep).

`APP_CONTROL_RESIDENT` means a program was already running when the policy arrived and the policy refuses it. No execution was refused, so it is a separate event and a detection on `APP_CONTROL_DENIED` does not fire for it. `APP_CONTROL_IS_ENFORCED` is `1` if the sensor stopped the program. See [Programs that are already running](#programs-that-are-already-running).

When the same program draws the same verdict repeatedly, the first occurrence is reported right away as `APP_CONTROL_DENIED` and the repeats within the next five minutes are folded into a single `APP_CONTROL_DENIED_SUMMARY` event. It carries `APP_CONTROL_COUNT` (the first occurrence included) and the first and last time seen in `APP_CONTROL_FIRST_TS` and `APP_CONTROL_LAST_TS`. A summary has its own event name, so a rule written against `APP_CONTROL_DENIED` is not triggered again for occurrences it was already told about.

Events carry the name of the policy that produced them in `APP_CONTROL_POLICY_LABEL`, which is the record name of the policy.

Useful fields on `APP_CONTROL_DENIED`:

| Field | Meaning |
| --- | --- |
| `FILE_PATH` | The program that was denied. |
| `HASH` | The file's SHA-256, when available. |
| `APP_CONTROL_SIGNER` | The signer the sensor saw. Absent in `permissive_sync` and `enforcing` when it is 128 bytes or longer. |
| `APP_CONTROL_SIGNING_ID` | The macOS code-signing identifier the sensor saw. |
| `APP_CONTROL_REASON` | Why the sensor reached the decision. |
| `APP_CONTROL_MATCHED_RULE` | Optional. The rule that matched, when there is one. |
| `APP_CONTROL_MATCHED_RULE_ID` | Optional. The id (record name) of the rule that matched. |
| `APP_CONTROL_POLICY_LABEL` | The name of the policy that produced the event. |
| `APP_CONTROL_SIGNATURE_STATUS` | What the signature check concluded: `1` valid, `2` unsigned, `3` invalid, `4` untrusted, `5` expired. Absent when no check was made. |
| `APP_CONTROL_MODE` | The mode of the policy in effect, as a number: `0` off, `1` permissive, `2` permissive_sync, `3` enforcing. |
| `APP_CONTROL_GENERATION` | The generation of the policy the sensor was running. |

The events also carry who ran the program (`USER_ID`, `USER_NAME`), the launching process (`PARENT`), and, where the platform provides them, the vendor trust (`APP_CONTROL_VENDOR_TRUSTED`), the issuer and root certificate thumbprints on Windows (`APP_CONTROL_ISSUER_THUMBPRINT`, `APP_CONTROL_ROOT_THUMBPRINT`, which you can paste into a `signer_root` rule), and the application's identity: the bundle on macOS, the version resource on Windows. See the [EDR events reference](../../../8-reference/edr-events.md#app_control_denied) for all of them.

To turn would-be blocks into something you can list and count, write a D&R rule that reports them:

```yaml
detect:
  event: APP_CONTROL_DENIED
  op: is
  path: event/APP_CONTROL_IS_ENFORCED
  value: 0
respond:
  - action: report
    name: app-control-would-block
```

Group the resulting detections by `FILE_PATH` or signer to see which programs matter most. A signer that appears on many machines is a candidate for a `signer` allow rule. A path seen on one machine is usually a one-off. To alert on actual blocks instead, match `1` and change the report name.

Watch `APP_CONTROL_UNRESOLVED` during the `permissive_sync` soak. Each one is an execution the sensor let through because it could not fully check it, for example when a `sha256` deny rule could not be compared. A missing hash does not always let a program through: see [Programs the sensor cannot hash](#programs-the-sensor-cannot-hash).

## Observations

The **Observations** tab under **Sensors > Endpoint Control > Applications** lists what your Windows, macOS and Linux sensors reported as blocked, would-be blocked, or already running when a policy arrived. Each row is one program across the organization, with the hosts it was seen on, the policies that hit it and when it was first and last seen. You can filter by platform, policy, signer, status and more, and search by name, path or hash. Use the counts to rank programs, not as exact totals: repeated reports of the same program on the same host are sampled, so the real number of executions can be higher.

Sensors that carry an `acl:<scope>` tag are not included, in Observations or in readiness, because their host and user names would be visible to anyone who can read Observations. Review those hosts through their `APP_CONTROL_DENIED` events before you enforce.

Select programs and choose **Allow** to turn them into rules. The dialog shows every rule it would create, what each one covers and which programs it skips, with the reason. Nothing is written until you apply it.

How a program is allowed depends on the platform, and you can choose another kind for any program that supports it:

| Platform | Default rule |
| --- | --- |
| Windows, macOS | `signer` when the program has a valid signature, then `signing_id` or `signer_root`, and `sha256` for an unsigned program. With no signature and no hash, `path` when ordinary users cannot write to the location; otherwise the program is skipped. |
| Linux | `path`, when only root can write to the program's location by default, and `sha256` otherwise. See [Observations on Linux](app-control/linux.md#observations-on-linux). |
| Seen on Linux and another platform | `sha256`, the one identity that holds on all of them. |

A path rule is only offered in locations that ordinary users cannot write to by default. A program in a home, temporary or cache directory is allowed by hash.

A program that has not been reported for 30 days leaves the list. The status and note you gave it are kept, and apply again if it comes back. Unsubscribing from the extension deletes the organization's observations.

### Observations from the API

The Observations tab sends these requests to the `ext-app-control` extension. Each runs with the caller's own permissions, so send them impersonated (`--impersonate` with `limacharlie extension request`). Every request also needs `ext.request`.

| Request | Needs | Parameters |
| --- | --- | --- |
| `list_observations` | `app_control.get` | `filters` (`status`, `disposition`, `platform` (`windows`, `macos`, `linux`), `policy`, `signer`, `signature_status`, `vendor_trusted`, `denied_by_rule`, `first_seen_from`/`first_seen_to`, `last_seen_from`/`last_seen_to` in epoch milliseconds, `search`), `sort_by` (`last_seen`, the default, `first_seen`, `hosts`, `executions`, `name`), `sort_asc`, `limit` (default 50, at most 200), `cursor`. |
| `get_observation` | `app_control.get` | `app_id` (required). Identity, totals per policy, triage status and the most recent hosts. |
| `list_observation_hosts` | `app_control.get` | `app_id` (required), `policy`, `hostname_prefix`, `limit` (default 50, at most 200), `cursor`. |
| `get_observation_summary` | `app_control.get` | none. Counts by status and disposition (`would_block`, `enforced`, `resident`, `terminated`), when data last arrived, and whether the rules are installed. |
| `get_readiness` | `app_control.get` | `policy` (omit for every policy). If you enforce the policy now: the programs that need attention, their hosts, and an estimated lower bound of blocks per day. |
| `list_signers` | `app_control.get` | `prefix`, `limit` (default 50, at most 200), `cursor`. |
| `set_observation_status` | `app_control.set` | `selection` and `status` (`new`, `ignored` or `pending`) required, `note`, `cursor`. Call again with `next_cursor` until done. |
| `allow_observations` | `app_control.set` | `selection` (required), `scope` (`{"mode": "observed"}`, the default, `"all"`, or `"policies"` with `policies`), `dry_run`, `confirm_broad` (needed for rules that trust a whole signer or certificate root, and for every installer rule), `installers` (`app_id` to an installer kind), `overrides` (`app_id` to a rule kind), `plan_digest` (the apply is refused when the plan changed since the dry run). |

A `selection` is either `{"app_ids": [...]}`, at most 500, or `{"filter": {...}, "exclude_ids": [...]}` with the filters of `list_observations`. `allow_observations` takes at most 5,000 programs by filter in one call, and refuses a larger selection.

The extension also answers `get_status`, which says whether the organization's [Event collection](exfil.md) rules make sensors send the Application Control events that Observations, the alerts and the policy reply depend on. It runs with the extension's own key, so it needs only `ext.request`. The `event_collection` object in the reply has a `state`: `ok`; `rule_missing` or `rule_partial` (the extension's rule is missing or incomplete, and the extension repairs it); `no_exfil_config` (subscribe `ext-exfil`); `exfil_config_disabled` (enable the `ext-exfil` configuration record); or `unknown` (it could not be read).

From version 5.20.0, the LimaCharlie CLI has a command for each of these requests:

| Request | CLI |
| --- | --- |
| `get_status` | `limacharlie app-control status` |
| `list_observations`, `get_observation`, `list_observation_hosts`, `get_observation_summary` | `limacharlie app-control observations list`, `get`, `hosts`, `summary` |
| `set_observation_status`, `allow_observations` | `limacharlie app-control observations set-status`, `allow` |
| `get_readiness` | `limacharlie app-control readiness` |
| `list_signers` | `limacharlie app-control signers` |

```bash
limacharlie app-control status --oid "$OID"
limacharlie app-control observations summary --oid "$OID"
limacharlie app-control observations list --platform linux --sort-by hosts --oid "$OID"
limacharlie app-control readiness --policy workstations --oid "$OID"

# Show the allow rules that would be written. Nothing is written.
limacharlie app-control observations allow --app-id "$APP_ID" --dry-run --oid "$OID"
# Write them: the plan_digest is the one the dry run returned.
limacharlie app-control observations allow --app-id "$APP_ID" --plan-digest "$PLAN_DIGEST" --confirm --oid "$OID"
```

`set-status` continues until every selected program is done. With an older CLI, send the requests with `limacharlie extension request --name ext-app-control --action <request> --impersonate`.

## Blocking a file from the console

Wherever the web console shows a SHA-256 hash, you can block that exact file with one action, without writing a rule by hand. **Block with Application Control** is offered on:

- the event detail panel (sensor timeline and the Query Console), as a button for the event's own `HASH` and as an action on any hash field in the event JSON;
- the detection viewer, as an action on the hash fields of the detection;
- the sensor's file hash view, and the modules of a process.

The action opens a confirmation that shows the hash and, when the event has one, the file path. You can add a comment and, optionally, an expiry. Confirming creates a rule in `app_control_rule`:

```json
{
    "action": "deny",
    "kind": "sha256",
    "value": "<the hash, in lowercase hex>"
}
```

The rule applies to every policy. Its record name is `deny-sha256-` followed by the first 16 hex characters of the hash, for example `deny-sha256-0123456789abcdef`, so blocking the same file twice never creates two rules. If that name already belongs to a different rule, the console uses the next free name (`...-2`, `...-3`). The rule is created, never overwritten, and it is stored enabled.

The dialog also tells you:

- **Already blocked.** An enabled deny for the same hash that applies to every policy and does not expire is already there, so nothing is created. A deny that is disabled, expired, limited to some policies, or temporary does not count: the dialog mentions it and still offers to create the block.
- **Only enforcing blocks.** A deny rule blocks only on sensors whose policy is in `enforcing` mode. Under `permissive` and `permissive_sync` the sensor reports the execution it would have blocked. If no enabled policy is in `enforcing` mode, the dialog warns that the rule will not block anything yet.
- **Allow rules.** An allow rule for the same hash does not defeat the block, because a deny always wins.

The action is offered only when the organization is subscribed to the `ext-app-control` extension and you hold `app_control.get` and `app_control.set`. The console reads the existing rules to choose a free name and to tell you when a file is already blocked, so `app_control.set` alone is not enough.

## Managed alerts

Application Control can install managed D&R rules that report detections for operational and enforcement events. All four alerts are **off by default**, including for existing subscriptions. To enable them, open the Application Control extension's **Configuration** view in the console, turn on the alerts you want, and save. Each toggle applies within about 5 minutes of saving, on the next sensor SYNC. Each option is independent of the policy's mode and `on_enable` setting.

To turn them on from a template, set the options in the `ext-app-control` record of the `extension_config` hive:

```yaml
version: 3
hives:
  extension_config:
    ext-app-control:
      data:
        alert_policy_refused: true
        alert_break_glass: true
        alert_enforced_blocks: true
        alert_resident_terminated: true
      usr_mtd:
        enabled: true
```

| Configuration option | Trigger | Detection name | Suppression |
| --- | --- | --- | --- |
| `alert_policy_refused` | A `SYNC` contains `APP_CONTROL_STATUS/APP_CONTROL_REFUSED`: the sensor reports a policy it declined. | `app-control-policy-refused` | Once per sensor and refused generation for 30 days. |
| `alert_break_glass` | A `SYNC` contains `APP_CONTROL_STATUS/APP_CONTROL_ENFORCED/APP_CONTROL_BREAK_GLASS` equal to `1`. | `app-control-break-glass` | Once per sensor per 24 hours. |
| `alert_enforced_blocks` | `APP_CONTROL_DENIED` with `APP_CONTROL_IS_ENFORCED` equal to `1`: an execution was actually blocked. | `app-control-enforced-block` | Once per sensor and application per 24 hours, identified by `HASH` when available, otherwise `FILE_PATH`. |
| `alert_resident_terminated` | `APP_CONTROL_RESIDENT` with `APP_CONTROL_IS_ENFORCED` equal to `1`: a program already running was stopped when the policy landed. | `app-control-resident-terminated` | Each termination is reported. |

Break glass exists on Windows only. The driver sets it when it loads, if Windows is starting in Safe Mode or if a local administrator has set the driver's override in the registry, and keeps it for as long as it stays loaded. While it is set the driver blocks nothing, whatever the policy says, and the enforcement point reports mode `0` with `APP_CONTROL_BREAK_GLASS` `1`.

Would-be blocks, unresolved executions, summaries, and resident programs that were only reported do not trigger the enforcement alerts. Turning on the resident alert does not itself stop programs; the policy must specify `on_enable: terminate` and be enforcing.

The detections have priority `3`. The original sensor event is in `detect`, and the following metadata is in `detect_mtd`. Values copied from the event are rendered as strings; an absent optional hash, policy label, or matched rule id is an empty string.

| Detection | Metadata keys |
| --- | --- |
| `app-control-policy-refused` | `refused_generation`, `reason_code`, `reason` (human-readable), `refused_at` (the sensor's refusal timestamp in Unix milliseconds). |
| `app-control-break-glass` | `break_glass`, `enforced_generation`, `policy_label` (the policy held by the sensor). |
| `app-control-enforced-block` | `file_path`, `hash`, `policy_label`, `matched_rule_id`, `generation`, `is_enforced`. |
| `app-control-resident-terminated` | `file_path`, `hash`, `policy_label`, `matched_rule_id`, `generation`, `is_enforced`. |

The refusal reasons are:

| `reason_code` | `reason` |
| --- | --- |
| `21` | invalid signature |
| `22` | foreign sensor or organization |
| `23` | expired policy |
| `24` | unknown signing key |
| `25` | policy refused |
| `26` | generation not newer |
| `27` | policy rolled back |
| `28` | host clock skew |

Other reason codes produce `unknown reason (<code>)`. To see the policy a sensor is running and the signing keys it accepts, which tells a key rotation apart from a tampered policy, send it the [`app_control_policy`](../../../8-reference/endpoint-commands.md#app_control_policy) command. A refusal report describes the refused generation, which can differ from the policy the sensor still holds. Repeated syncs carrying that generation are suppressed for the maximum supported D&R period, 30 days; an unchanged refusal can alert again after that window. Daily suppression periods are 24-hour windows rather than calendar days.

Rules are installed in `dr-managed` with names prefixed `ext-app-control-alert-`, using the detection name's suffix. The first sensor SYNC or internal extension request carrying changed saved settings reconciles the rules before responding, with an eight-second limit for rule updates. Concurrent requests for the same organization proceed without waiting. Subscription and extension refreshes also repair the rules. Turning an option off removes its rule within about 5 minutes of saving, and unsubscribing removes all four alert rules. A rule-update failure or timeout is logged and leaves the policy response unchanged. Only a fully successful update is cached; failed attempts retry on the next request. If rule updates fail or the service is busy, changes can take longer. Configuration validation rejects non-boolean alert values and leaves the rules unchanged; validating without saving does not enable or disable alerts. Existing detections remain available. The extension's API key needs `dr.set.managed`, `dr.list.managed`, and `dr.del.managed` to manage the rules.

The rules request access to the Resource ACL scopes the extension's API key belongs to. Add that key to the appropriate scopes to include ACL-restricted sensors. On a platform that rejects the ACL scope marker, installation retries without it and logs a warning; those rules cannot reach ACL-restricted sensors.

## Managing from the CLI

`limacharlie app-control policy` and `limacharlie app-control rule` manage the two hives, with the verbs `list`, `get`, `set`, `enable`, `disable`, `delete` and `tag`.

```bash
# List the policies and rules.
limacharlie app-control policy list --oid "$OID"
limacharlie app-control rule list --oid "$OID"

# Create or update a rule, enabled.
limacharlie app-control rule set --key allow-program-files --input-file rule.json --enabled --oid "$OID"

# Stop delivering a policy without deleting it. Sensors that hold it and match
# no other policy keep enforcing it. To stand it down, set "mode" to "off".
limacharlie app-control policy disable --key workstations --oid "$OID"
```

The generic `limacharlie hive` commands work too, with `--hive-name app_control_policy` and `--hive-name app_control_rule`.

Examples of both record types are on the [policy](../../../7-administration/config-hive/app-control-policy.md#examples) and [rule](../../../7-administration/config-hive/app-control-rule.md#examples) pages.

## Permissions

| Permission | Allows |
| --- | --- |
| `app_control.get` | Read policies and rules. With `ext.request`, also read [Observations](#observations) and readiness. |
| `app_control.set` | Create, edit and delete policies and rules, and their metadata. With `ext.request`, also set the status of observations or allow them. |

By default the Owner, Administrator and Operator roles have both, and `ext.request`. The Viewer role has `app_control.get` but not `ext.request`: it can read policies and rules, not Observations.

On a sensor's Overview, viewing the matching policy requires `sensor.get` and `app_control.get`. A live check also requires `sensor.task` and either `live_stream.ctrl` or `output.set`.

[Install mode](#install-mode) and [lockdown](#lockdown) also need `sensor.tag`, because they tag the host. [Blocking a file from the console](#blocking-a-file-from-the-console) needs both `app_control.get` and `app_control.set`.

## Limits

- 10,000 rules may apply to a single policy. This counts allow, deny and installer rules, and rules with no `policies` list count toward every policy. It is not checked when you save a rule: a policy that goes over it is no longer delivered, and sensors keep the policy they have.
- If the extension cannot read one enabled policy or rule, no policy is delivered in the organization until that is fixed. This happens when a [Resource ACL](../../../7-administration/access/resource-acls.md) scope hides a record from the extension's API key. Add that key to the scope, or disable the record.
- A rule that names a policy that does not exist is accepted and applies to nothing. Check the spelling of the names in `policies`.
- Policy record names are limited to 128 bytes and rule ids to 64 bytes.
- A policy can list at most 64 tags.

## Exporting compliance evidence

Open **Sensors > Endpoint Control > Applications**, select **Export compliance evidence**, and choose a
start and end time in UTC. Select **Collect evidence**. The dialog shows collection
progress, including the number of sensors read, and lets you cancel. Once the
files are ready, select **Download evidence bundle** to save a ZIP archive.
The default window is the preceding 30 days.

The export reads data without changing policies, rules, sensors, or observation
triage. Sensor collection pages through the entire organization, including sensors
that have never reported Application Control. It does not export only the Fleet
page currently visible. If pagination fails, repeats records, or returns a changed
sensor total, that section's partial results are discarded and marked unavailable.
If the sensor count changes during collection, the report identifies inventory
changes as the reason. Retry when sensor enrollment and removal are quieter.
Retry the export to collect the section again. Canceling discards the export.

### Files and evidence

The archive contains:

- **report.pdf**: the report metadata, requirement coverage, policies, rule summaries,
  enforcement coverage, observations, and available change history.
- **report.html**: the same localized report as selectable, searchable text. The PDF
  renders text with browser fonts to preserve all supported languages; use the HTML
  companion for text selection and accessibility.
- **evidence.json**: the evidence, section availability, timestamps, and localized
  report content. Its `formatNotes` explicitly identify the raw sections: machine-readable
  field names, API enum values, numeric codes, and boolean flags remain unchanged.
  The `report` field uses the same localized labels as the PDF and HTML.
- **rules.csv**, when policy/rule read permission is available: the complete rule
  list, including action, kind, value, policy scope, enabled state, expiry, comment,
  and hive change metadata. Disabled and expired rules are included.
- **fleet.csv**, when sensor-list permission is available and collection completes:
  every collected sensor's identity and last-reported Application Control posture,
  using console labels for mode, enforcement connection, break-glass, and issues.
- **observations.csv**, when observation collection completes: every retained
  application selected by the window, with console labels for signature status,
  vendor trust (Yes, No, or Unknown), enforcement, and triage status. Executions
  use the console's lower-bound display (for example, **1,234+**), or **none seen** when no executions were reported.

The report identifies the organization, exporting user, generation time, collection
start, and selected window. Policies include targeting, priority, mode, stance,
OS vendor trust, behavior for programs already running, **Notify users of blocks**,
**Show tray icon**, enabled state, and the last
change timestamp and author returned in hive `sys_mtd`. Rule summaries distinguish
all rules from active rules, temporary allow exceptions from other rules, and
trusted installer rules. The PDF, HTML, and CSV values use the current console labels
in the selected language. Omitted notification and tray settings default to No;
the report describes configuration, not proof that an end-user notification appeared.

Fleet evidence counts reporting sensors by mode and held policy, sensors with no
Application Control report, refused policies, break-glass, and degraded enforcement.
It also identifies posture reports older than 24 hours. The inventory includes
unsupported platforms; their presence or absence of a report does not establish
protection. Policy and rule configuration and Fleet posture are current snapshots,
collected at different times, **not proof of continuous enforcement throughout the
selected window**.

Observations count distinct retained applications whose `last_seen` is in the
selected window and whose retained dispositions include a block or would-block.
The report includes the top applications ranked by retained execution lower bounds,
plus the last ingestion time and retained shedding count. **These are not exact
block-event or would-block-event totals for the window.** Dispositions and execution
lower bounds span retained history, and an application can appear in both groups.
An application seen again after the window can be absent from this selection.
Retention, discarded observations, and delayed ingestion can omit activity.
The observation actions do not provide time-bucketed event totals, so the report
explicitly identifies those totals as unavailable.

If retained observations change between pages (for example, an application's
`last_seen` moves past the window end), that section is marked unavailable with
this reason and its partial results are discarded. An earlier end time can reduce
changes caused by applications running during collection.

Available change history comes from retained organization audit entries for
Application Control policy and rule hives in the chosen window. Entries may not
contain before/after values. Missing retained entries do not establish that no
changes occurred, and the export does not reconstruct historical policy state.
The PDF and HTML show the newest 100 matching entries and the total returned;
`evidence.json` includes every fetched matching entry.

### Permissions and unavailable sections

The export respects the exporting user's permissions. It keeps unavailable
sections in the report with an explanation rather than presenting missing data as
zero activity or failing the whole export.

| Section | Required permission |
| --- | --- |
| Policies and rules | `app_control.get` |
| Fleet enforcement coverage | `sensor.list` |
| Observations | `app_control.get` and `ext.request` |
| Change history | `audit.get` |

For example, an export without `audit.get` states
**Not available: missing permission audit.get** in the change-history section.
A section whose collection fails is marked unavailable and includes no partial
inventory. Its CSV is omitted; the PDF, HTML, and JSON explain the omission.

### Coverage statements for an auditor

The report presents evidence and **capability coverage**, not a compliance
certification, a pass/fail decision about the organization, or an Essential Eight
maturity rating. An auditor must assess the actual scope, authorization process,
exceptions, and enforcement gaps. An enforcing allowlist policy can deny program
execution by default and permit exceptions. A blocklist policy, or a policy in Audit or Rehearsal mode, does
not implement allow-by-exception.

| Requirement or application type | Capability coverage | Reason |
| --- | --- | --- |
| CIS Controls v8 2.5, Allowlist Authorized Software | Partially covered | Windows, macOS and Linux program execution can be allowlisted. Fleet scope, exceptions, and enforcement must be assessed; scripts and libraries are not controlled. |
| CIS Controls v8 2.7, Allowlist Authorized Scripts | Not covered | Scripts are **not controlled**. Only program execution is controlled, which on Linux includes a script file started directly through its `#!` line. Allowing an interpreter does not authorize or constrain the scripts it runs. |
| Australian Essential Eight, Application control | Partially covered | Executables are supported; the other application types below are not covered. No maturity level is claimed. |
| Executables | Covered capability | Process-start control on supported Windows/macOS/Linux sensors. Blocking requires an enforcing policy; allow-by-exception requires allowlist stance. |
| Software libraries / DLLs | Not covered | Library and DLL loading is not controlled. |
| Scripts | Not covered | Script content and execution within an allowed interpreter are not controlled. |
| Installers (MSI) | Not covered | MSI packages are not controlled. Trusted installer rules provide executable trust exceptions, not MSI allowlisting. |
| Compiled HTML / HTA | Not covered | CHM and HTA execution is not controlled. |
| Control panel applets | Not covered | CPL applets are not controlled. |
| NIST SP 800-53 CM-7(5), Authorized Software — Allow-by-exception | Partially covered | Enforcing allowlist policies support deny-by-default with exceptions. This export does not establish the organization's approved inventory, review process, or continuous enforcement. |

Trusted installer rules can trust program descendants or written executables. Treat
them as broad trust exceptions when assessing the allowlist, alongside vendor,
signer, and path-based trust. They do not add script, library, or MSI package control.

The requirement references are the
[CIS Controls v8](https://www.cisecurity.org/controls/v8),
[ASD application control guidance](https://www.cyber.gov.au/business-government/protecting-devices-systems/hardening-systems-applications/system-hardening/implementing-application-control),
and [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).

## See Also

- [Application Control policies](../../../7-administration/config-hive/app-control-policy.md)
- [Application Control rules](../../../7-administration/config-hive/app-control-rule.md)
- [Network Control](network-control.md): the host firewall that shares this extension
- [Sensor tags](../../../2-sensors-deployment/sensor-tags.md)
- [Config Hive overview](../../../7-administration/config-hive/index.md)
- [Permissions](../../../8-reference/permissions.md#application-control)
- [EDR events reference](../../../8-reference/edr-events.md#app_control_denied)
