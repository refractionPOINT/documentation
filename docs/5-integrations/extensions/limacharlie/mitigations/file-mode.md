# File Permission Tightening

The `file_mode` action takes access away from one file or directory: it removes permission bits, or gives the file to `root`. It never grants anything. Use it when a flaw is reached by running a program the host can do without, or through the setuid or setgid privilege of one, until the fix is installed.

It works on Linux and macOS. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: file_mode
  args:
    path: /usr/bin/pkexec   # an absolute path
    mode: "0755"            # optional: the mode the file gets, here without its setuid bit
```

- `path` is required: an absolute path of 1 to 4096 printable ASCII characters, with no `..`, no `.` or empty component and no trailing `/`.
- `mode` is optional: a string of three octal digits, with or without a leading `0` (`"755"` or `"0755"`). It cannot carry a setuid, setgid or sticky bit, or a write bit for the group or for others. The file gets exactly this mode, and keeps its sticky bit if it had one.
- `owner` and `group` are optional, and the only value either accepts is `root` (user and group 0, which macOS names `wheel`). A change of owner or group without a `mode` also clears the setuid and setgid bits, as the system does.
- At least one of `mode`, `owner` and `group` is required.

A malformed record is refused with `action_args_invalid`.

### What a record may not name

- A relative path is refused with `path_not_absolute`, and one with a `..` component with `path_traversal`.
- The sensor's own files, and any path with a component that contains `limacharlie` in any case: `self_protected`.
- These are refused with `action_args_invalid`:
  - Paths under `/proc` or `/sys`.
  - Files that hold credentials, where a mode change exposes or locks out and never mitigates: `/etc/shadow`, `/etc/gshadow` and their `-` backups, `/etc/sudoers` and `/etc/sudoers.d`, `/etc/security/opasswd`, `/root`, `/etc/krb5.keytab`, `/etc/letsencrypt`, `/etc/ssl/private`, `/etc/pki/tls/private`, `/etc/pki/CA/private` and any `private` directory under `/etc/pki` or `/etc/ssl`, SSH host keys (`ssh_host_*`), any `authorized_keys*` file, and the secrets of IPsec, PPP, WireGuard, OpenVPN, SSSD, Samba and NetworkManager. On macOS: `/private/var/root`, `/Library/Keychains` and a user's `Library/Keychains`, `/private/etc/kcpassword` and `/private/etc/master.passwd`.
  - The SSH configuration roots that package updates replace, `/usr/etc/ssh` and `/usr/local/etc/ssh`.
  - On macOS: what System Integrity Protection owns (`/System`, `/Library/Apple`, `/private/var/db`), and what decides what runs or who is trusted (`/private/etc/sudoers`, `/private/etc/sudoers.d`, `/private/etc/pam.d`, `/private/etc/ssh`, `/Library/LaunchDaemons`, `/Library/LaunchAgents`, `/Library/Security`).

## How the sensor applies it

The sensor opens the path without following symbolic links, and checks and changes the file through that one descriptor, so the file it judged is the file it changes. It first checks the file on the host:

| Finding | Answer |
| --- | --- |
| The path does not exist. | `not_applicable` with `target_missing` |
| The path runs through a symbolic link, at any component. | `refused` with `symlink_in_path` |
| It is neither a regular file nor a directory. | `failed` with `target_not_regular` |
| The mode would add a bit the file does not have. A mitigation only clears bits. | `refused` with `mode_widens` |

Then it records the file's mode, owner, group, ACL and file capabilities, sets the owner and group, then the mode. The system clears the setuid and setgid bits and the file capabilities when the owner changes, and the sensor puts them back at removal. A file replaced between the check and the change is `failed` with `host_changed`, and a change the system refuses is `failed` with `host_write_failed`.

The change is on disk: it holds across reboots and while the sensor is not running.

### macOS

`file_mode` needs no Full Disk Access and no system extension. On top of the checks above, a Mac answers:

| Finding | Answer |
| --- | --- |
| A path under `/bin`, `/sbin` or `/usr` (but not `/usr/local`): the sealed system volume. | `unsupported` with `sip_protected` |
| A file System Integrity Protection guards (the `restricted` flag or the `com.apple.rootless` attribute). | `unsupported` with `sip_protected` |
| A change refused at apply although the sensor runs as root, which is System Integrity Protection's doing. | `failed` with `sip_protected` |
| A file with an immutable or append-only flag (`uchg`, `schg`, `uappnd`, `sappnd`). | `refused` with `target_immutable` |
| An `allow` entry of the file's ACL that still grants what the new mode removes, or any `allow` entry when the owner or group changes. The answer names the entry, and the sensor does not rewrite the ACL. | `unsupported` with `enforcement_unavailable` |

On a Mac, `/etc` and `/var` are themselves links into `/private`, so a record names the `/private` path.

## How the sensor verifies it

The sensor opens the path again without following links. Verification succeeds when it is still the same file (the same inode, and on a Mac the same volume) and it has the mode, owner and group the apply set. On a Mac its flags and ACL must also be unchanged.

## Blocks, monitor mode and in-use

**No blocks are reported** for this action.

The action can run in [monitor mode](monitor.md) **on Linux only**, for a record with a `mode` and no `owner` or `group` that removes only execute, setuid or setgid bits. The sensor changes nothing, and watches each execution of the file, by inode, a script started through its `#!` line included. It needs the host's process events.

- An execution the new mode would refuse is a would-block with `kind: file_exec` and `would: exec_refused`. One that would run without its setuid or setgid privilege is `would: setid_dropped`. The report names the `path`, the `pid` and `ppid`, the real and effective user (`uid`, `euid`) and the command line.
- A process whose real and effective user are both root is not counted, unless the new mode leaves no execute bit at all. A process whose user could not be read is counted. The sensor does not work out which class (owner, group or others) a process falls in: when the mode clears any execute bit, every process that is not root and runs the file is counted.
- A file replaced during the window, for example by a package update, is watched again, and the window is marked as not fully observed.

A record that sets `owner` or `group` is answered `monitor_unsupported`. A record that removes a read or write permission, or a host without process events, is answered `unsupported` with `monitor_unavailable`, and so is every monitor request on a Mac.

The in-use check (`file_users`) answers yes when a process runs the file or holds it open, and on Linux also when one maps it. A path that does not exist answers no. With `when_in_use: skip`, a host that answers yes is skipped.

## Drift and removal

Drift (`host_changed`) is the file no longer as the apply left it: an administrator setting a bit back (`chmod u+s`), another mode, owner or group, the file deleted, or another file at the path, as after a package update. On a Mac, a change of the file's flags or ACL is drift too.

Removal puts back the mode, owner and group recorded before the apply, then the ACL and the file capabilities, and only on the same file. A file found as it was before the apply needs nothing. A file that is gone, is another file now, or carries a mode, owner or group that is neither the apply's nor the one before, is left alone, and the removal is answered `drift` with `host_changed`.

The sensor rolls the change back before it is uninstalled, and when the sensor is deleted. A mitigation whose expiry passes while the sensor is not running is removed when the sensor next runs.

## Limits

- It changes one file. A copy of the program elsewhere on the host keeps its own mode.
- A process that already runs the file or holds it open keeps what it has. The in-use check is what tells you a host has one.
- A process running as root can still run the file while any execute bit is left.
- A package update that replaces the file brings the package's mode back. The sensor reports drift and leaves the new file as it is.
- A path that runs through a symbolic link is refused: the record names the file by its real path.
- On a Mac, files of the system volume and files System Integrity Protection guards cannot be changed, and there is no monitor mode.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Blocking a program's writes](file-write-deny.md)
- [File read blocking](file-read-deny.md)
