# Mitigations: Record Format

A mitigation is one record in the `mitigation` hive. The record key is the mitigation id. The record names one platform, one action from a closed list, and what the action breaks. This page lists every field and every action type. The `authoring_kit` request returns the same reference generated from the validator the hive runs, with catalog examples for each action type: run it before you write a record for a type you have not used.

```bash
limacharlie mitigation authoring-kit --platform linux --oid "$OID"
```

## A record

```yaml
version: 1
title: Copy Fail - block the algif_aead kernel module
cves: [CVE-2026-31431]
references: [https://ubuntu.com/blog/copy-fail-vulnerability-fixes-available]
platforms: [linux]
action:
  type: module_block
  args: { module: algif_aead }
breaks: Programs using AEAD ciphers through AF_ALG fall back to userspace crypto.
breakage: low
expires_after: 90d
remove_when_patched: true
when_in_use: skip
enforcement: enforce
status: draft
```

| Field | Required | Meaning |
| --- | --- | --- |
| `version` | Yes | The record format version: `1`. |
| `title` | Yes | A short name, shown everywhere the mitigation is. |
| `description` | No | What the mitigation does and why it is safe enough. |
| `cves` | Yes | The CVE ids it mitigates (`CVE-YYYY-NNNN`). A host is exposed when [Vulnerability Reporting](../vulnerability-reporting.md) lists one of them on it. |
| `partners` | No | The ids of 1 to 8 other mitigations that a host needs too, because this one alone does not close its CVEs. See [Mitigations that need each other](#mitigations-that-need-each-other). |
| `references` | No | The `https` pages the author read: the vendor's advisory or workaround. |
| `platforms` | Yes | Exactly one platform: `linux`, `macos` or `windows`. Two or more is refused (`platforms_invalid`): a record's paths, names and protected lists are one platform's. |
| `action` | Yes | `type`, one of the [action types](#action-types), and `args`, its arguments. |
| `breaks` | Yes | In plain words, what stops working while the mitigation is applied. |
| `breakage` | Yes | `low`, `medium` or `high`. In `auto` [mode](../mitigations.md#modes), proposals above `max_auto_breakage` wait for an approval. |
| `expires_after` | Yes | `<n>h` or `<n>d`, from `1h` to `365d`. The sensor removes the mitigation on its own at that time, even while offline. |
| `remove_when_patched` | No | Default `true`: the mitigation is removed once the host is patched. This needs scan results from Vulnerability Reporting. Without them the mitigation stays until `expires_after` or until someone removes it. |
| `when_in_use` | No | `skip` (default) or `apply`. See [When the target is in use](#when-the-target-is-in-use). |
| `enforcement` | No | `enforce` or `monitor`. Left out, the record monitors when its action can be monitored, and is refused (`enforcement_required`) when it cannot. `monitor` on an action that cannot be monitored is refused (`monitor_unsupported`). On macOS, write `enforcement: enforce` for `net_port_deny` and `file_mode`: a record without it is accepted, but macOS sensors cannot monitor and answer `monitor_unavailable`. See [Monitor mode](monitor.md). |
| `monitor_for` | No | The monitor window, `<n>m`, `<n>h` or `<n>d`, from `10m` to `30d` and at most `expires_after`. A window set on the proposal wins over it. Left out, the organization's `monitor.default_window` applies, else `24h`, and the window always ends before the expiry. Only for an action that can be monitored. See [the window](monitor.md#the-monitor-window). |
| `status` | Yes | `draft` or `active`. Nothing is proposed or applied from a draft. |

Rules for the whole record:

- The record key matches `^[a-z0-9][a-z0-9-]{2,62}$`.
- Unknown fields are refused at every level. A record is at most 16 KiB, and an organization holds at most 2,000 records.
- `title` is one line of at most 120 characters. `cves` holds 1 to 32 CVE ids with no duplicate. `references` holds at most 32 `https` addresses of up to 2,048 bytes each. `breaks` is at most 2,048 bytes and `description` at most 8,192.
- A record's identity, its **hash**, is the SHA-256 of the canonical JSON (RFC 8785) of its data without `status`, `enforcement` and `monitor_for`. Changing any other field makes a new version: approved proposals of the old version are superseded, and hosts move to the new version only through a new proposal. Activating a draft, or changing its enforcement or window, never changes the hash. `when_in_use` is part of the hash: a record that leaves it out and one that writes `skip` are two versions.
- Writing a record needs `mitigation.set` and `sensor.task`, or `mitigation.draft` for a draft, or `mitigation.activate` to turn a draft active. See [Permissions](../mitigations.md#permissions).

Check a record before you write it with `validate`. It returns whether it is valid, its hash, every problem (path, code and message), warnings about blanket patterns (never a problem; fix or justify each in the description) and the request the sensor would receive. Nothing is written.

```bash
limacharlie mitigation validate --input-file record.yaml --id copy-fail-algif-aead --oid "$OID"
limacharlie mitigation record set --key copy-fail-algif-aead --input-file record.yaml --enabled --oid "$OID"
```

`mitigation record` is in the CLI from version 5.20.0. With an older CLI, write the record with `limacharlie hive set --hive-name mitigation`.

## Mitigations that need each other

Some flaws have more than one way in, and one mitigation closes one of them. An application that listens on two ports, for example, needs a port block for each. Name the other mitigation in `partners`:

```yaml
cves: [CVE-2023-27351]
partners: [papercut-9192-allow-from]
```

- **Each one is proposed.** Without `partners`, automatic proposals choose [one record per CVE per host](auto-propose.md#one-record-per-cve-per-host). A record never takes the place of one it names, so both are proposed. Each keeps its own approval, canaries and removal.
- **A host is mitigated only when all are in place.** Until the mitigation and every partner are applied and confirmed there, the host is **partly protected**: the finding is not marked mitigated, and the host's row names what is missing. If a partner is removed later, the host is partly protected again.
- **A partner with nothing to act on is not needed.** When the sensor answers that the partner's target is not on the host (the program is not installed, for example), the host does not need it. The sensor's answer stands until that partner is sent to the host again, so a program installed later is not noticed by itself.
- **A partner that is not active counts as missing.** That includes a draft, a mitigation you have not installed, and one for another platform. Install and activate the partners too.
- **It works one way.** Two mitigations that need each other each name the other one. Do not name an alternative that does the same job.

`validate` checks that `partners` holds valid ids, with none twice and not the record's own. It does not check that those mitigations exist. If you do not use what a partner protects, take it out of your copy of the record. That makes a new version.

## When the target is in use

Before it changes anything, the sensor looks at whether the thing the record changes is in use right now: a loaded module with users, a process holding the file, an established connection to the port, an account that would lose its only way in over ssh. It answers `yes`, `no` or `unknown`, with up to 10 examples.

- **`skip` and `yes`:** nothing is written. The host shows `skipped_in_use` with what the sensor saw, and one `mitigation.skipped` [event](events.md) is raised for that host and version. The extension never tries that host again by itself: propose it again (the sensor looks again), or propose a new version.
- **`apply`:** the change is applied anyway and the answer is kept. A record that says `apply` and that an audit found in use is never approved to enforce, or promoted to enforce, automatically.
- **`unknown` never stops an apply.** Many changes have no probe. An applied host always shows its answer.
- **`no`** means nothing was seen at that moment. It is not a promise that nothing will need it later: `breaks` says that.

On a port restriction, an attacker's established connection is "in use" too. A record meant to cut an ongoing attack says `when_in_use: apply`.

## Action types

Each type is served on the platforms listed. A record whose type is not served on its platform is refused (`type_platform_mismatch`). **Monitor** lists where a mitigation of that type can run in [monitor mode](monitor.md); a type with no monitor platform needs `enforcement: enforce`.

| Type | Platforms | Monitor | What it does | Arguments (required in bold) |
| --- | --- | --- | --- | --- |
| `module_block` | Linux | Linux | Stops a kernel module from loading, and unloads it when nothing uses it. A module in use stays loaded until reboot (`pending_reboot`). See [Kernel module blocking](module-block.md). | **`module`**, `also` (up to 8) |
| `sysctl_set` | Linux | none | Sets one kernel parameter. Host-wide: say in `breaks` what else reads it. See [Kernel parameter setting](sysctl-set.md). | **`key`**, **`value`** |
| `service_disable` | Linux | Linux | Stops and masks a systemd unit. See [Linux service disabling](service-disable.md). | **`unit`**, `also` (up to 16), `allow_remote_access_loss` |
| `file_mode` | Linux, macOS | Linux (mode changes that affect execution only) | Changes one file's mode, for example removes a setuid bit. `owner` and `group` cannot be monitored. See [File permission tightening](file-mode.md). | **`path`**, `mode`, `owner`, `group` |
| `config_set` | Linux | none | Sets one key in a configuration file (`format` `keyvalue`, `ini` or `sshd`) by writing a drop-in file (`placement: dropin`; `include` only with `format: sshd`; sensors do not support `inline` yet and answer `config_inline_unsupported`), checks it with `validate` (`none`, `sshd`, `nginx` or `apache`; `sshd` edits need `validate: sshd` and `allow_remote_access_loss: true`), and can restart one unit. See [Configuration setting](config-set.md). | **`file`**, **`format`**, **`key`**, **`value`**, `section`, **`placement`**, **`validate`**, `restart_unit`, `allow_remote_access_loss` |
| `net_service_deny` | Linux | none | Cuts one systemd service's network access: `deny: all`, or a list of `{proto, port}`. See [Service network blocking](net-service-deny.md). | **`unit`**, **`deny`**, `allow_remote_access_loss` |
| `net_port_deny` | Linux, macOS, Windows | Linux, Windows | Refuses a port. With `allow_from` (up to 32 CIDR prefixes, none shorter than `/8`), only those sources reach it; loopback is not exempt. A remote-access port (TCP 22, 135, 139, 445, 3283, 3389, 5900, 5985 and 5986, UDP 3283 and 3389) needs `allow_remote_access_loss: true`. See [Port blocking](net-port-deny.md). | **`proto`**, **`port`**, **`direction`**, `allow_from`, `allow_remote_access_loss` |
| `socket_family_deny` | Linux | Linux | Refuses new sockets of one address family: `alg` (`AF_ALG`), `rxrpc`, `tipc`, `rds` or `can`. See [Socket family blocking](socket-family-deny.md). | **`family`** |
| `launchd_disable` | macOS | none | Disables a launchd system daemon and stops it. `com.apple.*` labels are refused, except Screen Sharing, file sharing (`smbd`), Remote Apple Events, `ftp-proxy` and `tftpd`. See [launchd daemon disabling](launchd-disable.md). | **`label`**, `also` (up to 8), `allow_remote_access_loss` |
| `preference_set` | macOS | none | Sets one preference key for every user of the Mac. Apple's domains, `NSGlobalDomain` and `.GlobalPreferences` are refused. See [macOS preference setting](preference-set.md). | **`domain`**, **`key`** (1 to 4 names), **`value`**, `readers` |
| `exec_deny` | macOS | none | Refuses to run a program, by path, hash, app and version, signing identity, class or path prefix, optionally only when started by a given `parent`. See [Blocking children by location](exec-deny-by-location.md). | **`target`**, `parent` |
| `registry_set` | Windows | none | Sets one machine-wide DWORD in an allowed key: a policy below `HKLM\SOFTWARE\Policies`, an Internet Explorer or Office kill bit, or a few named values. `effect` is `immediate`, `new_processes` (with `readers`) or `reboot`. See [Registry value setting](registry-set.md). | **`key`**, **`value`**, **`data`**, **`effect`**, `readers`, `also` (up to 7), `allow_remote_access_loss` |
| `windows_service_disable` | Windows | Windows | Disables and stops a Win32 service. Core Windows services are refused. See [Windows service disabling](windows-service-disable.md). | **`service`**, `also` (up to 8), `allow_remote_access_loss` |
| `driver_disable` | Windows | Windows | Sets a kernel driver's start type to Disabled. A loaded driver is never unloaded, so it stays until reboot. Core drivers (file system, network stack, Defender) are refused. See [Kernel driver disabling](driver-disable.md). | **`driver`**, `allow_remote_access_loss` |
| `scheduled_task_disable` | Windows | Windows | Disables one scheduled task by its full path. Tasks in the Windows Update, Defender and other servicing folders are refused. See [Scheduled task disabling](scheduled-task-disable.md). | **`task`** |
| `windows_exec_deny` | Windows | Windows | The sensor's driver refuses to start a program, by path, hash, class or path prefix, optionally only from a given `parent`. See [Blocking children by location](exec-deny-by-location.md). | **`target`**, `parent`, `allow_remote_access_loss` |
| `web_path_deny` | Linux (nginx, Apache), Windows (IIS) | Linux, Windows (not rules with `headers`) | Refuses URL paths at the local web server. See [Web path blocking](web-path.md). | **`rules`**, `servers`, `status`, `allow_from`, `app_ports` |
| `unit_environment` | Linux | none | Sets environment variables of one systemd service, for example to switch a feature off. See [Service environment setting](unit-environment.md). | **`unit`**, **`set`** (up to 8 `{name, value}`), `allow_remote_access_loss` |
| `file_write_deny` | Linux, macOS, Windows | Linux, macOS, Windows | Stops one program writing under named directories. See [Blocking a program's writes](file-write-deny.md). | **`subject`**, **`directories`** |
| `file_read_deny` | Linux, macOS, Windows | Linux, macOS, Windows | Stops one program reading credential stores and secret directories. See [File read blocking](file-read-deny.md). | **`subject`**, **`directories`**, `callers` |
| `rpc_interface_deny` | Windows | none | Refuses one or more RPC interfaces. See [RPC interface blocking](rpc-interface-deny.md). | **`interfaces`**, `allow_sids`, `allow_remote_access_loss` |
| `kernel_feature_deny` | Linux | Linux | Takes a kernel feature from non-root programs except the ones named. See [Kernel feature blocking](kernel-feature-deny.md). | **`feature`**, `callers`, `allow`, `only` |
| `url_scheme_disable` | Windows | Windows | Makes a URL scheme open nothing. See [URL scheme disabling](url-scheme-disable.md). | **`scheme`**, `also` (up to 7) |
| `service_sandbox` | Linux | none | Tightens the systemd sandbox of one service and restarts it. See [Service sandboxing](service-sandbox.md). | **`unit`**, **`set`**, `read_write_paths`, `allow_remote_access_loss` |
| `asr_rule_set` | Windows | Windows | Sets named Defender attack surface reduction rules to block. See [Defender ASR rules](asr-rule-set.md). | **`rules`**, `allow_remote_access_loss` |

`allow_remote_access_loss: true` is required whenever the change could cut remote administration (ssh, remote desktop, WinRM, Screen Sharing). Without it such a record is refused (`remote_access_loss_not_allowed`).

Every argument's own rules (protected units, paths and keys, allowed values, sizes) are in the `authoring_kit` answer and are checked by `validate` and by the hive when you save. The kit also gives, per type, how to choose the narrowest mitigation that closes the flaw.

## Limits

| Limit | Value |
| --- | --- |
| Records per organization | 2,000 |
| Record size | 16 KiB |
| `expires_after` | at most 365 days |
| `monitor_for` | 10 minutes to 30 days, and at most `expires_after` |
| `partners` | 1 to 8 mitigation ids |
| `net_port_deny` `allow_from` | 32 prefixes |
| `web_path_deny` rules, `app_ports` | 16 rules, 8 ports |
| `registry_set` `also` | 7 |
| `module_block` and `windows_service_disable` and `launchd_disable` `also` | 8 |
| `service_disable` `also` | 16 |
| `url_scheme_disable` `also` | 7 |
| `unit_environment` `set` | 8 |
