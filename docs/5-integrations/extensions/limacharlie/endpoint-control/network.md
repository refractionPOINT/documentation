# Network

This page is about the `network` area of a [policy](policies.md): what it covers on each platform, what a cloud machine needs, how domains work, and how to read the sensor's status. How to write what is allowed and blocked is in [Rules](rules.md#the-network-part).

## Before you start

- The sensor needs endpoint agent **5.6.0** or later. Windows also needs kernel driver **5.6.0** or later, which is released separately from the agent.
- The three `NETWORK_CONTROL_*` events must be collected, or you see nothing. See the next part.
- If a rule names a Lookup, the extension must be able to read it. See [below](#let-the-extension-read-lookups).

### Collect the events

The events are `NETWORK_CONTROL_DENIED`, `NETWORK_CONTROL_DENIED_SUMMARY` and `NETWORK_CONTROL_RESIDENT`. They are in the default lists of the [Exfil extension](../exfil.md) for Windows, macOS and Linux. An organization that subscribed to Exfil before they were added keeps its old lists. Look under **Sensors > Event Collection** in the console, or in the `ext-exfil` record of the `extension_config` hive. If they are missing, add a rule like this one to the `ext-exfil` configuration, and keep the rules that are there:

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

A sensor sends these events only while it has a network policy whose mode isn't `off`.

### Let the extension read Lookups

The extension reads the Lookups in your rules with its own key, which needs `lookup.get`. An old subscription may have a key without it. Then the policies that use a Lookup aren't updated, and an organization error says that the Lookup couldn't be read. Give the extension a new key with its current permissions:

```bash
limacharlie extension rekey --name ext-app-control
```

This changes no policy or rule, and you can safely do it twice. You need the `billing.ctrl` and `user.ctrl` [permissions](../../../../8-reference/permissions.md). Don't unsubscribe and subscribe again instead: that can delete data the extension keeps for you.

## Traffic that is always allowed

Before any rule, the sensor allows:

- its own traffic;
- loopback, and a machine that talks to one of its own addresses;
- DHCP for IPv4 and IPv6;
- IPv6 neighbour discovery and router messages.

Endpoint Control judges TCP, UDP and ICMP. **Every other protocol, such as GRE, IPsec (ESP) or SCTP, always passes** and isn't reported. Use your network firewall for those.

Nothing else is allowed by itself. Your DNS servers and a cloud's [metadata service](#cloud-vm-metadata-service) need rules.

To allow means that Endpoint Control has no objection. Windows Firewall, [network isolation](../../../../8-reference/endpoint-commands.md#segregate_network) or another product can still block the connection.

## Connections that are already open

A connection is judged when it starts. A new policy or rule never cuts one that is open.

When an `enforcing` policy arrives, the sensor lists the open TCP connections and reports those it would block, as `NETWORK_CONTROL_RESIDENT` events. It does this again after each change to the policy or its rules. The check knows no domains, so a connection that only a domain rule allows is reported too. UDP is not checked.

## Try a default before you enforce it

To find out what `outbound: block` would break, use `report` first:

```yaml
priority: 20
tags: [server-trial]
network:
  mode: enforcing
  inbound: allow
  outbound: report
```

`block` entries in your rules already block. Everything that `outbound: block` would stop passes, and is reported with the rule id `default`. Add rules for what belongs there, and change `report` to `block` when it is quiet.

To try one new block, write it in a `report` list first:

```yaml
apps: any
network:
  report:
    - protocols: [tcp]
      ports: [445]
```

It reports every matching connection and decides nothing. When you know what depends on it, move the entry to a `block` list, with an [exception](rules.md#exceptions-to-a-block) for what must stay.

## Read what would be blocked

| Event | Meaning |
| --- | --- |
| `NETWORK_CONTROL_DENIED` | A new connection was blocked (`NETWORK_CONTROL_IS_ENFORCED` is `1`), or would have been, or matched a `report` (`0`). |
| `NETWORK_CONTROL_DENIED_SUMMARY` | The same again, counted over five minutes. |
| `NETWORK_CONTROL_RESIDENT` | A connection that was open when an enforcing policy arrived, and that the policy would block. |

```yaml
detect:
  event: NETWORK_CONTROL_DENIED
  op: is
  path: event/NETWORK_CONTROL_IS_ENFORCED
  value: 0
respond:
  - action: report
    name: connection-would-be-blocked
```

Group the detections by `DESTINATION/IP_ADDRESS`, `DESTINATION/PORT` and `FILE_PATH`. `NETWORK_CONTROL_MATCHED_RULE_ID` names the rule, or `default` for the policy's own default. The [EDR events reference](../../../../8-reference/edr-events.md#network_control_denied) has all fields and reasons.

A sensor reports at most 8 connections a second for each rule, and 8 a second for the default of each direction. On a busy machine, a trial therefore doesn't show every destination at once. Let it run until nothing new appears. The sensor counts what it left out in `NETWORK_CONTROL_N_SUPPRESSED` and `NETWORK_CONTROL_N_LOST`.

## Platform support

| Platform | Support |
| --- | --- |
| Windows | With kernel driver 5.6.0 or later. A machine with an older driver reports `UNSUPPORTED` and applies nothing. |
| macOS | With the sensor's system extension and network content filter both approved. |
| Linux | Kernel 5.8 or later, and the RHEL 8 kernel `4.18.0-553`. Domains need kernel 5.9 or later, or that RHEL 8 kernel. An older kernel reports `UNSUPPORTED` and applies nothing. |

A sensor tagged `lc:response` or [`lc:sleeper`](../../../../2-sensors-deployment/sensor-tags.md#lcsleeper) applies no network policy. One tagged `lc:epp` does.

### On Windows

- It runs wherever the sensor's driver runs, back to Windows 7 SP1 and Windows Server 2008 R2 SP1. Those two identify each new process more slowly.

### On macOS

- Until the system extension and the content filter are approved, nothing is judged. Approve both on all Macs with the [MDM configuration profile](../../../../2-sensors-deployment/endpoint-agent/macos/mdm-profiles.md).
- The system itself answers a ping, and the sensor doesn't see that answer. Blocking inbound ICMP doesn't stop a Mac from answering. The status says `NO_ICMP`.
- macOS accepts connections for services such as Remote Login (`sshd`) by itself, before the service runs. A rule that names the service doesn't match. Use an `any` rule with the port.
- A blocked inbound connection is opened and then reset, so a port scan can show the port as open.

### On Linux

- **Containers and pods are covered.** A policy on a container host also judges the connections of its containers. Allow what they need before you block by default: cluster DNS, the API server, the image registry. Use addresses for that, because a container with its own network teaches the sensor no domains.
- Support depends on whether the sensor's eBPF programs load, and not on the version number. The status tells you. It has been exercised on Rocky Linux 8, Ubuntu 20.04, 22.04 and 24.04, Debian 12 and Fedora 45.
- Of ICMP, only requests such as ping are judged. A rule that names apps or users never matches ICMP.
- A service that is started by its first connection has no socket yet when that connection is judged. Add `ports` to an inbound rule for such a service, and use `apps: any`.

### Programs the sensor does not know yet

A rule that names apps or users only works once the sensor knows the process.

| Platform | A connection of a process that isn't known yet |
| --- | --- |
| Windows | TCP waits for up to 1.5 seconds. UDP and ICMP are decided at once, as an unknown program. |
| macOS | Waits for up to 1.5 seconds, in an enforcing policy. |
| Linux | Is decided at once, as an unknown program. Only an app named by its exact `path` is known from the first connection. |

Rules that name apps or users don't match an unknown program. So a block for that app misses the connection, and under `outbound: block` an allow for it misses too. The event then has the reason `PENDING_CLASS`. On Linux, name apps by their exact path when the first connection matters.

## What fails open and what fails closed

Endpoint Control is a host firewall, and someone with full control of the machine can stop it. Know this table before you rely on a block.

| What happens | Result | Status |
| --- | --- | --- |
| Windows, macOS: the sensor stops | Goes on blocking for up to 10 minutes, then only reports. A restart or an update doesn't open the machine. | `LEASE_LAPSED` |
| Linux: the sensor stops, restarts or is updated | **Open** until the sensor runs again and has applied its policy. | None while it is down |
| The sensor is offline for longer than `max_age_sec` | **Open**: it only reports. | `POLICY_STALE` |
| The kernel or platform isn't supported | **Open** | `UNSUPPORTED` |
| Linux: one of the sensor's eBPF programs is gone | **Open** for what that program judges. | `DETACHED` |
| Windows: another product's filter lifts the block | **Open** for those connections. | `HARD_PERMIT` |
| The sensor can't name the program or user | **Open** for blocks that name apps or users, **closed** for allows that do. | `NO_IDENTITY`, `CLASSIFY_INCOMPLETE` |
| The sensor learns no domains | **Open** for blocks on a domain, **closed** for allows on one. | `NO_DOMAINS`, `NO_RESOLVERS` |
| A policy can't be delivered, or the sensor refuses it | The sensor keeps the policy it has. A new block doesn't arrive. | An organization error, or `POLICY_REFUSED` |
| `outbound: block` without any allow | **Closed.** The machine can't even resolve names. | |

After you change a rule, look at the organization errors. Nothing else tells you that machines stayed on the old policy.

## Cloud VM metadata service

**A machine in a cloud under `outbound: block` needs its metadata service.** That service is an address inside the cloud's own network. It gives the machine its identity, its DNS, its time, and on some images the SSH keys of people who log in. On a Google Cloud machine without it, new SSH logins stopped working within minutes.

Save the rules for your cloud, and name the policies that cover its machines in `policies`. In the examples that is `cloud-servers`. Try them on one machine of each image first, because agents and images can need more than this.

!!! warning "Always name the policies for Azure and AWS"
    `168.63.129.16` is a public address. Without `policies`, the Azure rules open it on every machine you have, and the health probe rule lets it connect to them.

### Google Cloud

```yaml
hives:
  endpoint_control_rule:
    cloud-metadata-gcp:
      data:
        apps: any
        network:
          allow:
            - remote: [169.254.169.254]
              protocols: [tcp]
              ports: [80]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
    cloud-metadata-gcp-dns:
      data:
        apps: any
        network:
          allow:
            - remote: [169.254.169.254]
              protocols: [tcp, udp]
              ports: [53]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
```

### AWS

```yaml
hives:
  endpoint_control_rule:
    cloud-metadata-aws:
      data:
        apps: any
        network:
          allow:
            - remote: [169.254.169.254, 'fd00:ec2::254']
              protocols: [tcp]
              ports: [80]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
    cloud-metadata-aws-dns:
      data:
        apps: any
        network:
          allow:
            - remote: [169.254.169.253]
              protocols: [tcp, udp]
              ports: [53]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
    cloud-metadata-aws-time:
      data:
        apps: any
        network:
          allow:
            - remote: [169.254.169.123]
              protocols: [udp]
              ports: [123]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
```

Most EC2 machines ask another resolver: the base address of the VPC network plus two, such as `10.0.0.2`. [Allow that one too](rules.md#dns-to-your-own-resolvers). If your machines use the IPv6 addresses for DNS (`fd00:ec2::253`) or time (`fd00:ec2::123`), add them.

### Azure

```yaml
hives:
  endpoint_control_rule:
    cloud-metadata-azure:
      data:
        apps: any
        network:
          allow:
            - remote: [169.254.169.254]
              protocols: [tcp]
              ports: [80]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
    cloud-metadata-azure-wireserver:
      data:
        apps: any
        network:
          allow:
            - remote: [168.63.129.16]
              protocols: [tcp]
              ports: [80, 32526]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
    cloud-metadata-azure-dns:
      data:
        apps: any
        network:
          allow:
            - remote: [168.63.129.16]
              protocols: [tcp, udp]
              ports: [53]
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
```

With `inbound: block`, Azure's load balancers also need this one for their health probes:

```yaml
hives:
  endpoint_control_rule:
    cloud-metadata-azure-health-probes:
      data:
        apps: any
        network:
          allow:
            - remote: [168.63.129.16]
              direction: inbound
        policies: [cloud-servers]
      usr_mtd: {enabled: true}
```

In every cloud, check which DNS servers the machine really uses (`/etc/resolv.conf`, or the network settings), and allow those.

## Domain rules and their limits

A connection has an address, and no name. The sensor learns which addresses belong to a name by reading the DNS answers that the machine gets. Everything in this part follows from that. Rules with addresses, ports, apps or users aren't affected.

!!! warning "Don't rely on a domain to block something"
    When the sensor hasn't learned a name, a rule with that domain matches nothing. A block then lets the connection through. Under `outbound: block` it is the other way around: an allow doesn't match, and the connection is blocked. Use addresses for what must be blocked.

**The sensor learns only from the machine's own resolvers.** Those are the DNS servers in its network settings. It learns nothing:

- from an app that uses DNS over HTTPS, DNS over TLS or its own DNS server;
- on a machine that is its own resolver, such as a Windows domain controller, or a Mac with a VPN client's local proxy. Linux with systemd-resolved does work;
- for Windows names that a Name Resolution Policy Table rule sends to another server, as some VPNs do;
- from a Linux container or pod with its own network;
- on Linux kernel 5.8.

The status says `NO_RESOLVERS` or `NO_DOMAINS` when the machine as a whole can't learn. It says nothing in the other cases.

**A domain stands for its addresses, for the whole machine.** Once a name is looked up, its addresses count as that domain for every program, for the lifetime of the DNS answer, with a minimum of 5 minutes and a maximum of 24 hours. Many sites share the same addresses at a CDN or a cloud. Allow one of them, and the machine can reach the others there. Block one, and the others are blocked too.

**Write the name that the app asks for.** When `www.example.com` is an alias of `d1.cdn.example.net`, a rule for `www.example.com` works and one for `*.cdn.example.net` doesn't.

What to do:

- Under `outbound: block`, allow DNS only to your own resolvers. Then an app with its own DNS server gets nowhere.
- Block DNS over TLS (TCP port 853) and the public DNS over HTTPS servers you know of.
- When a policy with new domains arrives, the sensor empties the system's DNS cache once, so that names are looked up again. Browsers and other apps keep caches of their own. Restart them.

A flood of DNS queries can push out a query before its answer comes, and then that name isn't learned until it is asked again. The sensor makes the sender of the flood pay first: a user account on Windows and Linux, a local port on macOS. The status says `QUERIES_EVICTED` for a minute.

## Status and degraded bits

Each sync has two blocks with the same field names, so that you can compare them:

- `NETWORK_CONTROL_STATUS`: what the sensor has.
- `NETWORK_CONTROL_ENFORCED`: what the part that blocks has. That is the Windows driver, the macOS network extension, or the Linux eBPF programs. This page calls it the enforcement point. If it doesn't answer, the block is missing.

| Field | Meaning |
| --- | --- |
| `NETWORK_CONTROL_MODE` | The mode that counts now: `0` off, `1` audit, `3` enforcing. A sensor that fell back to reporting says `1`, whatever you set. |
| `NETWORK_CONTROL_POLICY_LABEL` | The policy. |
| `NETWORK_CONTROL_GENERATION` | When the cloud signed it, in Unix time. |
| `NETWORK_CONTROL_POLICY_AGE_SEC` | Seconds since then. |
| `NETWORK_CONTROL_N_RULES` | The rules the sensor has. One of your rules can be [several of these](#limits). |
| `NETWORK_CONTROL_N_MONITOR_RULES` | How many of them only report. |
| `NETWORK_CONTROL_N_RESIDENT` | Open connections that the policy would block. |
| `NETWORK_CONTROL_DEGRADED` | What is wrong, as bits. See below. |
| `NETWORK_CONTROL_REFUSED` | There while the sensor refuses the last policy, with a reason. See [the refusal codes](alerts.md#refused-network-policies). |

### Degraded bits

In `NETWORK_CONTROL_STATUS/NETWORK_CONTROL_DEGRADED`, 0 means that nothing is wrong:

| Value | Name | Meaning and what to do |
| --- | --- | --- |
| `0x1` | `NO_POLICY` | The sensor has no network policy. Normal when no policy matches it. |
| `0x2` | `POLICY_STALE` | The policy is older than its `max_age_sec`, so the sensor only reports. Bring the machine online. |
| `0x4` | `NOT_ENFORCED` | The enforcement point doesn't answer, or has no policy. Look at its own bits below. A restart of the sensor sends the policy again. |
| `0x8` | `ENFORCED_SKEW` | The enforcement point has another version of the policy. It goes away after a sync. If not, restart the sensor. |
| `0x10` | `LEASE_LAPSED` | The enforcement point lost contact with the sensor, and only reports. Check that the sensor runs. |
| `0x20` | `POLICY_REFUSED` | The sensor refused the last policy. `NETWORK_CONTROL_REFUSED` says why. |
| `0x40` | `UNSUPPORTED` | This machine can't enforce. See [Platform support](#platform-support). |
| `0x80` | `NO_IDENTITY` | Rules that name apps or users match nothing here. |
| `0x100` | `NO_DOMAINS` | Rules with domains match nothing here. |
| `0x200` | `UNKNOWN_TIME_ZONE` | A schedule names a zone that the machine doesn't know. It uses UTC. |
| `0x400` | `POINT_DEGRADED` | The enforcement point has a problem. Look at its bits below. |
| `0x800` | `CLASSIFY_INCOMPLETE` | Some running programs couldn't be identified. Rules that name apps or users may miss them. |
| `0x1000` | `RESIDENT_INCOMPLETE` | The check of open connections didn't finish. |
| `0x4000` | `RESOLVER_NOT_FLUSHED` | The DNS cache couldn't be emptied. Names in it are learned when they expire. |
| `0x8000` | `TABLE_REFUSED` | The enforcement point refused the policy. Change the policy, or restart the sensor. |
| `0x10000` | `NO_RESOLVERS` | There are rules with domains, and no resolver the sensor can learn from. See [above](#domain-rules-and-their-limits). |

In `NETWORK_CONTROL_ENFORCED/NETWORK_CONTROL_DEGRADED`:

| Value | Name | Meaning and what to do |
| --- | --- | --- |
| `0x1` | `NO_TABLE` | It has no policy. |
| `0x2` | `LEASE_LAPSED` | It lost contact with the sensor, and only reports. |
| `0x4` | `UNSUPPORTED` | It can't enforce here. |
| `0x8` | `NO_IDENTITY` | It can't tell apps and users apart. |
| `0x10` | `NO_DOMAINS` | It can't learn from DNS. |
| `0x20` | `TABLE_REFUSED` | It refused the last policy as a whole. |
| `0x40` | `STAMPS_FULL` | It has no room for more programs. The others count as unknown. |
| `0x80` | `NO_ICMP` | macOS: it doesn't see the system's own ping answers. |
| `0x100` | `NO_STATE` | The policy hasn't fully arrived. Until then it only reports. |
| `0x200` | `HARD_PERMIT` | Windows: another filter can lift its blocks. Look at what else filters traffic on the machine. |
| `0x400` | `OWNERS_UNKNOWN` | Linux: the owners of some older sockets aren't known yet. It goes away after the first check, unless the sensor can't see part of the machine. |
| `0x800` | `DETACHED` | Linux: one of the eBPF programs is gone. Restart the sensor. |
| `0x1000` | `NO_RESOLVERS` | It has no resolver to learn from. |
| `0x2000` | `QUERIES_EVICTED` | A DNS query was dropped in the last minute, and its answer not learned. |

The enforcement point also counts what it judged, blocked and dropped.

## Limits

A policy reaches the sensor as a list of sensor rules. These limits are for one policy, with all the rules that apply to it:

| What | At most |
| --- | --- |
| Sensor rules | 1,024 |
| Different address lists | 4,096, with 200,000 addresses and ranges together |
| Different domain lists | 64, with 10,000 domains together |
| Different app lists | 64 |
| Different user lists | 64 |
| Different schedules | 64 |
| The whole policy | 8 MiB |

To count the sensor rules:

- Entries in the same list of one rule that differ only in `remote` are one sensor rule. A list of fifty domains is one, with one domain list.
- A `default` is one.
- A `block` with an `except` is one or more.

A rule without `policies` counts in every policy. Two rules with the same list share it.

A policy over a limit isn't delivered. Its sensors keep the one they have, and an organization error says which limit it is. Other policies aren't affected.

On each machine, the sensor remembers 65,536 learned addresses, and learns from at most 16 DNS servers.

## See also

- [Rules](rules.md)
- [How a decision is made](decisions.md)
- [Checking a machine](check.md)
- [Alerts](alerts.md)
