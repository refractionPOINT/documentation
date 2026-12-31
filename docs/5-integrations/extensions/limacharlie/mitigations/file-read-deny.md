# File Read Blocking

The `file_read_deny` action stops one program from opening files under the directories you name for reading. The program keeps running; only its reads of those directories are refused. Use it for a flaw that lets a program read files it should not: path traversal, a symlink followed inside an archive or a checkout, an XML entity or a `file://` fetch that reads a local file.

It works on Linux, macOS and Windows. It is the read counterpart of the file write blocking action (`file_write_deny`), and the two share how a program and its directories are named. It needs sensor version 5.6.0 or later. On Windows it also needs driver 5.6.0, which ships with that sensor. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: file_read_deny
  args:
    subject: {path: /usr/sbin/apache2}     # the program that may not read
    directories: [{class: credentials}]    # or absolute directories
    callers: non_root                      # Linux and macOS only: all (default) or non_root
```

- `subject` is exactly one of:
  - `{path}`: the executable at that path, identified by the file itself. A new version of the file at the same path is picked up on the sensor's next regular check, and processes already running the old file stay covered.
  - `{path, sha256}`: the same, but only while the file's content is one of 1 to 16 listed SHA-256 values (lowercase hex).
  - `{team_id, signing_id}` (macOS only): every program whose valid code signature carries this identity.

  For `path` subjects, the path is absolute, has no `..` or `//`, and is at most 1,024 bytes: a Windows path (a drive path, ending `.exe`) on a Windows record, a POSIX path elsewhere. The file must exist and be a regular file; on Windows it must also have exactly one hard link. Processes already running at apply time are covered; their children are not. The sensor's own files and, on Linux, `init` and `systemd` are refused as subjects.
- `directories` holds 1 to 8 distinct entries, each exactly one of `{class: <name>}` or `{path: <directory>}`. A path directory ends in the platform's separator (`/` or `\`), is absolute, and may not hold the sensor's own files. The directory must exist (`directory_missing` otherwise) and have no symlink or reparse point in its path. A class is resolved by the sensor on the host and again on every regular check, so an account created later is covered from the next check. A class of another platform is refused.
- `callers: non_root` exempts a subject process only when both its real and effective user ids are 0. A server's root parent process, which reads its own certificates at start and at every reload, keeps working, while the workers that serve requests (and where a path traversal reads) are refused. A setuid-root program that a user runs (real user not root, effective user root) is still refused, on Linux and macOS. On a Windows record `callers` is refused.
- A program that must be refused for both reading and writing a directory takes two records, one of each type. A read record never refuses a write, and a write record never refuses a read. A read record does refuse a rename of a protected file: see [What is refused](#what-is-refused).

### Classes

Two classes are for reading only:

- `credentials`: the places a program with a read flaw goes after.
  - Linux: `/etc/shadow`, `/etc/gshadow`, `/etc/sudoers`, `/etc/sudoers.d/`, the host keys `/etc/ssh/ssh_host_*_key`, and in each home `.ssh/`, `.gnupg/`, `.aws/`, `.azure/`, `.config/gcloud/`, `.kube/`, `.docker/config.json`, `.netrc`, `.pgpass` and `.git-credentials`.
  - macOS: `/private/etc/master.passwd`, `/private/etc/sudoers`, `/private/etc/sudoers.d/`, the host keys `/private/etc/ssh/ssh_host_*_key`, `/Library/Keychains/`, and in each home `Library/Keychains/` and the same entries as on Linux.
  - Windows: the `SAM`, `SECURITY` and `SYSTEM` registry hive files, `RegBack\`, `%ProgramData%\ssh\`, and in each profile `.ssh\`, `.aws\`, `.azure\`, `.kube\`, `.docker\config.json` and the `Credentials` and `Protect` folders under `AppData`.
- `tls_private_keys` (Linux only): `/etc/ssl/private/`, `/etc/pki/tls/private/` and `/etc/letsencrypt/archive/`.

The classes `startup`, `autostart` and `launch_agents` are write targets and are refused in a read record.

### What a record may not name

- A directory that holds the subject's own program is refused ("the directory holds the program itself"). On Linux, a library load opens the file for reading, so a subject whose own libraries are under a denied directory would break.
- On Linux and macOS, these directories exactly are refused as too broad, because the subject's own program, libraries and configuration live there: `/etc/`, `/bin/`, `/sbin/`, `/lib/`, `/lib64/`, `/usr/lib64/`, `/usr/libexec/`, `/opt/` and `/srv/`. On macOS also `/private/etc/`, `/private/var/` and `/Library/`. A directory below one of them is fine, for example `/etc/myapp/secrets/`.
- A directory under `/proc/`, `/sys/` or `/dev/`: these are not files on a disk.
- A subject that is a script (its file starts with `#!`). The kernel sees the interpreter as the program that reads, so the rule would protect nothing. The sensor refuses it and names the interpreter. A record that names a shared interpreter (a shell, Python, Perl) as the subject also draws the validation warning `read_deny_shared_runtime`, because every script that interpreter runs would be refused.
- On Windows, a subject under the system directory, with one exception: the IIS worker process, so that a record can protect a server that runs there. Write it as `%SystemRoot%\System32\inetsrv\w3wp.exe`, or `%SystemRoot%\SysWOW64\inetsrv\w3wp.exe` for the 32-bit worker.

## What is refused

For the subject, on a file under one of the directories (at any depth) or on a named file:

| Operation | What the sensor refuses |
| --- | --- |
| `read` | Opening an existing file for reading. The caller gets "access denied" (Linux, Windows) or "operation not permitted" (macOS). |
| `copy` | Copying or cloning a file from the directories (macOS). On Linux and Windows a copy opens its source for reading, so it is a `read`. |
| `link` | Making a hard link whose source is a file under the directories (all three platforms; on macOS a clone is refused as a `copy`). |
| `link` (a rename) | Renaming or moving a file under the directories to a name outside them, because the subject could then read it under the new name (all three platforms). On Linux and Windows a rename that stays inside the directories is refused as well. The event reports a refused rename as `operation: link`. |

Names are matched after the system has resolved them. A `..` segment, a doubled `/`, case differences, Windows short names, and a symlink or junction all land on the member and are refused. On Linux, a named file is registered by its identity and by its place in its directory, so it keeps matching after a program replaces it by renaming a new file over it, as `passwd` does for `/etc/shadow`.

On Windows, a file reached through a volume snapshot (the path used to read `SAM` from a shadow copy) or through a share of the host itself (`\\localhost\C$`, the host's own name or address, a custom share) is refused as well. The same applies to `file_write_deny`. This needs a driver that judges those names; with an older driver the sensor answers that it cannot enforce the rule rather than apply half of it.

## Limits

Listing a directory still shows the names in it, and a file's size and times can still be read. The rule does not cover:

- A file the subject opened **before** the rule was applied: it keeps reading through that handle.
- A **child** of the subject: it reads freely. A subject that runs attacker code and asks another process to read for it is out of scope.
- A hard link to a file in a directory that **another program** made outside it: the subject reads it under its outside name. On Linux, a link to a named file is still refused.
- `/proc`, `/sys` and `/dev`, raw disks, and file system snapshots (btrfs, LVM, APFS), which are other files.
- On Linux, an `open_by_handle_at` open of a file that has been disconnected from its directory. It is let through and counted.
- A Windows host in performance mode cannot take the rule.

The subject's own libraries and configuration must not be under the denied directories. When the sensor audits a host, it lists a running subject that maps a file under a denied directory (for example a library or a CA bundle) with the warning `read_deny_subject_maps_member`: the subject would fail at its next start or TLS call. Run the record in [monitor mode](monitor.md) first. A program that reads a file it should not fails visibly, so the monitor shows it before you enforce.

A sensor holds at most 64 `file_read_deny` and `file_write_deny` rules, counted together. A rule past that is `failed` with `host_write_failed`, and the detail says the limit was reached.

## Where the sensor cannot enforce

The sensor answers `unsupported` with `read_enforcer_unavailable` when the host's enforcer does not judge reads: an older sensor or kernel component, a Windows driver without the read support, or a Windows driver that does not judge snapshot and share names. Nothing is written. The mitigation is not counted as applied, and the sensor is asked again after 7 days.

## Monitor mode and blocks

`file_read_deny` can run in [monitor mode](monitor.md) on all three platforms. In monitor mode the sensor refuses nothing and reports each read it would have refused. The window is incomplete when the sensor lost operations or could not resolve a name.

A refused read, and a would-block, are reported as a [`mitigation.blocked` or `mitigation.would_block` event](events.md) with `kind: file_read`, the `operation` (`read`, `copy` or `link`; a rename is reported as `link`) and the `target_path` of the file. The culprit is the subject program and the directory, never the file read.

## Cost

A host with no read rule pays nothing more than before. With read rules, a process that no rule names pays one lookup per open (on Linux a few hundred nanoseconds; on Windows no measurable cost), and a subject's judged open costs a few microseconds more. On macOS the sensor's extension judges opens under a denied directory, and it remembers that a program no rule names is allowed, so programs not named in a rule are not slowed in the protected folders. The subject's own first open of a file costs tens of microseconds more. Keep the directories narrow all the same: a directory of heavy use such as a keychain folder is the busiest for the subject.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
