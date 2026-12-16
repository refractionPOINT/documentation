# Network Control

!!! warning "Preview"
    Network Control is a preview feature. It is available in every region through the CLI and the API. The console view is enabled separately, so your organization may not show it yet. It needs endpoint agent 5.6.0 or later, and Windows also needs kernel driver 5.6.0 or later (see [Platform support](#platform-support)). Details can still change. See [Turning it on in an organization](#turning-it-on-in-an-organization).

## Overview

Network Control is a host firewall that the LimaCharlie sensor enforces on Windows, macOS and Linux. You write an ordered list of allow, deny and monitor rules, set what happens to traffic that no rule matches, and the extension delivers the result to every matching sensor the next time it syncs.

- Rules match on protocol (TCP, UDP, ICMP), port, direction, remote address (CIDR ranges), remote domain, application, user and time of day.
- The common deployment is default-deny outbound with explicit allows. Rules are evaluated in order and the first match wins.
- A `monitor` rule never decides. It reports what it would have denied and judging carries on, so you can find out what a rule would break before you enforce it. Whether the traffic then passes is up to the later rules and the default (see [Actions and defaults](#actions-and-defaults)).
- The policy is declarative. You describe it in two [Config Hive](../../../7-administration/config-hive/index.md) types, and the cloud signs each policy before it reaches a sensor. The sensor verifies the signature.
- Denials and would-be denials are events on the sensor's timeline, up to a rate limit on a busy host (see [Events](#events)).

Network Control is part of the Application Control extension (`ext-app-control`). It has its own hives and its own signed policy, separate from Application Control's. It uses the same [permissions](#permissions).

## Requirements

- The `ext-app-control` extension subscribed in the organization. See [Enabling the extension](app-control.md#enabling-the-extension).
- Endpoint agent 5.6.0 or later. An older agent ignores the policy. [Upgrade](../../../2-sensors-deployment/endpoint-agent/versioning-upgrades.md) sensors first.
- On Windows, kernel driver 5.6.0 or later as well. The driver is versioned separately from the agent (see [Platform support](#platform-support)).
- A [supported platform](#platform-support).
- The three Network Control events in the organization's event collection, or nothing is reported. See [Collect the events](#2-collect-the-events).
- The `app_control.get` and `app_control.set` [permissions](../../../8-reference/permissions.md#application-control) to read and write policies and rules. Rules that reference a Lookup also need `lookup.get` on it. See [Lookups in rules](../../../7-administration/config-hive/network-control-rule.md#lookups-in-rules). See [Permissions](#permissions) for the additional access needed to check live status.
- For sensors that carry an `acl:` scope tag, the extension's key (`_ext-app-control-<uuid>`) as a member of that scope. Until it is, those sensors receive no policy and no policy change, a rollback to `mode: off` included. See [Resource ACLs: Extensions](../../../7-administration/access/resource-acls.md#extensions).
- For rules that reference a Lookup, the extension's own key must hold `lookup.get` as well. See [Let the extension read Lookups](#3-let-the-extension-read-lookups).

Network Control has no product key in the [Pricing API](../../../7-administration/billing/pricing-api.md) yet, and no price is published for it here.

## Turning it on in an organization

These steps apply to a new organization and to one that already uses Application Control. Do them in order, and write no `enforcing` policy until step 5.

### 1. Check your access

Check that you can read the organization's policies:

```bash
limacharlie network-control policy list --oid <oid> --output yaml
```

This command is in the LimaCharlie CLI from version 5.20.0; with an older CLI, use `limacharlie hive list --hive-name network_control_policy`.

A list, even an empty one, means you can go on. A permission error means your user or API key lacks `app_control.get` (see [Permissions](#permissions)).

In the console, go to **Sensors > Endpoint Control** and select **Network**. In earlier console versions, open **Sensors > Network Control**. The option appears only when the console view is enabled for your organization, the organization is subscribed to `ext-app-control` and you have `app_control.get`. Without it, use the CLI or the API: policies, rules and enforcement work the same. Network Control shares the [Application Control](app-control.md) subscription and policy permissions. Its **Policies** and **Rules** are independent.

Select **Denied connections** to search the last 24 hours of enforced and would-be denies if you have permission to search events. Everything on this page can be done with the CLI and the API.

### 2. Collect the events

A sensor sends only the events its event collection list names. Network Control adds three: `NETWORK_CONTROL_DENIED`, `NETWORK_CONTROL_DENIED_SUMMARY` and `NETWORK_CONTROL_RESIDENT` (see [Events](#events)).

They are in the default lists for Windows, macOS and Linux. An organization that is not subscribed to the [Exfil extension](exfil.md) uses the default lists, so it already collects them. An organization that subscribes to Exfil now starts with them too. **An organization that subscribed to Exfil before the events were added to the default lists keeps the lists it has**, so it does not collect these events until you add them. Check under **Sensors > Event Collection** in the console, or in the `ext-exfil` record of the `extension_config` hive. If the events are missing, add an Event Collection rule like this one to the `ext-exfil` configuration (keep the rules already there):

```yaml
exfil_rules:
  list:
    network-control:
      events:
        - NETWORK_CONTROL_DENIED
        - NETWORK_CONTROL_DENIED_SUMMARY
        - NETWORK_CONTROL_RESIDENT
      filters:
        platforms:
          - windows
          - mac
          - linux
```

The sensor sends the events only while it holds a policy whose mode is not `off`, so collecting them costs nothing before that.

### 3. Let the extension read Lookups

Skip this step if no rule will reference a [Lookup](../../../7-administration/config-hive/lookups.md).

The extension reads the Lookups your rules name with its own key in the organization, and that key needs `lookup.get`. A subscription made after `lookup.get` was added to the extension already has it. **A subscription made before then keeps its old key**, and every policy whose rules use a Lookup stops updating: its sensors keep the policy they hold, and an organization error says the Lookup could not be read. Policies without Lookups are not affected.

To give an existing subscription the extension's current permissions, re-key it:

```bash
limacharlie extension rekey --name ext-app-control --oid <oid>
```

This replaces the extension's key in the organization with one that carries the extension's current permissions, `lookup.get` included. It does not change your policies or rules. Re-keying needs the `billing.ctrl` and `user.ctrl` [permissions](../../../8-reference/permissions.md). Prefer it to unsubscribing and subscribing again, which briefly removes the `ext-app-control-sync` rule and can delete data the extension keeps for the organization.

If you are not sure whether your subscription predates the change, re-key anyway: it is safe to repeat. If a policy that uses a Lookup still does not update afterwards, the organization errors name the Lookup and why it could not be read.

### 4. Upgrade the sensors

Upgrade the sensors that a policy will cover to endpoint agent 5.6.0 or later, and on Windows check that the host also runs kernel driver 5.6.0 or later. A sensor that cannot enforce applies nothing. An older agent ignores the policy and reports no Network Control [status](#status-and-degraded-bits) at all. A Windows host whose driver does not include Network Control reports `UNSUPPORTED`.

### 5. Observe, then enforce

Write a `permissive` policy for a pilot tag and follow [Rolling out](#rolling-out). Keep [Rolling back](#rolling-back) at hand.

## How it works

Two hives hold the configuration. Both are partitioned by organization.

| Hive | One record is | Page |
| --- | --- | --- |
| `network_control_policy` | A policy. It says which sensors it covers (by platform and tag), the mode, and the default action for inbound and outbound traffic. | [Policies](../../../7-administration/config-hive/network-control-policy.md) |
| `network_control_rule` | A rule. It allows, denies or monitors traffic that matches its conditions, for every policy or only the ones you name. | [Rules](../../../7-administration/config-hive/network-control-rule.md) |

A sensor gets the first enabled policy, ordered by `priority` and then by name, whose platform and tags match it. The rules that apply to that policy are the enabled, unexpired rules whose `policies` list is empty or names it.

The sensor compiles the policy and hands it to an enforcement component: the Windows driver, the macOS network extension or the Linux eBPF programs. The status and this page call it the **enforcement point**, or the point. It is what judges and blocks flows.

When a new flow starts, the sensor judges it once:

1. It checks the [always-allowed traffic](#traffic-that-is-always-allowed). That is allowed.
2. It walks the policy's rules in order, lowest `order` first. Ties are broken by the rule id, byte by byte. The first rule whose conditions all match decides: `allow` lets it through and `deny` blocks it.
3. A `monitor` rule that matches does not decide. It reports that it would have denied the flow, and judging carries on with the next rule. The flow's fate is the fate the later rules and the default give it.
4. If no rule decided, the policy's `default_inbound` or `default_outbound` decides, according to the flow's direction.

This is an ordered first match, not "deny wins" as in Application Control. Position is the meaning, so every rule must have an `order`, and put the specific rules before the general ones.

A rule matches only when every condition it names matches. A condition the rule leaves out matches anything. A rule with `remote_nets` and `remote_domains` matches a remote that is in either.

### Modes

| Console mode | Policy value | What the sensor does |
| --- | --- | --- |
| **Off** | `off` | Skips policy evaluation. |
| **Audit** | `permissive` | Evaluates each new connection and reports what the policy would deny. Blocks nothing. |
| **Enforcing** | `enforcing` | Blocks the connections the policy denies. |

The API also accepts `permissive_sync`. Earlier consoles called it **Rehearsal**. For network connections it behaves exactly like **Audit**, so the console shows it as **Audit** and preserves the stored value when you edit other fields.

A would-be denial in a permissive mode is a `NETWORK_CONTROL_DENIED` event with `NETWORK_CONTROL_IS_ENFORCED` set to `0`. See [Events](#events).

### Actions and defaults

| Value | Where | Effect |
| --- | --- | --- |
| `allow` | Rule, default | The flow passes. |
| `deny` | Rule, default | The flow is blocked in `enforcing` mode, and reported as a would-be denial in the permissive modes. |
| `monitor` | Rule, default | As a **default**: the flow passes and is reported as a would-be denial with reason `MONITOR`. As a **rule**: it only reports, and judging carries on with the next rule. |

`monitor` and `deny` side by side, in an `enforcing` policy:

| | `deny` rule | `monitor` rule |
| --- | --- | --- |
| Decides the flow | Yes, judging stops | No, judging carries on with the next rule |
| The flow | Blocked: the connection attempt fails (on Linux with `EPERM`) | Passes only if a later rule or the default lets it through |
| Event | `NETWORK_CONTROL_DENIED` with `NETWORK_CONTROL_IS_ENFORCED` `1` | `NETWORK_CONTROL_DENIED` with `NETWORK_CONTROL_IS_ENFORCED` `0`, reason `MONITOR` |
| [Enforced-deny alert](#managed-alerts) | Can fire | Never fires |
| Counted in `NETWORK_CONTROL_N_MONITOR_RULES` | No | Yes |

How `monitor` behaves:

- A `monitor` rule never decides. It only reports. It lets a flow through only when a later `allow` rule, or an `allow` or `monitor` default, would let it through anyway.
- **Under an enforcing `deny` default, a monitor rule does not keep traffic flowing.** A flow that matches the monitor rule and that no later rule allows falls to the deny default and is blocked, and it is reported as that deny (reason `DEFAULT`), not as `MONITOR`.
- It reports only when it comes before the rule or default that decides the flow. A monitor rule placed after the deciding rule is never reached.
- When an enforced deny decides the flow, the deny is what is reported, not a monitor rule that matched ahead of it.
- A `monitor` default allows the flow and reports it as a would-be denial that names the rule id `default`. This is how you soak a default-deny: change `default_outbound` from `deny` to `monitor`.
- A global permissive mode is the same mechanism: in `permissive` and `permissive_sync`, and while a lapsed lease has demoted the enforcement point, every deny, whether from a rule or from a default, is treated as a monitor. The flow passes and the would-be denial is reported. If a monitor rule also matched earlier, the earliest of the two is reported.
- A monitor report never raises a user notification, never fires the [enforced-deny alert](#managed-alerts), and is never reported as a [resident flow](#flows-that-already-exist), because a monitor rule never decides.

### What allow means

`allow` means "Network Control has no objection". It does not open anything.

- On Windows, an allowed flow can still be blocked by Windows Firewall, host isolation or another product's filter. A deny from Network Control overrides them, but another filter at or above Network Control's can in turn lift its denies. The status then says `HARD_PERMIT`. See [What fails open and what fails closed](#what-fails-open-and-what-fails-closed).
- Host isolation ([`segregate_network`](../../../8-reference/endpoint-commands.md#segregate_network)) is independent and wins: Network Control never permits a flow that isolation blocks.

### Traffic that is always allowed

Before the rules, the sensor allows:

- the sensor's own traffic, identified by the sensor process itself;
- loopback, and a flow whose local and remote addresses are the same (the host talking to one of its own addresses);
- DHCPv4 and DHCPv6 client traffic, recognized by its UDP ports and not by the program that sends it;
- IPv6 neighbour discovery and router solicitation and advertisement.

Network Control judges TCP, UDP and ICMP only. **Every other IP protocol, such as GRE, ESP (IPsec) or SCTP, always passes**, even under an enforcing `deny` default, and no event reports it. Use your network firewall to block those protocols.

Everything else is the policy's. In particular, nothing exempts a cloud VM's [metadata service](#cloud-vm-metadata-service) or your DNS servers: allow them yourself.

### Flows that already exist

A policy judges a flow when it starts. A policy change never cuts a connection that is already open.

When a policy that is `enforcing` is installed, the sensor lists the TCP connections that are already open and judges each. Those the policy would deny are reported as `NETWORK_CONTROL_RESIDENT` events. They are only reported, never cut. A flow that only a `monitor` rule matched is not one of them. The count is in the status as `NETWORK_CONTROL_N_RESIDENT`.

This check has limits. UDP flows are not listed. A connection is judged without the domains the sensor has learned, so no `remote_domains` rule matches it: under a deny default, a connection that only a domain `allow` covers is reported, and under an allow default, one that only a domain `deny` covers is not. The check runs again for each new generation of an enforcing policy, so every edit and every new signature reports the same long-lived connections again, and the count is that of the latest check.

### Lease and aging

- **Lease.** The sensor holds a policy under a 10 minute lease that it renews itself while it runs. If the lease lapses, the enforcement component (the driver, the extension or the eBPF programs) demotes itself to permissive and the status says `LEASE_LAPSED`. On Windows and macOS, a sensor upgrade or restart therefore does not open the firewall, but a sensor that stays stopped does, within 10 minutes. On Linux the eBPF programs belong to the running sensor and are removed with it: when the sensor stops, restarts, is upgraded or is killed, nothing is judged from that moment until the sensor is running again and has installed its policy again.
- **Offline enforcement timeout.** Open **Advanced settings** in the network policy editor. The default, **Never**, lets the sensor keep enforcing without a policy refresh. Choose a duration to have the sensor switch to **Audit** and stop blocking connections if it cannot refresh the policy in time. The timer starts when the cloud signs the policy. The sensor requests a new signature halfway through the period. See [Maximum age](../../../7-administration/config-hive/network-control-policy.md#maximum-age).

### What fails open and what fails closed

Network Control is a host firewall, not a tamper-proof one. Stopping or killing the sensor lets the firewall lapse to permissive within 10 minutes on Windows and macOS, and stops it at once on Linux. Read this table before you rely on a deny.

| Situation | Result | What you see |
| --- | --- | --- |
| Windows and macOS: the sensor stops or is killed, and the 10 minute lease lapses | **Fails open.** The enforcement component demotes itself to permissive. | `LEASE_LAPSED` |
| Linux: the sensor stops, restarts, is upgraded or is killed | **Fails open at once.** The eBPF programs are removed with the sensor, so nothing is judged until the sensor is running again and has installed its policy again. | No status while the sensor is down |
| A policy's `max_age_sec` expires and the sensor cannot get a fresh signature | **Fails open.** Demoted to permissive. | `POLICY_STALE` |
| Unsupported kernel or platform | **Fails open.** Nothing is applied. | `UNSUPPORTED` |
| Linux: an eBPF program is no longer attached | **Fails open** for the flows that program judges. | `DETACHED` |
| No policy installed, or its state has not arrived yet | **Fails open.** Nothing is judged, or every rule is treated as active in permissive mode. | `NO_POLICY`, `NO_TABLE`, `NO_STATE` |
| Windows: another filter at or above Network Control's lifts its denies | **Fails open** for those flows. | `HARD_PERMIT` |
| The sensor could not identify a program or user | **Fails open** for deny rules that name `apps` or `users`: they do not match. | `NO_IDENTITY`, `CLASSIFY_INCOMPLETE`, reason `PENDING_CLASS` |
| Domain rules on a host that learns no domains | **Fails open for deny, closed for allow.** A domain `deny` matches nothing and the traffic passes. A domain `allow` matches nothing, so under a deny default the traffic is blocked. | `NO_DOMAINS`, `NO_RESOLVERS` |
| A sensor stops matching any policy | **The previous policy stays** on the sensor, enforcing. | The old `NETWORK_CONTROL_POLICY_LABEL` |
| A new policy is refused by the sensor, goes over a limit, or has an invalid rule | **The previous policy stays.** A new urgent deny never arrives. | `POLICY_REFUSED`, an organization error |
| A policy with a deny default and no allow rules | **Fails closed.** The host opens no TCP, UDP or ICMP connection, apart from [traffic that is always allowed](#traffic-that-is-always-allowed). | The flows are denied |

A malformed policy is refused as a whole and the sensor keeps the one it has. Network Control never applies half a policy.

Two consequences:

- Do not rely on a domain `deny` rule to block something. Use `remote_nets` for anything that must be blocked. See [Domain rules and their limits](#domain-rules-and-their-limits).
- After you change a rule, watch the organization errors and the sensors' `POLICY_REFUSED` status. A refused or over-limit policy leaves the sensors on the old one without anything else telling you.

## Platform support

| Platform | Support | How it enforces |
| --- | --- | --- |
| Windows | Supported with kernel driver 5.6.0 or later | Windows Filtering Platform filters on connect and on accept, installed by the sensor's kernel driver. Blocks with an access-denied result. |
| macOS | Supported, with the sensor's system extension and content filter approved | The sensor's network system extension judges each new flow. |
| Linux | Kernel 5.8 or later, and the RHEL 8 kernel `4.18.0-553` | eBPF programs on connect, send, bind, and on received packets. Domain rules need kernel 5.9 or later (or RHEL 8's `4.18.0-553`). |
| Linux, kernel earlier than 5.8 (for example 5.4) | Not supported | The sensor reports `UNSUPPORTED` and applies nothing. |
| Other platforms | Not supported | |

Notes on Linux:

- Kernel 5.8 is the first with the process-identity helper the sensor needs to tell its own connections from yours. RHEL 8's `4.18.0-553` carries it as a backport, and is supported. Support is decided by whether the eBPF programs load on the host, never by the version string, so other 4.18 builds are untested rather than unsupported: the status tells you.
- Domain learning needs kernel 5.9 or later, or RHEL 8's `4.18.0-553`. On kernel 5.8 the sensor learns no domains, so `remote_domains` rules match nothing and the status says `NO_DOMAINS`. Address, port, application and user rules are not affected.
- It has been exercised on RHEL 8 family (Rocky Linux 8), Ubuntu 20.04, 22.04 and 24.04, Debian 12 and Fedora 45.
- **Containers and pods are covered too.** A policy on a container host or a Kubernetes node also judges the connections of the containers that run on it. Before you enforce a `deny` default there, soak it with `monitor` and allow what the containers need, such as cluster DNS, the API server, the image registry and the applications' own destinations. Use `remote_nets` for them: domain rules match nothing for a container or pod with a network namespace of its own.
- Only ICMP requests, such as ping, are judged. ICMP errors, redirects and other messages that are not requests always pass. An inbound ping is judged when the host answers it, so a denied one gets no reply.
- A rule with `apps` or `users` never matches ICMP on Linux.
- A program is unidentified when it starts, until the sensor has identified its process shortly after, and nothing is held meanwhile. A rule with `users`, or with `apps` other than an exact `path`, does not match the connections a program opens as soon as it starts: they are decided as an unidentified program, with reason `PENDING_CLASS`. See [Applications](../../../7-administration/config-hive/network-control-rule.md#applications).
- Sockets bound before the first policy are named by a sweep that runs when a policy is installed and every 60 seconds after. The status shows `OWNERS_UNKNOWN` until the first sweep completes.
- A service started by its first incoming connection holds no socket when that connection is judged. An inbound rule scoped by `apps` for such a service needs a `ports` condition beside it.

Notes on Windows:

- Enforcement is in the sensor's kernel driver, which is versioned and released separately from the agent. Driver 5.6.0 is the first that includes Network Control. A host that runs an agent that knows Network Control with an older driver reports `UNSUPPORTED` and applies nothing, while macOS and Linux hosts on the same agent enforce. Check the status of a few Windows hosts before you rely on a Windows policy.
- Network Control has no minimum Windows version of its own: it runs wherever the sensor's kernel driver runs, Windows 7 SP1 and Windows Server 2008 R2 SP1 included. Programs are identified more slowly on those two. On Windows 8 and later, a new process of a program the sensor has already identified is known to `apps` rules as soon as it starts. On Windows 7 and Windows Server 2008 R2 it is not: each new process is unidentified until the sensor has identified it, so its TCP connections are held meanwhile, and its UDP and ICMP flows are decided as an unidentified program, with reason `PENDING_CLASS`. See [Applications](../../../7-administration/config-hive/network-control-rule.md#applications).

Notes on macOS:

- Enforcement needs the sensor's system extension and its network content filter, both approved on the Mac. Until they are, or if the content filter is turned off, nothing is judged and no connection is blocked. Approve both across a fleet with the [MDM configuration profile](../../../2-sensors-deployment/endpoint-agent/macos/mdm-profiles.md), and check the [status](#check-what-a-sensor-is-running) of a few Macs before you rely on a policy.
- ICMP from sockets (ping, raw sockets) is judged. ICMP that the kernel answers by itself, such as the echo reply to an incoming ping, is not seen. Do not rely on an inbound ICMP deny (or `default_inbound: deny`) to stop a Mac answering pings. The status says `NO_ICMP` when this applies.
- A service that launchd starts on an incoming connection, such as Remote Login (`sshd`), has that connection accepted by launchd, so it is judged as launchd's. An inbound rule scoped by `apps` to the service does not match it. Under `default_inbound: deny`, allow such a service with a `ports` rule.
- A denied inbound TCP connection completes its handshake and is then reset. The client sees a reset, not a timeout, and a port scan can show the denied port as open.

Sensor modes: a sensor tagged `lc:response` or [`lc:sleeper`](../../../2-sensors-deployment/sensor-tags.md#lcsleeper) does not run Network Control, so no policy is applied to it. A sensor tagged `lc:epp` does.

A sensor that cannot enforce never applies part of a policy. It reports why in the [status](#status-and-degraded-bits).

## Rolling out

Start where nothing can be blocked, and move forward once the reports are quiet. Tags make this easy: a policy targets a tag, and moving a sensor between stages is a tag change.

1. **Observe.** Create a policy in `permissive` for a pilot tag, with your intended default and rules. Every flow it would deny is a `NETWORK_CONTROL_DENIED` event with `NETWORK_CONTROL_IS_ENFORCED` set to `0`.
2. **Fix the rules.** Read the would-be denials (see [Reading would-be denials](#reading-would-be-denials)), and add an allow rule for each legitimate destination. Allow DNS to your resolvers first, and the [metadata service](#cloud-vm-metadata-service) on cloud VMs.
3. **Soak with `monitor`.** To soak a default-deny, set `default_outbound: monitor`: everything the default would have blocked is reported and passes. To soak one new deny rule, write it as `monitor` in a policy where a later allow rule or an `allow` or `monitor` default lets the flow through, then change it to `deny` when the reports are quiet. A monitor rule never decides, so under an enforcing `deny` default it does **not** keep traffic flowing. The [rule page](../../../7-administration/config-hive/network-control-rule.md#soaking-before-enforcing) has an example.
4. **Enforce the pilot.** Add a policy with a lower `priority` number that targets an `enforcing` tag. Tag a small group and watch them.
5. **Widen.** Tag more machines. Keep a broad `permissive` policy last so untagged machines keep reporting.

A sensor that matches no policy at all keeps the last policy it received, so keep that broad policy in place. To step back, see [Rolling back](#rolling-back).

!!! warning "Deleting does not disarm"
    Removing a policy, disabling it, or unsubscribing from the extension does not disarm sensors that already hold a policy. They keep enforcing it. To stand enforcement down, set the policy to `mode: off` and let the sensors sync before you remove anything.

!!! warning "Default-deny outbound blocks DNS and the metadata service too"
    An `enforcing` policy with `default_outbound: deny` and no outbound allow rule blocks every new outbound TCP, UDP and ICMP flow that is not [always allowed](#traffic-that-is-always-allowed). Before you enforce it, add an allow rule for your DNS resolvers and, on cloud VMs, for the metadata service. Nothing in the organization's errors warns you about such a policy, and the rules are never added for you. The console's policy editor shows a warning while you edit one. The CLI and the API do not.

!!! warning "Inbound deny can lock you out"
    A `default_inbound: deny`, or an inbound `deny` rule, blocks every new inbound flow that no rule allows: ssh, RDP, WinRM, monitoring probes and, on cloud VMs, the platform's load balancer and health-check traffic. Before you enforce one, allow your management ports from your admin ranges, and the health-check sources of the cloud. The sensor's own traffic is exempt, so the sensor keeps syncing, and the way back is `mode: off`.

### Check what a sensor is running

Saving a policy or rule updates the cloud configuration. A sensor can keep using the previous policy until it syncs and applies the change.

Where the console offers **Check sensor status**, you can start in either place.

- On the sensor's **Overview**, look under **Endpoint controls**. The Network Control card shows the saved policy that matches the host's platform and tags, including its inbound and outbound defaults. **View matching rules** opens the organization’s rules filtered to that policy. Choose **Check sensor status** to request a report for both Network Control and [Application Control](app-control.md#check-one-sensor) on that host.
- Under **Sensors > Endpoint Control > Network**, choose **Check sensor status** from either tab. Select an online sensor and choose **Check now**. This view also shows the rule counts.

Each check requests one report. Use **Check again** for a fresh reading. In the **Network** view, read the three rows together.

- **Saved configuration** shows the enabled policy with the name the sensor reported. If you expected a different policy, check its priority, platforms and tags.
- **Sensor** shows what the agent loaded. Compare the mode, rule count and monitor count with the saved configuration.
- **Enforcement point** shows what the host's network filter reports. If the agent reports **Off** but the filter still reports **Enforcing**, the host may still block connections. An unknown state or a missing reply cannot confirm a rollback.

If the values differ, check again after the next sync. A sensor that demoted its policy reports **Audit** even if the saved mode is **Enforcing**. If the difference persists, check `NETWORK_CONTROL_DEGRADED` and `NETWORK_CONTROL_REFUSED` under [Status and degraded bits](#status-and-degraded-bits). Matching modes and counts alone cannot confirm an edit to a rule. For example, changing a port leaves the rule count unchanged. Test a connection on that port and [check the events](#events).

### Rolling back

The way back is an explicit `mode: off` that reaches the sensors. Deleting or disabling a policy is not a rollback (see the warning above): a sensor that matches no policy keeps enforcing the one it holds.

1. **Set `mode: off`.** For one group of hosts, change the policy that covers them to `"mode": "off"` and save it (see [Standing down](../../../7-administration/config-hive/network-control-policy.md#standing-down)). To stand down every sensor at once, save one more policy that matches everything and is checked first: no `platforms`, no `tags`, the lowest `priority` in the organization (for example `-2147483648`) and `"mode": "off"`. Its defaults are required but have no effect while the mode is `off`.
2. **Let the sensors sync.** An online sensor picks up the change at its next sync. Sensors sync every 5 minutes, so it can take that long, and up to about 6 minutes when a sync comes within a minute of the save. In `off` nothing is judged, so connections that were blocked work again.
3. **Check.** In each sensor's next `SYNC`, `NETWORK_CONTROL_STATUS/NETWORK_CONTROL_MODE` is `0` and `NETWORK_CONTROL_GENERATION` is the new policy's. A sensor that is offline keeps enforcing until it comes back and syncs. To check one online sensor without waiting, run `limacharlie task send --sid <sid> --task get_debug_data --oid <oid>` and read the same fields in its `DEBUG_DATA_REP` event.
4. **Only then remove anything.** Delete or disable the old policies and rules, unsubscribe, or remove the event collection rule once every sensor you care about reports mode `0`. Keep the `off` policy in place while sensors that have not synced yet may still come back.

`permissive` is a softer step back: nothing is blocked, but every would-be denial is still reported. Use `off` when you want Network Control to stop judging altogether.

## Cloud VM metadata service

**A default-deny outbound policy on a cloud VM must allow its metadata service, or the VM can stop accepting new logins.** The metadata service is a link-local address that every major cloud serves from the VM's own network. It provides ssh key lookup on some images, the guest agent, instance identity tokens, and on AWS and Azure the credentials and health probes the platform relies on. On a Google Cloud VM under default-deny, new ssh logins failed within minutes of enforcing, while sessions that were already open stayed up.

Network Control does not exempt it, by design: what a host may reach is the policy's. Nothing is inserted for you either. Add the rules for the cloud the VM runs on, with an `order` ahead of everything else.

The records below are the same ones the console writes. Where your console version has it, the **Rules** tab under **Sensors > Endpoint Control > Network** has an **Add cloud metadata rules** picker: choose the cloud and it saves that cloud's records as ordinary rules, placed ahead of your existing rules when the order numbers leave room, which you can then edit or delete. Otherwise save the records below yourself. The records use the rule ids shown under each example, so you can write the same ones in infrastructure as code. Confirm them on one VM of each image before you roll them out widely, because a cloud can add addresses and guest agents, OS login and cloud monitoring agents can need other destinations as well. All are `allow` rules, given as `network_control_rule` records. The record name is the rule id.

### Google Cloud

```json
{
    "order": 10,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": ["80"],
    "remote_nets": {"cidrs": ["169.254.169.254/32"]}
}
```

Saved as `cloud-metadata-gcp`. GCE's DNS resolver answers on the same address:

```json
{
    "order": 11,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp", "udp"],
    "ports": ["53"],
    "remote_nets": {"cidrs": ["169.254.169.254/32"]}
}
```

Saved as `cloud-metadata-gcp-dns`.

### AWS

```json
{
    "order": 10,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": ["80"],
    "remote_nets": {"cidrs": ["169.254.169.254/32", "fd00:ec2::254/128"]}
}
```

Saved as `cloud-metadata-aws`. The link-local DNS alias and the time service have addresses of their own:

```json
{
    "order": 11,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp", "udp"],
    "ports": ["53"],
    "remote_nets": {"cidrs": ["169.254.169.253/32"]}
}
```

Saved as `cloud-metadata-aws-dns`. This rule covers the link-local alias `169.254.169.253` only. EC2 instances normally get the VPC resolver at the VPC network's base address plus two (for example `10.0.0.2`) from DHCP, and that is the address most hosts actually query. Also allow DNS to the resolver the instance uses: read it from `/etc/resolv.conf` or the adapter's DNS servers, and put it in a Lookup as in the [rule page example](../../../7-administration/config-hive/network-control-rule.md#default-deny-outbound-with-dns-to-the-configured-resolvers). Without it, a default-deny host can lose DNS and with it every domain rule. On an instance that uses the IPv6 endpoints of the Amazon DNS server (`fd00:ec2::253`) or of the time service (`fd00:ec2::123`), add those addresses to the DNS and time records: the records below, like the console's, cover IPv4 only.

```json
{
    "order": 12,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["udp"],
    "ports": ["123"],
    "remote_nets": {"cidrs": ["169.254.169.123/32"]}
}
```

Saved as `cloud-metadata-aws-time`.

### Azure

```json
{
    "order": 10,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": ["80"],
    "remote_nets": {"cidrs": ["169.254.169.254/32"]}
}
```

Saved as `cloud-metadata-azure`. The platform's virtual address 168.63.129.16 serves the VM agent, DNS and health:

```json
{
    "order": 11,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp"],
    "ports": ["80", "32526"],
    "remote_nets": {"cidrs": ["168.63.129.16/32"]}
}
```

Saved as `cloud-metadata-azure-wireserver`.

```json
{
    "order": 12,
    "action": "allow",
    "direction": "outbound",
    "protocols": ["tcp", "udp"],
    "ports": ["53"],
    "remote_nets": {"cidrs": ["168.63.129.16/32"]}
}
```

Saved as `cloud-metadata-azure-dns`. If the policy also has `default_inbound: deny`, Azure's health probes need an inbound allow:

```json
{
    "order": 13,
    "action": "allow",
    "direction": "inbound",
    "remote_nets": {"cidrs": ["168.63.129.16/32"]}
}
```

Saved as `cloud-metadata-azure-health-probes`.

On Google Cloud and Azure, also check the DNS servers the VM is really configured with (`/etc/resolv.conf` or the adapter's DNS servers) and allow those if they differ from the addresses above.

To limit the records to the policies of one cloud, add a `policies` list. Leaving it out applies a record to every policy in the organization, on-premises hosts included. The records for `169.254.0.0/16` addresses only allow a link-local address, so they do little where that cloud is absent. The others do not: `168.63.129.16` is a public address and `fd00:ec2::254` a unique-local one. **Always limit the Azure records with `policies` to the policies that cover Azure VMs**, above all the inbound `cloud-metadata-azure-health-probes`, which otherwise lets any inbound packet from that source address through a `default_inbound: deny` on every host. Limit the AWS records the same way. The console picker asks which policies to write the records for.

## Domain rules and their limits

A `remote_domains` rule allows or denies a name. The sensor has no way to see the name in a connection, so it learns which addresses a name resolved to by reading the DNS answers the host receives, before the application sees them. Address, port, application and user rules are not affected by anything in this section.

1. **A host that resolves names through itself learns no domains.** The sensor learns only from queries to, and answers from, the host's configured resolvers, over the network, to a query the host sent. Queries to any other DNS server count for nothing; they are only counted (`N_DNS_UNTRUSTED`). A Windows domain controller resolving through its own DNS service, a Mac whose resolver is a local stub (`127.0.0.1`, a VPN client's local proxy), and a Linux host whose local stub does not hold a privileged port 53 have no resolver the sensor may learn from. Their domain rules match nothing, and the status says `NO_RESOLVERS`. A host whose resolver is on the network learns normally, and so does a Linux host on systemd-resolved. An application that asks its own DNS server, or uses DNS over HTTPS, gets no domain allows. On Windows, the configured resolvers are the DNS servers of the network adapters that are up. A server that only a Name Resolution Policy Table (NRPT) rule names, as DirectAccess and a VPN's name rules do, is not one of them unless an adapter lists it too. Names resolved through it are not learned, and no status bit says so. On Linux, only lookups made in the host's own network namespace are learned. A container or pod with a network namespace of its own teaches nothing, so a domain rule matches its traffic only for the names the host itself has resolved, and no status bit says so.
2. **A domain rule is a rule on the addresses the domain resolved to.** Once the host resolves a name, that address stands for the domain on the whole host, for every program, for the record's TTL but at least 5 minutes and at most 24 hours. Where many sites share addresses (a CDN, a cloud load balancer, virtual hosting), allowing one domain lets the host reach every other site on the same address, and denying one blocks its neighbours too. Naming an application in the rule narrows which programs it applies to, not which sites. Only an address range (`remote_nets`) narrows the sites.
3. **A flood of DNS queries is paid for by the flooder, as far as the sensor can tell who sent a query.** The sensor remembers each query the host sent to a configured resolver until its answer arrives (up to 15 seconds), and when its table is full it makes room from whoever holds the most. The unit that pays differs by platform:
    - **Windows:** a user account, however many programs it runs. An account flooding queries loses its own, and a slow real answer to another account in the middle of it is still learned. Lookups that go through the Windows DNS Client service are sent by that service, so they all count as one account, whichever user or program asked. Only many accounts together, each holding no more than the victim, can push a query out.
    - **macOS:** a local port, because the packet filter is not told which process sent a packet. Only a full table of queries from many ports and connections can push a query out, and then the oldest goes only once it is more than 5 seconds old, else the newest.
    - **Linux:** a user account, however many programs and sockets it uses. An account is refused new queries only once the table is half full and it already holds 64, so pushing someone else's recorded query out takes hundreds of accounts flooding at once. Lookups that go through a local resolver such as systemd-resolved are sent by that resolver, so they all count as one account, whichever user or program asked. While a flood keeps the table that full, that account's new queries can be refused like any other's, and the names it was asked for are not learned until the flood ends.

    A lost query's answer teaches nothing, so a default-deny host may refuse that domain's next connection until the application resolves it again. Each loss is counted (`N_QUERIES_EVICTED`) and raises `QUERIES_EVICTED` for a minute.

**A domain `deny` rule is best effort.** On any host in the cases above (a Mac with a local stub or a VPN client, a Windows domain controller resolving through itself, a Windows name resolved through a server only an NRPT rule names, a Linux host without a privileged stub, a Linux container or pod with a network namespace of its own, kernel 5.8, an application using DNS over HTTPS or its own resolver, an answer not yet seen, or an address whose learned entry has expired) a domain rule matches nothing, so a `deny` lets the traffic through. The status only says `NO_RESOLVERS` or `NO_DOMAINS`. Domain **allows** fail the other way: under a deny default they simply do not match and the traffic is blocked. Use `remote_nets` for anything that must be blocked, and check `NO_RESOLVERS` and `NO_DOMAINS` on the hosts that rely on domain rules.

Practical guidance:

- Under default-deny outbound, allow DNS only to your configured resolvers. A program with a hard-coded `8.8.8.8` is then blocked, which is what you want, because it would get no domain allows anyway.
- Block DNS over TLS (TCP 853) and the public DNS over HTTPS resolvers you care about with a deny rule, or a Lookup of them. The sensor cannot read an encrypted answer.
- When a policy that has domain rules first arrives, or its domain rules change, the sensor flushes the host's resolver caches once, so names already cached are resolved again and learned. It does this for systemd-resolved and nscd on Linux, for `dscacheutil` and mDNSResponder on macOS and for the DNS client cache on Windows. If the flush fails the status says `RESOLVER_NOT_FLUSHED`. Caches inside applications, such as browsers and the JVM, are not reached.
- A domain rule is outbound only.

## Reading would-be denials

Denials and would-be denials are events, up to the rate limit described under [Events](#events). The [EDR events reference](../../../8-reference/edr-events.md#network_control_denied) lists the fields. To list and count what a policy would block, write a D&R rule that reports it:

```yaml
detect:
  event: NETWORK_CONTROL_DENIED
  op: is
  path: event/NETWORK_CONTROL_IS_ENFORCED
  value: 0
respond:
  - action: report
    name: network-control-would-deny
```

Group the detections by `DESTINATION/IP_ADDRESS`, `DESTINATION/PORT` and `FILE_PATH`. A destination that appears on many machines is a candidate for an allow rule. One seen on a single machine is usually a one-off. To alert on blocks instead, match `1` and change the report name.

`NETWORK_CONTROL_MATCHED_RULE_ID` names the rule that caused each event, or `default` when a policy default did. `NETWORK_CONTROL_REASON` says why: a rule, a default, or a monitor.

## Events

| Event | When |
| --- | --- |
| `NETWORK_CONTROL_DENIED` | A new flow was denied by a rule or a default, or would have been (`NETWORK_CONTROL_IS_ENFORCED` is `0`), or a `monitor` rule or default reported it. |
| `NETWORK_CONTROL_DENIED_SUMMARY` | Repeats of the same denial. The first occurrence of a process, rule, destination and port is reported as `NETWORK_CONTROL_DENIED`. The repeats over the next five minutes are folded into one summary with `NETWORK_CONTROL_COUNT`, `NETWORK_CONTROL_FIRST_TS` and `NETWORK_CONTROL_LAST_TS`. |
| `NETWORK_CONTROL_RESIDENT` | A connection that was already open when an `enforcing` policy arrived is one the policy would deny. Only reported. |

A summary has its own name, so a rule written against `NETWORK_CONTROL_DENIED` does not fire again for repeats it already knows about.

Reporting is rate limited. The enforcement point reports at most 8 denials a second for each rule, and 8 a second for each direction's default. The rest are not events. They are only counted, in `NETWORK_CONTROL_ENFORCED` as `NETWORK_CONTROL_N_SUPPRESSED`, and `NETWORK_CONTROL_N_LOST` counts the reports dropped because the point's queue was full. All the would-be denials of a default share its allowance, whatever their destinations. On a busy host, a soak with a `monitor` default or a permissive default-deny therefore does not list every destination at once: let it run until no new destination appears, and read those two counters.

See the [EDR events reference](../../../8-reference/edr-events.md#network_control_denied) for the fields, and the reasons table.

The events are sent only once a policy with a mode other than `off` is installed. A new sensor installs nothing and sends none.

## Status and degraded bits

Every sensor sync carries two sequences. They use the same field names on purpose, so a disagreement shows up as two values of one field.

- **`NETWORK_CONTROL_STATUS`** says what the sensor holds: the policy's generation, mode, rule count, label, age, and any refusal.
- **`NETWORK_CONTROL_ENFORCED`** says what the enforcement point holds and reports. It is absent when the point does not answer, which is itself a finding.

Fields in the status:

| Field | Meaning |
| --- | --- |
| `NETWORK_CONTROL_GENERATION` | The policy's generation. It is the Unix time the cloud signed it, so it changes on every re-sign. |
| `NETWORK_CONTROL_MODE` | The mode in force now: `0` off, `1` permissive, `2` permissive_sync, `3` enforcing. A demoted policy reports `1`, not what you set. |
| `NETWORK_CONTROL_N_RULES` | Rules in the installed policy. |
| `NETWORK_CONTROL_N_MONITOR_RULES` | How many of them are `monitor` rules. |
| `NETWORK_CONTROL_POLICY_LABEL` | The policy's record name. |
| `NETWORK_CONTROL_POLICY_AGE_SEC` | Seconds since the policy was signed. |
| `NETWORK_CONTROL_N_RESIDENT` | Open flows the policy would deny. |
| `NETWORK_CONTROL_DEGRADED` | A bit field, below. |
| `NETWORK_CONTROL_REFUSED` | Present while the last policy was declined: the declined generation, a reason code and the time. See [the refusal codes](#managed-alerts). |

The enforcement point also reports counters: flows judged, denied and would-denied, pends and pend timeouts, denials lost and suppressed, DNS answers learned, stamps held, queries evicted, DNS exchanges with a server outside the trusted resolvers, and the resolvers it trusts and can learn from. `N_DNS_UNTRUSTED` counts, on every platform, the DNS exchanges the host had with a port 53 server that is not one of its configured resolvers: once per query, or, when the query was not seen, once per answer. It is not an error, and nothing from those servers is learned.

### Degraded bits

`NETWORK_CONTROL_STATUS/NETWORK_CONTROL_DEGRADED` is the sensor's view. Zero is healthy.

| Value | Name | Meaning and what to do |
| --- | --- | --- |
| `0x1` | `NO_POLICY` | No policy installed. Expected on a sensor no policy matches. Otherwise check the policy's `platforms` and `tags`, that it is enabled, and that the sensor has synced. |
| `0x2` | `POLICY_STALE` | The policy passed its `max_age_sec` and the sensor demoted it to permissive. The sensor asks the cloud to re-sign from half the age. A host that is offline cannot be answered, so bring it online. |
| `0x4` | `NOT_ENFORCED` | The enforcement point does not answer or holds no policy. Look at the point's own bits below. Restarting the sensor repeats the install. |
| `0x8` | `ENFORCED_SKEW` | The point holds a different generation than the sensor. It resolves after a sync. If it persists, restart the sensor. |
| `0x10` | `LEASE_LAPSED` | The lease lapsed and the point demoted itself to permissive. Usually the sensor stopped renewing. Check that the sensor is running. |
| `0x20` | `POLICY_REFUSED` | The sensor declined the last policy. See `NETWORK_CONTROL_REFUSED` for the reason and [the refusal codes](#managed-alerts). |
| `0x40` | `UNSUPPORTED` | This host cannot enforce Network Control (for example, a Linux kernel earlier than 5.8, where the programs do not load). Nothing is applied. See [Platform support](#platform-support). |
| `0x80` | `NO_IDENTITY` | Application and user rules are unavailable on this point, so rules that name `apps` or `users` never match. |
| `0x100` | `NO_DOMAINS` | The point cannot learn DNS, so domain rules never match. On Linux this includes kernel 5.8, which lacks the socket-release hook domain learning needs (kernel 5.9 or later). See [Platform support](#platform-support). |
| `0x200` | `UNKNOWN_TIME_ZONE` | A schedule names a zone the host does not know. The sensor reads it as UTC. Install the zone data, or use a zone the host knows. |
| `0x400` | `POINT_DEGRADED` | The enforcement point reports a problem of its own. Read `NETWORK_CONTROL_ENFORCED/NETWORK_CONTROL_DEGRADED` below. |
| `0x800` | `CLASSIFY_INCOMPLETE` | The sensor could not identify every running program for application and user rules. Rules that name `apps` or `users` may not match some programs. |
| `0x1000` | `RESIDENT_INCOMPLETE` | The check of open flows did not finish. Some resident flows may be missing from the reports. |
| `0x4000` | `RESOLVER_NOT_FLUSHED` | The last resolver cache flush failed. Names the host had already cached may not be learned until they expire. |
| `0x8000` | `TABLE_REFUSED` | The enforcement point refused the compiled policy whole, and the sensor will not send it again for that generation. Change the policy so it compiles to a new generation, or restart the sensor. |
| `0x10000` | `NO_RESOLVERS` | The policy has domain rules and no trusted resolver the sensor can learn from. Domain rules match nothing. See [Domain rules and their limits](#domain-rules-and-their-limits). |

`NETWORK_CONTROL_ENFORCED/NETWORK_CONTROL_DEGRADED` is the enforcement point's own view:

| Value | Name | Meaning and what to do |
| --- | --- | --- |
| `0x1` | `NO_TABLE` | No compiled policy is installed in the point. |
| `0x2` | `LEASE_LAPSED` | Enforcing was pushed and the lease lapsed. The point is permissive by demotion. |
| `0x4` | `UNSUPPORTED` | The point cannot enforce here. Nothing is applied. |
| `0x8` | `NO_IDENTITY` | Application and user scoping is unavailable. |
| `0x10` | `NO_DOMAINS` | DNS learning is unavailable (on Linux: a kernel before 5.9). |
| `0x20` | `TABLE_REFUSED` | The last upload was refused whole. |
| `0x40` | `STAMPS_FULL` | The point ran out of room for program identities. Programs that could not be stamped are judged as unidentified. |
| `0x80` | `NO_ICMP` | macOS: the point judges ICMP from sockets (ping, raw sockets) but not what the kernel answers by itself, such as an echo reply. An inbound ICMP deny does not stop those answers. |
| `0x100` | `NO_STATE` | A policy is installed but its state has not arrived yet. The point treats every rule as active and its mode as permissive until it does. |
| `0x200` | `HARD_PERMIT` | Windows only. A Windows Filtering Platform filter at or above Network Control's can lift its denies, so a deny may not hold. Review what else filters traffic on the host. |
| `0x400` | `OWNERS_UNKNOWN` | Linux only. Sockets bound before the policy are not all identified yet, so inbound traffic to them is judged without an owner. It clears when the first sweep completes. If a sweep cannot finish (a sensor running outside the host's process namespace, a network namespace it cannot enter), it stays set. |
| `0x800` | `DETACHED` | Linux only. One of the point's eBPF programs is no longer attached. Its flows are not judged. Restart the sensor. |
| `0x1000` | `NO_RESOLVERS` | The policy has domain rules and the point holds no resolver it can learn from. |
| `0x2000` | `QUERIES_EVICTED` | A pending DNS query was lost for room in the last minute. Its answer was not learned. |

A sensor with the collector off still reports a status: mode off, `NO_POLICY`.

## Managed alerts

Network Control can install managed D&R rules that report detections for two operational events. Both are **off by default**. To enable them, open the Application Control extension's **Configuration** view in the console, turn on the options you want, and save. They are the same configuration as the [Application Control alerts](app-control.md#managed-alerts) and take effect the same way.

| Configuration option | Trigger | Detection name | Suppression |
| --- | --- | --- | --- |
| `alert_network_control_policy_refused` | A `SYNC` contains `NETWORK_CONTROL_STATUS/NETWORK_CONTROL_REFUSED`: the sensor declined a policy. | `network-control-policy-refused` | Once per sensor and refused generation for 30 days. |
| `alert_network_control_enforced_denies` | `NETWORK_CONTROL_DENIED` with `NETWORK_CONTROL_IS_ENFORCED` equal to `1`: a flow was actually blocked. | `network-control-enforced-deny` | Once per sensor, rule, destination address and port per 24 hours. |

Would-be denials, monitor reports, summaries and resident flows never fire the enforced-deny alert. The detections have priority `3`. The original event is in `detect`, and the metadata is in `detect_mtd`:

| Detection | Metadata keys |
| --- | --- |
| `network-control-policy-refused` | `refused_generation`, `reason_code`, `reason`, `detail`, `refused_at`. |
| `network-control-enforced-deny` | `matched_rule_id`, `direction`, `destination_ip`, `destination_port`, `domain_name`, `file_path`, `policy_label`, `generation`. |

The refusal reasons are:

| `reason_code` | `reason` | What the sensor does |
| --- | --- | --- |
| `1` | invalid policy | The policy is acknowledged and not retried. Fix the policy. |
| `2` | unknown signing key | Retried on the next sync. |
| `3` | foreign sensor or organization | Acknowledged. |
| `4` | policy rolled back | A generation older than the one held. Acknowledged. |
| `5` | host clock skew | Retried. Fix the host's clock. |
| `6` | policy refused | Acknowledged. The sensor cannot apply the policy. |
| `7` | generation not newer | Never reported. The sensor already holds that generation, acknowledges it as applied and records no refusal. |

A refusal report describes the refused generation, which can differ from the policy the sensor still holds. The sensor reports the generation, the reason code and the time, with no detail text, so `detail` is empty.

## Managing from the CLI

From version 5.20.0, `limacharlie network-control policy` and `limacharlie network-control rule` manage the two hives, with the verbs `list`, `get`, `set`, `enable`, `disable`, `delete` and `tag`. `delete` needs `--confirm`, and `tag` takes `add`, `rm` or `set`.

```bash
# List the policies and rules.
limacharlie network-control policy list
limacharlie network-control rule list

# Validate, then create or update a rule.
limacharlie hive validate \
  --hive-name network_control_rule \
  --key cloud-metadata-gcp \
  --input-file rule.json

limacharlie network-control rule set \
  --key cloud-metadata-gcp \
  --input-file rule.json \
  --enabled
```

The generic `limacharlie hive` commands work too, with `--hive-name network_control_policy` and `--hive-name network_control_rule`, and are the ones to use with an older CLI. Validating a record without saving it is a `limacharlie hive validate` command.

Examples of both record types, and the same records written for infrastructure as code, are on the [policy](../../../7-administration/config-hive/network-control-policy.md#examples) and [rule](../../../7-administration/config-hive/network-control-rule.md#examples) pages. Git Sync and `limacharlie sync` do not carry these two hives yet.

## Permissions

| Permission | Allows |
| --- | --- |
| `app_control.get` | Read Network Control policies and rules. |
| `sensor.task` and either `live_stream.ctrl` or `output.set` | Check live status in addition to reading policies. The Network Control picker requires `sensor.list`. The sensor's Overview requires `sensor.get`. |
| `app_control.set` | Create, edit and delete policies and rules, and their metadata. |
| `lookup.get` or `lookup.get.<name>` | Save a rule that references that Lookup. |

Network Control reuses the Application Control permissions. By default, Owner, Administrator and Operator have `app_control.get` and `app_control.set` and can run live checks. Viewer can read the saved configuration but cannot run live checks.

## Limits

Per policy, after the rules that apply to it are joined:

| Limit | Value |
| --- | --- |
| Rules | 1,024 |
| Distinct address lists | 4,096, with at most 200,000 CIDRs in total |
| Distinct domain lists | 64, with at most 10,000 domains in total |
| Distinct application lists | 64, each with at most 1,024 selectors |
| Distinct user lists | 64, each with at most 1,024 entries |
| Distinct schedules | 64, each with at most 64 windows |
| Port entries in one rule | 256 |
| Compiled policy size | 8 MiB at the sensor |

A rule's address list, domain list, application list, user list and schedule each count once per distinct content within a policy. Two rules that name the same list share it, so write a shared list once as a Lookup.

Other limits:

- A policy record name is at most 128 bytes, and a rule id at most 64 bytes.
- A policy record holds at most 64 KiB, and a rule record at most 256 KiB.
- A rule cannot use an ACL-scoped Lookup. A Lookup that carries any `acl:` scope tag is never copied into a Network Control policy. A rule that names one stops that policy from updating, its sensors keep their current policy, and an organization error names the rule and the Lookup. See [Lookups in rules](../../../7-administration/config-hive/network-control-rule.md#lookups-in-rules).
- An organization's enabled rules may reference at most 64 distinct Lookups. Past that, Network Control stops rendering policies for the organization and sensors keep what they hold.
- A policy that goes over a limit is not pushed, an organization error says which, and sensors keep their current policy, so a new urgent deny never arrives. Other policies still render. Watch the organization errors after you change rules.
- An invalid enabled record voids Network Control for the whole organization, so sensors keep what they hold. Application Control is not affected, and the reverse holds too.

Capacities on each host, whatever the policy:

- Addresses learned for domain rules: 65,536. Past that, the least recently used address is forgotten.
- Domain entries one learned address can stand for: 4. Past that, the oldest is forgotten.
- DNS queries waiting for an answer: 4,096 on Windows, and 65,536 on macOS and Linux.
- Configured DNS resolvers the sensor learns from: 16. A host configured with more learns from the first 16 only.
- Flows held while a program is identified: 256 on Windows and 1,024 on macOS. Past that, a new flow is decided at once as an unidentified program.
- Distinct denials whose repeats are being folded into summaries: 256 at a time. Past that, each further denial is reported as its own `NETWORK_CONTROL_DENIED` event.

## See Also

- [Network Control policies](../../../7-administration/config-hive/network-control-policy.md)
- [Network Control rules](../../../7-administration/config-hive/network-control-rule.md)
- [Application Control](app-control.md)
- [Lookups](../../../7-administration/config-hive/lookups.md)
- [Sensor tags](../../../2-sensors-deployment/sensor-tags.md)
- [Config Hive overview](../../../7-administration/config-hive/index.md)
- [EDR events reference](../../../8-reference/edr-events.md#network_control_denied)
