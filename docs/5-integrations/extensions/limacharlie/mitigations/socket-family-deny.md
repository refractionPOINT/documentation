# Socket Family Blocking

The `socket_family_deny` action refuses new sockets of one address family, for the whole host. A flaw in the kernel's code for a socket family is reached by opening a socket of that family, and opening one is also what makes the kernel load the family's module. Use this action when the flaw is in a family the host can do without until the fix is installed.

It works on Linux. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: socket_family_deny
  args:
    family: alg        # alg, rxrpc, tipc, rds or can
```

`family` is the only argument, and it is required. One record names one family:

| `family` | Address family | Kernel module |
| --- | --- | --- |
| `alg` | `AF_ALG`, the kernel's cryptography interface | `af_alg` |
| `rxrpc` | `AF_RXRPC` | `rxrpc` |
| `tipc` | `AF_TIPC` | `tipc` |
| `rds` | `AF_RDS` | `rds` |
| `can` | `AF_CAN` | `can` |

### What a record may not name

- `unix`, `inet`, `inet6`, `netlink` and `packet` are refused with `family_protected`: every host depends on them.
- Any other value is refused with `action_args_invalid`: a family that is not in the table, a number, or one of these names in another spelling such as `AF_ALG`.

## How the sensor applies it

The sensor attaches one small kernel program (eBPF) to the kernel's check of every new socket, and writes the family into the program's table. From then on a `socket()` call for the family fails with "address family not supported by protocol" (`EAFNOSUPPORT`), the answer of a host that does not have the family, so software takes its ordinary path for a missing family. The call is refused before the kernel would load the family's module, so a refused family is not loaded either.

Every process is judged, root included. Sockets the kernel opens for itself are never refused, and sockets that exist already are not touched.

The program is attached only while a record holds a family, and detached when the last one goes. Several mitigations can hold the same family: it is refused while any of them enforces it. A sensor holds at most 256 of these rules; past that, the apply is `failed` with `host_write_failed`.

### What the sensor needs on the host

The sensor uses the kernel's BPF security hook where BPF is an active security module, and a function-entry override everywhere else. A kernel can accept and attach the security-hook program and then never run it, so the sensor finds out by running it once when it starts.

- When neither program loads on the kernel, the sensor answers `unsupported` with `family_enforcer_unavailable`. A 5.4 kernel loads neither. Rocky Linux 8's 4.18 kernel loads both.
- A family that is neither built into the running kernel nor available as a module answers `not_applicable` with `target_missing`: nothing on the host can open such a socket.
- When the kernel's module tables cannot be read, the sensor cannot tell whether the host has the family. The audit carries the warning `family_available` and the apply goes on, since refusing a family the host does not have is harmless.

The sensor's answer says where it found the family, as `family_available`: `builtin`, `module`, `absent` or `unknown`.

## How the sensor verifies it

The sensor reads the rule back from the program's table. Then it runs a **self-probe**: it calls `socket()` for the family from its own process. Verification succeeds only when the call failed with `EAFNOSUPPORT` and the program's own probe counter moved, so a host that merely lacks the family is not mistaken for one where the rule works. The probe is never reported as a block.

The sensor never probes a family that has no rule, because the probe itself would load the family's module. For the same reason a removal is judged from the table alone.

## Blocks, monitor mode and in-use

A block is reported as a [`mitigation.blocked` event](events.md) with `kind: socket_family`. The sensor's report holds the `family` and its number (`family_num`), the socket `type` and `protocol` asked for, and the caller: `pid`, `tid`, `uid`, `comm` and, while the process is still there, its path and command line in `process`. Repeated blocks are folded per process and family.

The action can run in [monitor mode](monitor.md): the sensor refuses nothing and counts each socket the record would have refused. The count is kept in the kernel, so it is exact even when reports are lost. A family that another mitigation enforces is refused all the same, and those refusals are not counted for the monitoring one. A sensor whose kernel component cannot monitor answers `unsupported` with `monitor_unavailable`.

The in-use check (`family_sockets`) answers yes when a process holds an open socket of the family, and names the process (`pid`, `comm`) and the descriptor (`fd`). With `when_in_use: skip`, such a host is skipped.

## Drift and removal

A rule that the kernel program lost, because the sensor or its kernel component restarted, is not drift: the sensor puts it back when it starts and at every regular check.

Removal takes the rule out of the table: sockets of the family can be opened again, and the program is detached when no rule is left. When the kernel component cannot be asked, the removal is answered `failed`, the mitigation stays `removing`, and the sensor finishes it once the component answers again. After an hour of waiting the sensor drops the entry and answers `removed` with a verification that is not ok.

## Limits

- A socket opened **before** the rule keeps working. The rule refuses only new ones, and the in-use check is what tells you a host has some.
- The family's module is not unloaded: when it was loaded before the rule, it stays loaded.
- The kernel program belongs to the sensor process. When that process exits for any reason (it is stopped, upgraded, restarted or killed), the program is detached and sockets are not refused until the sensor runs again.
- The mitigation is gone after an offline reboot until the sensor runs again.
- A preemptible kernel can skip the program for a call, and that socket is created. This can happen where the sensor uses the function-entry override, and with the security hook on kernels 5.12 to 6.1. The sensor counts the calls skipped. In the sensor's tests it was seen only on a kernel set to full preemption.
- The five families of the table are the only ones a record can name.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Kernel feature blocking](kernel-feature-deny.md)
- [Port blocking](net-port-deny.md)
