# Blocking a Program's Children by Location

An exec deny refuses to start a program. With a **parent**, it refuses only when a named program is the one starting it. The exec deny actions can name the child by **where its file is**, instead of by which program it is: a directory, or a kind of place such as "a network path". This is for flaws where a trusted program is tricked into running something from a place an attacker controls.

The standard example is CVE-2025-33053. Windows' `iediagcmd.exe` is a signed Microsoft program that starts tools using its working directory. An attacker points that directory at a WebDAV share and `iediagcmd.exe` starts the attacker's program from it. A mitigation that says "`iediagcmd.exe` may not start anything from a network path" closes it, and `iediagcmd.exe` keeps starting everything else.

This page covers the new forms. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page. For a program that writes where it should not, see [Blocking a Program's Writes](file-write-deny.md).

## The two exec deny actions

| Action | Platform | Where it is judged |
| --- | --- | --- |
| `windows_exec_deny` | Windows | The sensor's driver refuses a process at creation. |
| `exec_deny` | macOS | The sensor's system extension refuses an execution through Endpoint Security. |

Each has a `target`, the program to refuse, and an optional `parent`: the program that must be the one starting it. Without a parent, the target is refused whoever starts it. With a parent, only the parent's children are refused.

## Naming the child by location

The `target` takes two new forms. **Both are allowed only with a `parent`.** Without one, "nothing may run from Downloads" is an application control policy for the whole host, not a mitigation of one flaw, and the record is refused with `action_args_invalid`.

| Form | Meaning |
| --- | --- |
| `{path_prefix}` | The child's file is under this directory. A Windows prefix ends `\`, a macOS prefix ends `/`. |
| `{prefix_class}` | The child's file is in a kind of place the sensor works out on the host. |

The other target forms name the program itself:

| Target | Platform | What it matches |
| --- | --- | --- |
| `{path}` | Windows | The program at that path. |
| `{path, sha256}` | Windows, macOS | The program at that path when its content has one of the listed hashes: 1 to 16 SHA-256 hashes, in lowercase hex. |
| `{app, version_below}` | macOS | The application bundle at that path (ending in `.app`) while its version is lower than `version_below`, which is 1 to 5 numbers separated by dots. |
| `{team_id, signing_id}` | macOS | Every program with that code signature. `team_id` is 10 characters, capital letters and digits. Apple's own programs and the sensor are refused. |
| `{class: shells}` | Windows, macOS | The shells and script tools listed below. It needs a `parent`. |

On Windows, `shells` is `cmd.exe`, `powershell.exe`, `powershell_ise.exe`, `pwsh.exe`, `wscript.exe`, `cscript.exe`, `mshta.exe`, `certutil.exe`, `bitsadmin.exe` and `wmic.exe`. On macOS it is `sh`, `bash`, `zsh`, `dash`, `csh`, `tcsh` and `ksh` in `/bin/`, and `osascript`, `curl`, `nc`, `python3`, `perl` and `ruby` in `/usr/bin/`.

### Location classes

| `prefix_class` | Windows | macOS |
| --- | --- | --- |
| `network` | A file on a network file system: SMB, WebDAV, an NFS client, a drive redirected through Remote Desktop, a mapped drive. | A file on a mounted network volume (`smbfs`, `nfs`, `webdav`, `afpfs`). The sensor follows mounts and unmounts as they happen, so a program started right after a WebDAV mount is judged. |
| `downloads` | Each user profile's `Downloads\`. | Each home's `Downloads/`. |
| `temp` | Each profile's `AppData\Local\Temp\` and `%SystemRoot%\Temp\`. | `/private/tmp/`, `/private/var/tmp/` and `/private/var/folders/`. |
| `appdata` | Each profile's `AppData\Roaming\` and `AppData\Local\`. | Not available: macOS has no such place, and the record is refused. |

A class that names "each profile" or "each home" is worked out when the mitigation is applied and again on every sensor check, so a new account is covered from the next check. At most 64 directories are covered per rule; past that the rest are not, and the host reports `members_truncated`. Windows profiles come from the profile list in the registry. Homes are the local users' homes.

### Path prefixes

A `path_prefix` target follows the same rules as a `path_prefix` parent on that platform:

- Windows: a drive path, or one starting `%ProgramFiles%`, `%ProgramFiles(x86)%`, `%ProgramData%` or `%SystemDrive%`, ending `\`. macOS: an absolute path ending `/`.
- A prefix that is too broad is refused with `prefix_too_broad`: a drive root, `%ProgramFiles%\`, `Windows\System32\`, `Users\` and similar on Windows, and on macOS a prefix with fewer than two components or one of the shared directories such as `/Applications/Utilities/`, `/usr/local/bin/` or `/opt/homebrew/`.
- The sensor's own directories are refused (`self_protected`).
- On Windows, a prefix with a folder named `OpenSSH` in its path holds the SSH server, and is refused with `remote_access_loss_not_allowed` unless the record sets `allow_remote_access_loss: true` in the action's `args`. The same holds for a `{path}` parent or target that is `sshd.exe`, `sshd-session.exe`, `winrshost.exe` or `wsmprovhost.exe`, the programs that run remote sessions: a deny under them can cut remote access to the host.
- A prefix under a protected root is refused: `%SystemRoot%`, `Windows Defender`, `Windows Defender Advanced Threat Protection` and `WindowsApps` on Windows; `/System/`, `/bin/`, `/sbin/`, `/usr/` (except `/usr/local/`), `/Library/Apple/` and `/private/var/db/` on macOS. A Windows or Apple program can only ever be a `class: shells` target, under a parent.
- A prefix with a symbolic link or reparse point in an existing component is refused at the host (`symlink_in_path`). A prefix whose directory does not exist yet is applied anyway: the point is a place where a file may appear.

## A record

```yaml
version: 1
title: iediagcmd.exe may not start programs from a network path (CVE-2025-33053)
description: >
  Restrict how the flaw is reached: Internet Explorer's diagnostics tool keeps running and
  keeps starting local programs. Only a child started from a network location is refused,
  which is how the WebDAV working directory attack runs its payload.
cves: [CVE-2025-33053]
references:
  - https://nvd.nist.gov/vuln/detail/CVE-2025-33053
platforms: [windows]
action:
  type: windows_exec_deny
  args:
    parent: { path: "%ProgramFiles%\\Internet Explorer\\iediagcmd.exe" }
    target: { prefix_class: network }
breaks: >
  iediagcmd.exe cannot start a program stored on a network share or a WebDAV server.
breakage: low
expires_after: 90d
remove_when_patched: true
enforcement: enforce
status: draft
```

On macOS the same shape uses `exec_deny` with a `parent` of `{path_prefix}` or `{team_id, signing_id}`, and a `target` of `{prefix_class: network}`, `{prefix_class: downloads}`, `{prefix_class: temp}` or `{path_prefix: "/Users/Shared/tools/"}`. A `path_prefix`, of the parent or the target, that is in `/private/tmp/`, `/private/var/tmp/` or `/private/var/folders/`, or that holds one of them, is refused with `prefix_too_broad`. To block children in temporary folders, use `{prefix_class: temp}` as the target.

## How it is judged

The sensor decides in the driver (Windows) or the system extension (macOS), before [Endpoint Control](../endpoint-control.md), and without calling the sensor process. A prefix target compares the child's file path with each resolved prefix, ignoring case. `network` compares what kind of file system the file is on. The parent clause works as before.

When the child's file name cannot be read, the program is allowed and the host counts it (`name_unresolved`). The sensor never blocks the host to decide.

A prefix target has no file to key, so the sensor's read-back checks that the rule is listed with the same prefixes and expiry and that the driver or extension is enforcing. For a prefix target the in-use check never answers yes, so `when_in_use: skip` does not skip a host. Running children under the prefix whose parent matches are still reported.

When the rule refuses a program, the sensor reports it: `mitigation.blocked` with `kind: exec`, and the form is `path_prefix` or `prefix_class` (with the class). See [Events](events.md).

## Monitor mode

`windows_exec_deny` can be monitored with every target form, the new ones included. The program starts, and the sensor reports a would-block for each start that an enforced rule would have refused. See [Monitor mode](monitor.md).

macOS `exec_deny` cannot be monitored in this version, with any target form. A record or proposal that asks to monitor it is refused with `monitor_unsupported`, and a record that does not set `enforcement` is refused with `enforcement_required`. Write `enforcement: enforce`.

## What it needs

- **Windows:** a sensor whose driver can judge a child by location. A driver that cannot answers `unsupported` with `exec_enforcer_unavailable` ("the driver cannot judge a child by location").
- **macOS:** a sensor whose system extension can, approved and with Full Disk Access. Otherwise `unsupported`, `exec_enforcer_unavailable`.
- **A sensor release that includes these forms** (5.6.0 or later, on Windows and macOS). On Windows that is driver 5.6.0, which ships with the sensor. The other target forms need 5.5.0 or later. A sensor that predates the location forms refuses the record's target with `action_args_invalid`. The engine reads that refusal for these forms, and only these, as `unsupported` with the reason `sensor_too_old`, so you can tell an old sensor from a mistake in the record. Any other `action_args_invalid` stays what it says.

`sensor_too_old` and `exec_enforcer_unavailable` are not final. The engine asks the host again on a later proposal once 7 days have passed since the answer, so a host that was upgraded is picked up without changing the record.

## Limits

- A location is where the child's **file** is, not the working directory it was started in. A program copied to a local directory first is not matched by `network`.
- `network` on Windows covers the network file systems the operating system reports as such. A program reached through a mapped drive or a UNC path is covered.
- The record language has no way to refuse "everything except this directory". A rule names the places to refuse.
- At most 64 `windows_exec_deny` rules per Windows sensor, and 64 `exec_deny` rules per macOS sensor. A rule past that is `failed` with `host_write_failed`, and the detail says the limit was reached.

## Reference

| Item | Details |
| --- | --- |
| Actions | `windows_exec_deny` (Windows), `exec_deny` (macOS). |
| New `target` forms | `{path_prefix}` and `{prefix_class}`, each only with a `parent`. |
| `prefix_class` | `network`, `downloads`, `temp`, `appdata` (Windows only). |
| Monitorable | `windows_exec_deny`: yes. `exec_deny`: no. |
| Request refusals | `action_args_invalid` (no parent, unknown class, `appdata` on macOS, a protected root), `prefix_too_broad`, `self_protected`, `remote_access_loss_not_allowed` (Windows: the SSH server's folder or a remote-session program, without `allow_remote_access_loss: true`), `path_not_absolute`, `path_traversal`, `monitor_unsupported` (monitoring macOS `exec_deny`). |
| Host and engine reasons | `symlink_in_path`, `exec_enforcer_unavailable`, `members_truncated`, `sensor_too_old` (engine). |
| Events | `mitigation.blocked` and `mitigation.would_block`, `kind: exec`. |
