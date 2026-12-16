# Port Blocking

The `net_port_deny` action closes one inbound TCP or UDP port for the whole host, whichever program serves it. A record can keep the port open to the networks it lists and closed to every other source. Use it when a flaw is reached over the network through a port the host can do without, or that only a few networks need, until the fix is installed.

It works on Linux, macOS and Windows, and each enforces it in its own way: Linux and Windows in the kernel, macOS in the sensor's system extension. It needs sensor version 5.5.0 or later on Linux and macOS, and 5.5.1 or later on Windows. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]                    # one platform per record: linux, macos or windows
action:
  type: net_port_deny
  args:
    proto: tcp                        # tcp or udp
    port: 8009                        # 1 to 65535
    direction: inbound                # the only direction
    allow_from: [10.20.0.0/16]        # optional: 0 to 32 networks that keep access
    allow_remote_access_loss: false   # optional, see below
```

- `proto`, `port` and `direction` are required. A record names one port of one protocol, and `direction` is always `inbound`.
- `allow_from` is optional. Without it, or with an empty list, the port is closed to every source. With it, a source inside one of the networks passes and every other source is dropped.
- `allow_remote_access_loss` is optional and `false` by default.

An `allow_from` entry is an IPv4 or IPv6 network written `address/prefix`: the network's own address (no host bits set) and no zone. An IPv4-mapped IPv6 network is refused: write the IPv4 network. A list may not name a network twice, or a network inside another: list only the wider one. Each of these is refused with `action_args_invalid`.

### What a record may not name

- A network wider than `/8`, IPv4 or IPv6, is refused with `allow_from_too_broad`, so that no list adds up to every source.
- A port that carries remote access needs `allow_remote_access_loss: true`, with or without `allow_from`, on every platform: TCP 22, 135, 139, 445, 3283, 3389, 5900, 5985 and 5986, and UDP 3283 and 3389. Without it the record is refused with `remote_access_loss_not_allowed`.
- On Linux and macOS, a UDP port inside the host's ephemeral port range is refused on that host with `port_in_ephemeral_range`: the system hands those ports to outbound sockets, and the rule could drop the replies to a client. A host whose range cannot be read answers `failed` with `host_read_failed`, and no rule is placed. Windows does not refuse one.

## How the sensor applies it

The rule is held in memory by the part of the sensor that judges traffic: its kernel programs on Linux, its driver on Windows, its system extension on macOS. A host where that part is not running answers `unsupported` with `net_enforcer_unavailable`. The same answer is given to a record with `allow_from` on a host whose component cannot take a list: the sensor never places a rule for every source in its stead.

On every platform, a connection established before the rule is not cut, and the connections the host itself opens to other hosts are left alone.

### Linux

The sensor attaches kernel programs (eBPF) at the root of the cgroup v2 hierarchy, so every process on the host is judged: one on `bind()` for IPv4, one for IPv6, and one on the packets a socket receives.

- **Without `allow_from`**, a new `bind()` of the port fails with "operation not permitted", and what arrives for a socket that already serves the port is dropped. For TCP the SYN is dropped at the listening socket, so no connection is established. For UDP every datagram to a socket bound to the port, and not connected to a peer, is dropped.
- **With `allow_from`**, the port can still be bound, to serve the sources allowed. A packet from a source outside the list is dropped, and so is one whose sender cannot be read.
- Connections from the host to itself are judged like any other source.

### Windows

The sensor's driver judges the first packet of every new inbound flow to the port, TCP or UDP, over IPv4 and IPv6, with a Windows Filtering Platform callout in a sublayer of its own. A flow from a source the rule drops is blocked, and no filter in a sublayer of lower weight can lift the block. No `bind()` is refused: a program can still listen on the port. Connections from the host to itself are judged like any other source.

Before it applies, the sensor reads the host's filters. Another product's filter that could permit what the rule drops, in a sublayer weighted equal to or above the sensor's, makes the answer `unsupported` with `enforcement_unavailable`, naming the provider and the filter. When that filter names an application that does not listen on the port now, the audit carries the warning `wfp_hard_permit` instead. Filters that cannot be read are `failed` with `host_read_failed`.

### macOS

The system extension's packet filter drops an inbound connection attempt to the port: a TCP SYN, or any UDP datagram. While any port rule is held, an inbound IPv6 packet whose ports the filter cannot read is dropped too.

**Connections from the Mac to itself are not filtered.** They travel over `lo0` (to `127.0.0.1`, `::1` and the Mac's own addresses), which the packet filter does not see. Connections from other hosts are filtered. Every audit carries the warning `self_connections_unfiltered`, and so does every verification, in its evidence.

## Several records on one port

Two CVEs may each restrict the same port. Up to 8 mitigations hold one port, and the audit of each carries the warning `port_shared`, never a refusal. The port is closed to every source when any holder has no `allow_from`. Otherwise a source passes only if every holder's list covers it, so two lists with nothing in common close the port to everyone.

A sensor holds at most 256 port rules. Past a limit, the apply is `failed` with `host_write_failed`.

## How the sensor verifies it

The sensor reads the rule back from the component that enforces it, and checks what that component enforces on the port now: the port must be at least as closed as the record asks. On Windows it also checks that its sublayer and both of its filters are registered, and reads the other products' filters again.

## Blocks, monitor mode and in-use

A block is reported as a [`mitigation.blocked` event](events.md) with `kind: ingress` for a dropped packet or `kind: bind` for a refused `bind()`. The sensor's report holds `proto`, `port`, `source_address` and `source_port`, `bind_address` for a bind, `allow_from_rule` (whether the rule has a list), and the `pid`, `uid` and `image` of the local process where they are known. Repeated blocks are folded by kind, protocol, port, address (the sender, or the address a `bind()` asked for) and process where one is known, but not by the client's port, so a client that tries again from a new port adds to the same block. A block is sent 60 seconds after its first denial with a count, at most 10 events per mitigation per minute.

The action can run in [monitor mode](monitor.md) **on Linux and Windows**: the sensor drops nothing and counts what the rule would have dropped. The count is kept in the kernel, so it is exact even when reports are lost. For TCP only a packet that opens a connection counts. On Linux, a `bind()` that a rule without `allow_from` would refuse goes through and is reported as a would-block of `kind: bind`. On Linux a monitored TCP rule without `allow_from` can also be [tested](monitor.md#run-a-test). A Mac answers a monitor request as `unsupported` with `monitor_unavailable`.

The in-use check (`port_connections`) answers yes for a TCP port with an established connection from a source the rule would drop: any source, or one outside `allow_from`. UDP shows no connections, so a UDP port with a socket bound to it answers unknown. On Linux the check looks in the network namespaces of every process, up to 256 of them. With `when_in_use: skip`, a host that answers yes is skipped.

## Drift and removal

A rule that the enforcing component lost, because the sensor or that component restarted, is not drift: the sensor puts it back when it starts and at every regular check. Drift (`host_changed`) is the port passing sources the record does not allow. On Windows, a filter of another product that appears later and can lift the block is drift too.

Removal takes the rule out of the enforcing component. When that component cannot be asked, the removal is answered `failed` with `net_enforcer_unavailable`, the mitigation stays `removing`, and the sensor finishes it once the component answers again. After an hour of waiting the sensor drops the entry and answers `removed` with a verification that is not ok, and takes out any rule still in force once the component answers.

Where the rule lives decides what a stopped sensor leaves behind:

| Platform | When the sensor is not running |
| --- | --- |
| Linux | The kernel programs belong to the sensor process. When that process exits for any reason, they are detached and the port is open until the sensor runs again. |
| Windows | The rule is held by the driver. A sensor process that is killed leaves it enforced until the mitigation's `not_after`. Stopping the sensor service unloads the driver, and the rule goes with it. |
| macOS | The rule is held by the system extension, which keeps enforcing it while the sensor is stopped, crashed or being upgraded, and drops it at the mitigation's `not_after`. Uninstalling the sensor deactivates the extension and takes every rule with it. A sensor deleted in LimaCharlie is not uninstalled, so its extension keeps each rule until its `not_after`. |

## Limits

- Inbound only. The action does not limit the connections the host opens.
- A connection established before the rule keeps working. With `when_in_use: skip`, a host that has one from a source the rule would drop is skipped instead.
- On macOS, a program on the Mac still reaches the port through the Mac's own addresses, and there is no monitor mode.
- On Windows, the port can still be bound: only inbound flows are blocked.
- On Linux, the port is open whenever the sensor process is not running.
- After a reboot, on every platform, the rule is back only once the sensor runs.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Service network blocking](net-service-deny.md)
- [Socket family blocking](socket-family-deny.md)
