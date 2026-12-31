# RPC Interface Blocking

The `rpc_interface_deny` action makes a Windows host refuse calls to one RPC interface. The host's other RPC keeps working, and callers you name are still served. Use it for a flaw that is reached through one RPC interface: an authentication coercion such as PetitPotam, or a remote call into a service. It is narrower than turning the service off.

It works on Windows only. It needs sensor version 5.6.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [windows]
action:
  type: rpc_interface_deny
  args:
    interfaces:                      # 1 to 8, distinct
      - c681d488-d850-11d0-8c52-00c04fd90f7e
      - df1941c5-fe89-4e79-bf10-463657acf44d
    allow_sids:                      # optional, 0 to 8: callers still served
      - S-1-5-21-1111111111-2222222222-3333333333-512
    allow_remote_access_loss: false
```

- An interface is a lowercase GUID.
- `allow_sids` names accounts and groups that are still served. Only named accounts and groups are accepted: a domain or machine account or group (`S-1-5-21-…`, but not the RIDs 513 Domain Users, 514 Domain Guests and 515 Domain Computers), or the built-in Administrators (`S-1-5-32-544`) and Backup Operators (`S-1-5-32-551`) groups. Broad identities such as Everyone, Authenticated Users, Network, Users, Guests, Anonymous and the authentication and asserted-identity SIDs are refused (`allow_from_too_broad`), because a deny that serves them protects nothing.
- There is no "local callers" setting. A local caller over LRPC, which is what local programs use, is never filtered by Windows at this layer. A local caller over a named pipe or TCP, loopback included, is filtered exactly like a remote one.

### Remote administration with local administrator accounts

The sensor judges the token Windows builds for a **network** logon. Under UAC's remote restrictions (the default), a local account's Administrators membership is deny-only in that token, so `S-1-5-32-544` serves domain administrators and not local ones, unless the host sets `LocalAccountTokenFilterPolicy`. To serve a team of administrators, name a domain group.

### Interfaces a record may not name

A record naming an interface the host depends on is refused (`unit_protected`): the endpoint mapper, DCOM activation, LSA, SAM, Netlogon, directory replication, DPAPI backup keys, SYSVOL replication and the other interfaces that domain logons, Group Policy, DPAPI and COM need.

The interfaces of remote management are accepted only with `allow_remote_access_loss: true` (otherwise `remote_access_loss_not_allowed`): service control, remote registry, the task scheduler, WMI, the server service and the workstation service. Denying them can lock out the tools you manage hosts with.

## How the sensor applies it

The sensor adds persistent filters to the Windows Base Filtering Engine at the RPC layer, in a provider and a sublayer of its own ("LimaCharlie mitigation"). Per interface it adds one block filter and, when `allow_sids` is set, one permit filter for those accounts. All the filters of a record are added in one transaction, so an apply never leaves half of them. The filters hold while the sensor is down and through a reboot.

A refused call fails at the call with "access denied". The bind itself succeeds, since the filter acts per call. The sensor never uses `netsh rpc filter` and never changes the host's audit policy.

Before it writes, the sensor checks:

- The Base Filtering Engine is running. If not: `unsupported`, `enforcement_unavailable`.
- No other product has added a permit filter at the same layer that would lift the deny: a permit in a sublayer of equal or higher weight, marked to clear the action, that can match one of the interfaces. If one exists, the sensor answers `unsupported` and names its provider and filter. One that appears later is reported as drift.
- An interface the host does not register is still filtered, since a service registers its interfaces when it starts. The reply says which are not registered now.

At most 16 `rpc_interface_deny` entries are held per sensor, and **an interface is held by at most one entry**. A second entry naming an interface another holds is refused (`target_exists`) and names the holder.

## How the sensor verifies it

The sensor reads the filters back from the Base Filtering Engine: each filter by key (layer, sublayer, weight, conditions, action and flags exactly as written), the provider and the sublayer, and the scan for permit filters that would lift the deny. The Windows RPC runtime enforces what the engine holds, so this read-back is the proof.

There is **no call probe**. A probe would have to call a method on the interface, which would run that method on a host where the filter had failed.

## Drift and removal

A missing or changed filter, or a permit filter that lifts the deny, is reported as drift. The sensor does not add it back, because someone changed the host's policy on purpose; propose the mitigation again after you have looked.

Removal deletes each filter by its key, then the sublayer and the provider when no filter of any entry remains, and reads the engine back. A filter that is already gone is reported, not an error. The mitigation is also removed when the sensor is uninstalled. The mitigation survives a reboot and is described under `HKLM\SOFTWARE\LimaCharlie\Mitigation\<id>`, with every filter key. If a sensor is removed without its rollback, the filters stay until someone removes them: the keys in that description are what to delete, with the Base Filtering Engine's `FwpmFilterDeleteByKey0` call, and then the sublayer and the provider.

## Limits

- **No blocks are reported, and no monitor mode.** The only record of an RPC call on Windows is the Security log's event 5712, which needs the host-wide audit policy "RPC Events" (off by default) and reports allowed and refused calls alike. The sensor does not change an audit policy, so a refused call is not reported and the action cannot run in [monitor mode](monitor.md). A request for monitor mode is answered `monitor_unsupported`. The status carries `block_reporting: none`.
- **No in-use check.** The RPC runtime keeps no per-interface list of clients the sensor can read, so the in-use probe is `none`.
- A caller in `allow_sids` is served. An interface the record does not name is not refused.
- Local callers over LRPC are never refused.
- On Windows Server 2025 and Windows 11 24H2 the `\pipe\lsarpc` EFSRPC interface (`c681d488-…`) is not registered. Its filter is harmless there.

## Related pages

- [Mitigations](../mitigations.md)
- [Events](events.md)
