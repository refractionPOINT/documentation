# Blocking a Program's Writes

The `file_write_deny` action stops one program from writing into the directories an exploit needs, and leaves the program working everywhere else. It is for flaws where a program can be tricked into writing a file in the wrong place: an archive that extracts outside its folder, a path traversal in an upload, a symlink the program follows. It works on Windows, Linux and macOS.

The standard example is CVE-2025-8088 and CVE-2025-6218. A crafted archive makes WinRAR write a file into a Startup folder, and the file runs at the next logon. Blocking WinRAR from running would stop the attack and every legitimate extraction with it. A `file_write_deny` of WinRAR into the Startup folders stops the attack and keeps WinRAR extracting.

This page covers what the action needs on each platform, what it refuses, and where it stops. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page. To block a program's children by where their file is, see [Blocking a Program's Children by Location](exec-deny-by-location.md).

## What it does

A record names a **subject**, a program, and 1 to 8 **directories**. While the mitigation is applied, the operating system refuses the subject's attempts to put a file into any of those directories, at any depth:

- create a file, or a symbolic link;
- open an existing file for writing, truncate it or replace it;
- rename a file or a directory so that it lands in a directory;
- create a hard link into a directory;
- on macOS, clone or copy a file into one.

The subject sees an ordinary "access denied" and nothing is killed. The sensor reports each refusal as an [event](#events).

The rule only takes writes away from the subject. Other programs, and the same program's reads, are untouched. It applies to a subject that is already running when the mitigation is applied, so a restart is not needed.

## A record

```yaml
version: 1
title: WinRAR may not write into Startup folders (CVE-2025-8088, CVE-2025-6218)
description: >
  Restrict how the flaw is reached: WinRAR keeps extracting everywhere else, and only its
  writes into Startup folders are refused. Both CVEs let a crafted archive place a file
  outside the extraction folder, and the attacks seen in the wild drop it into a Startup
  folder so it runs at the next logon. Not covered: a write to any other place the archive
  names, such as another autorun location.
cves: [CVE-2025-8088, CVE-2025-6218]
references:
  - https://nvd.nist.gov/vuln/detail/CVE-2025-8088
  - https://nvd.nist.gov/vuln/detail/CVE-2025-6218
platforms: [windows]
action:
  type: file_write_deny
  args:
    subject: { path: "%ProgramFiles%\\WinRAR\\WinRAR.exe" }
    directories: [ { class: startup } ]
breaks: >
  WinRAR cannot extract or save into a Startup folder. Nothing else changes.
breakage: low
expires_after: 90d
remove_when_patched: true
when_in_use: skip
enforcement: enforce
status: draft
```

A record has one subject. WinRAR ships `WinRAR.exe` and `UnRAR.exe` and installs under `%ProgramFiles%` or `%ProgramFiles(x86)%`, so covering every install takes four records. The catalog ships all four for CVE-2025-8088 and CVE-2025-6218:

| Catalog record | Subject |
| --- | --- |
| `winrar-startup-write-cve-2025-8088` | `%ProgramFiles%\WinRAR\WinRAR.exe` |
| `winrar-startup-write-cve-2025-8088-x86` | `%ProgramFiles(x86)%\WinRAR\WinRAR.exe` |
| `winrar-startup-write-cve-2025-8088-unrar` | `%ProgramFiles%\WinRAR\UnRAR.exe` |
| `winrar-startup-write-cve-2025-8088-unrar-x86` | `%ProgramFiles(x86)%\WinRAR\UnRAR.exe` |

Each refuses writes into the `startup` class. On a host, a record whose program is not there is `not_applicable` (`target_missing`) and the next record for the CVE is tried.

### The subject

Exactly one of:

| Form | Matches | Platforms |
| --- | --- | --- |
| `{path}` | The executable at that path, by file identity. | All |
| `{path, sha256}` | The same, only while the file's content is one of 1 to 16 SHA-256 values (lowercase hex). A file with other content is `not_applicable` (`target_not_vulnerable`). | All |
| `{team_id, signing_id}` | Every program whose valid code signature carries this identity, at any path. | macOS |

Every process that runs the subject file is the subject, threads included, and so is a process that was already running when the mitigation was applied. An update to the program is a new file. With `{path}`, the rule moves to the new file on the next check and keeps covering a process that still runs the old file. With `{path, sha256}`, an update to a build that is not listed is reported as patched, but while an old process still runs, the host reports `restart_needed` with its process ids instead of a clean result. When the vulnerability finding closes, the mitigation is removed, and an old process that is still running loses the rule, so restart it.

Name the program by path. Add `sha256` only to limit the rule to the vulnerable builds, and take each hash from a source you read, such as the vendor, and cite it in `references`.

What cannot be a subject:

- On Windows, anything under `%SystemRoot%`, `Windows Defender`, `Windows Defender Advanced Threat Protection` or `WindowsApps`. A Windows system binary is not a valid subject in this version.
- On Linux, the init process (`/sbin/init`, `/usr/sbin/init`, `/lib/systemd/systemd`, `/usr/lib/systemd/systemd`): refusing it a write can hang the boot.
- On macOS, a program under `/System/`, `/bin/`, `/sbin/`, `/usr/` (except `/usr/local/`), `/Library/Apple/` or `/private/var/db/`, and any program whose signature says it is an Apple platform binary (`platform_binary_protected`). A `signing_id` starting `com.apple.` is refused.
- The LimaCharlie sensor's own files and identity (`self_protected`).
- On Windows, a file with more than one hard link is refused (`target_hardlinked`): the rule follows the file, so every name would be a subject.
- A file that is not a regular file, is reached through a symbolic link or a reparse point (`symlink_in_path`), or is larger than 512 MiB when a hash is needed.

### The directories

Each entry of `directories` is either a **class** or an absolute **path**. The same entry twice is refused.

A class is a named set of places that the sensor works out on each host, so one record covers every host the same way. A class that names "each profile" or "each home" is worked out when the mitigation is applied and again on every sensor check, so an account created later is covered from the next check. A class of another platform than the record's is refused.

| Class | Platform | What it covers |
| --- | --- | --- |
| `startup` | Windows | Every Startup folder: `%ProgramData%\Microsoft\Windows\Start Menu\Programs\StartUp\`, each user profile's `AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\`, the Default profile's, a Start Menu redirected to a share, and the `Startup` and `Common Startup` folders that `HKLM` or a loaded user hive redirects under `User Shell Folders`. Any directory whose path ends `\Microsoft\Windows\Start Menu\Programs\Startup\` counts, on any volume, network volumes included. |
| `autostart` | Linux | The places that run a program without a person starting it. Cron: `/etc/crontab`, `/etc/anacrontab`, `/etc/cron.d/`, `/etc/cron.hourly/`, `/etc/cron.daily/`, `/etc/cron.weekly/`, `/etc/cron.monthly/`, `/var/spool/cron/`. systemd units: `/etc/systemd/system/`, `/etc/systemd/user/`, `/run/systemd/system/`, `/run/systemd/user/`, `/usr/lib/systemd/system/`, `/usr/lib/systemd/user/`, `/lib/systemd/system/`, `/lib/systemd/user/`, `/usr/local/lib/systemd/system/`, `/usr/local/lib/systemd/user/`. XDG: `/etc/xdg/autostart/`. Shell start-up: `/etc/profile`, `/etc/profile.d/`, `/etc/bash.bashrc`, `/etc/bashrc`, `/etc/environment`. Init: `/etc/rc.local`, `/etc/init.d/`. In each home: `.config/autostart/`, `.config/systemd/user/`, `.profile`, `.bash_profile`, `.bash_login`, `.bashrc`, `.zshrc`, `.zprofile`. |
| `launch_agents` | macOS | `/Library/LaunchAgents/`, `/Library/LaunchDaemons/`, `/private/var/root/Library/LaunchAgents/`, and `Library/LaunchAgents/` in each home. |

A member that is a single file, such as `/etc/crontab` or `.bashrc`, is covered as that file: the subject cannot create, replace, open for writing, rename onto or link onto it.

**Which homes.** On Linux, the entries of `/etc/passwd` with uid 0 or with a uid from `UID_MIN` (read from `/etc/login.defs`, 1000 by default) to 60000, whose home exists and is not `/`, plus the home of the account each running subject process runs as. A service account such as `git` is where a server's own start-up files live. On macOS, the local users with uid 501 or more whose home is under `/Users/`, plus `/private/var/root`. Up to 4,096 homes are covered per host; past that the rest are not, and the host says so (see [Limits](#limits)). An account that exists only in a directory service (LDAP, SSSD) has no home in `/etc/passwd`, so it is not covered until it has a local record.

An absolute path `directories[].path` follows the platform's path rules: on Windows a drive path (`C:\...`) or one starting `%ProgramFiles%`, `%ProgramFiles(x86)%`, `%ProgramData%`, `%SystemDrive%` or `%SystemRoot%`, ending `\`; on Linux and macOS an absolute path ending `/`. No `..`, printable ASCII only, at most 1,024 bytes. On Windows also no UNC or device paths, no `~` and no `:` after the drive letter; on Linux and macOS no `//`. One record never mixes a Windows subject with a POSIX directory.

A directory is refused when it is:

- under the sensor's own files, or on Linux and macOS exactly one of the directories that hold them: `/usr/bin/`, `/usr/local/`, `/usr/local/bin/`, `/Library/LaunchDaemons/`, `/Library/Application Support/` or `/Applications/` (`self_protected`);
- too broad (`prefix_too_broad`): on Windows a drive root, `%ProgramFiles%\`, `%SystemRoot%\`, `Users\` and similar; on Linux and macOS a directory with fewer than two components, a shared or temporary directory, or exactly one of `/usr/sbin/`, `/usr/lib/`, `/usr/share/`, `/var/lib/`, `/var/log/`, `/var/tmp/`, `/var/cache/` or `/home/`. A directory *below* one of those is fine: `/var/lib/magicinfo/webapps/` is the use case.

At the host, an absolute path with a symbolic link or reparse point in any component is refused (`symlink_in_path`). A directory that does not exist is `not_applicable` (`directory_missing`): a rule over nothing would look like protection. A class member reached through a symbolic link (`/lib/systemd/` on a host where `/lib` is a link to `/usr/lib`) is resolved to its real path when the sensor registers it, and duplicates fold into one. A member that cannot be resolved is skipped and picked up on a later check, like an absent one. Writes are judged on where they really land.

### Links and redirects

Every class member is guarded **by its own name**, whatever it points to: an unlink and re-create, a rename, a link or a symbolic link onto that name is refused. A **pointer** is anything that moves a member somewhere else: a symbolic link or junction that is the member, a link in a folder above it, or a Windows Startup redirect (a `Startup` or `Common Startup` value under `User Shell Folders`). The sensor decides whether to follow it:

- A pointer owned by root, SYSTEM or `HKLM` is followed.
- A pointer a user controls, such as a link the user owns or a value in that user's registry hive, is followed only when its target stays inside that user's own home or profile.
- A followed target is protected too, so a write through the pointer is judged where it lands. A link that is a file (`~/.bashrc` pointing to a file in the home) is guarded as that name, so the subject cannot unlink and re-create it.

A pointer that is not followed keeps its own name protected, but **a write through it is not refused**: a link `~/.config/autostart` pointing to `/var/lib/app/` leaves the subject free to write into `/var/lib/app/`. The sensor counts these and the host row says "N protected items sit behind a link or redirect the sensor did not follow: writes through them are not refused". The member's entry reports `link_not_followed`, and the evidence carries `links_not_followed`, the current number rather than a running total. These items never make a host fail verification: what is covered is enforced, and the row says what is not.

A class member that is absent is a different case: the subject cannot create files in it when it appears (see [Linux](#linux), and the exception in [Limits](#limits)). On macOS, a directory under `/System/`, `/bin/`, `/sbin/` or `/usr/` (except `/usr/local/`) answers `sip_protected`: only Apple writes there.

The record states one rule, "this program may not write under these directories". It has no "may only write under" form. Monitor mode shows what a server writes, so that you can choose directories with that evidence.

## What counts as a write

| Operation | Refused when |
| --- | --- |
| `create` | The subject makes a file or a symbolic link whose path is under a directory, or is a member itself. |
| `overwrite` | The subject opens an existing file there for writing or replaces it. |
| `truncate` | The subject truncates an existing file there. |
| `rename` | The subject renames a file, or a directory, so that it lands under a directory or becomes a member. |
| `link` | The subject makes a hard link there. |
| `symlink` | The subject creates a symbolic link there. |
| `clone`, `copy` | macOS: a clone or a copy lands there. |

The rule judges each operation on its **final target**. On Windows, a create that is redirected through a junction or symbolic link is judged again on the real path, and a short 8.3 name is judged as the long name. On Linux and macOS the rule sees the path the operating system resolved. So a link that an archive planted earlier does not let a write through.

Three more operations are refused, because each one is a single step an archive entry can drive:

- a hard link whose **source** is under a directory (a tar hard-link entry that points into the directory, then a write through the link's other name);
- an exchange rename (`RENAME_EXCHANGE` on Linux, `renamex_np` with `RENAME_SWAP` on macOS) when either side is under a directory;
- a create, link, symlink or rename whose destination **is** a member, not only under one: a directory renamed onto an absent member's own name would bring its files with it.

Not refused: creating an empty directory (anything put into it is a create under a directory and is refused), deleting or reading files, renaming a file *out of* a directory, changing attributes or permissions, and writes through a handle the subject opened before the mitigation was applied.

### Windows

The sensor's driver refuses file creates, opens for writing, renames and links in its file system filter. A subject is marked when its process is created, and the processes already running are marked at the apply, on every sensor check and after a driver reload.

### Linux

The kernel module refuses the operation through the kernel's BPF LSM hooks, or through `fmod_ret` programs on the same hooks where the BPF LSM is not active. A member that does not exist yet, such as `~/.config/autostart/` in a home that never had one, is guarded by name in its nearest existing parent. The subject can create that directory, and the directories below it, but cannot put a file into it: the guard moves down into each new directory until it reaches the member. When the sensor has no room for another guard, the operation is allowed and counted, and the entry reports `members_truncated`.

### macOS

Endpoint Security asks the sensor's system extension about each operation inside the directories, and the extension denies the subject's. Only operations inside the directories reach it, so the rest of the host's file activity is not slowed down.

## What it needs

| Platform | Needs |
| --- | --- |
| Windows | A sensor whose Windows driver includes this action, with the driver loaded, and **performance mode off**. The driver that shipped before this action does not serve it: the sensor must be one that carries the newer driver<!-- MIN_SENSOR_VERSION: Windows sensor version that ships the file-write driver; add "(sensor X.Y.Z or later)" here -->. See [Windows driver](#windows-driver) and [Performance mode](#windows-performance-mode). |
| Linux | A sensor with this action<!-- MIN_SENSOR_VERSION: first sensor version with file_write_deny, Linux -->, and a kernel where either the BPF LSM or `fmod_ret` programs on the file hooks can be attached, with BTF. The sensor tests this on the host instead of going by the kernel version, and the answer's detail names what it found ("neither the bpf LSM nor fmod_ret on security_inode_* could be attached", "no BTF"). A 5.4 kernel, for example, cannot serve it. The sensor tests the host, so an older kernel with the hooks backported, such as RHEL 8's, can. |
| macOS | A sensor with this action<!-- MIN_SENSOR_VERSION: first sensor version with file_write_deny, macOS -->, on macOS 13 or later, with the sensor's system extension approved and given Full Disk Access. |

A sensor that is too old to know the action answers `unsupported` with `action_type_unknown`. A host that cannot serve it answers `unsupported` with `write_enforcer_unavailable`, and the console shows the reason. These answers, and `file_filter_disabled` below, are not final: the engine asks the host again on a later proposal once 7 days have passed, so a host that has since been upgraded or left performance mode is not left out of the WinRAR record for good. Nothing is applied to a host that answers `unsupported`.

### Windows driver

This action needs a newer Windows driver than the one that older Windows sensors carry<!-- MIN_SENSOR_VERSION: Windows sensor version that ships the newer driver (sensor X.Y.Z or later) -->. A Windows sensor with the older driver does not fail and changes nothing. It answers the request as `unsupported` with `write_enforcer_unavailable`, and the detail says the driver does not serve it. What you see:

- The host shows as **unsupported** for the mitigation, with that reason, in the console and in the host's status. Nothing is applied, in enforce or monitor.
- The other hosts of the same record are not affected: a Linux or macOS host, or a Windows host with the newer driver, takes the rule as usual.
- The answer is not final. A sensor update that brings the newer driver is picked up at a later proposal, once 7 days have passed since the answer, with no change to the record.
- A sensor that predates the action altogether answers `unsupported` with `action_type_unknown`, as above.

### Windows performance mode

Performance mode unloads the file system filter, which would end every write rule without a sign. So the sensor treats it as a conflict and refuses to guess:

- A host in performance mode answers `unsupported` with `file_filter_disabled` ("performance mode is on: the file filter is unloaded"), and nothing is applied, in enforce or monitor.
- While the host holds a `file_write_deny` rule, the sensor refuses a command that turns performance mode on, and logs the refusal. The next list from the host carries when it happened (`perf_mode_refused_at`).
- If the filter is unloaded anyway, the host is reported as not verified (`write_enforcer_unavailable`), and a monitoring host's window is `incomplete` (`file_filter_unregistered`).

## Monitor mode

`file_write_deny` can be monitored on all three platforms. On macOS it and [`file_read_deny`](file-read-deny.md) are the **only** types with monitor mode: the other macOS types, including macOS `exec_deny`, answer a monitor request with `monitor_unavailable` or `monitor_unsupported` and must be enforced. A record that does not set `enforcement` monitors, as every monitorable type does. See [Monitor mode](monitor.md) for how to read the result.

In monitor mode the operation goes ahead and the sensor reports a **would-block** for each operation that an enforced rule would have refused. A Mac reports it like the other platforms: the same `mitigation.would_block` event and the same monitor window and result. The kind is `file_write`. The culprit of a would-block is the program that wrote, with its user, and the target is the file.

A monitor window is `incomplete` when, during it, the enforcement point was not there (the Windows filter was unloaded, the Linux programs were detached, the macOS client stopped), when any write was let through unjudged (see [Limits](#limits)), or when the entry reported `members_truncated`. An operation that the judge could not resolve might have been a would-block, so the window says so.

**Run a test** is not available for `file_write_deny`: a test would have to write as the subject. The read-back of the host, described below, is what confirms the rule.

## Verification

The sensor reads the host back after the apply and on every check, and confirms: the rule is present, the enforcement point is available, and the subject's file key is current. For a macOS `{team_id, signing_id}` subject there is no file key, so only the first two are checked. Only then is the host mitigated. Working out new members, a new key after an update, or an account created later is not drift: the sensor re-asserts the rule and reports it.

What the host shows when the read-back is not a clean pass:

| What the sensor reports | What the host shows |
| --- | --- |
| Counts of writes let through unjudged, `members_truncated`, or protected items behind a link that was not followed (`links_not_followed`) | Still **mitigated**. The row says what is not covered: "N writes were let through unjudged since the rule was applied", the class has more members than the sensor covers, "N protected items sit behind a link or redirect the sensor did not follow: writes through them are not refused". See [Links and redirects](#links-and-redirects) and [Limits](#limits). |
| On a host that already holds the rule, the enforcement point is not there (`write_enforcer_unavailable`, `file_filter_disabled`) | **Applied, not confirmed**. It is not counted as mitigated until a later check confirms it. |
| Windows only: a running copy of the program could not be marked, because the driver's table of marked processes (3,072 entries) was full (`host_write_failed`, with `subject_unmarked`) | **Applied, not confirmed**, with the words "a running copy of the program could not be watched because the sensor's table was full; it is checked again". The rule is live and no failure event is emitted. The extension asks the host again, and the check that confirms it marks the host verified. |
| Any other `host_write_failed` | **Failed** (`verify_failed`) when it comes in reply to the apply, and **applied, not confirmed** when it comes on a later check. |

## Events

An enforced rule emits `mitigation.blocked`. Its `sensor` field holds the sensor's report: `kind: file_write`, the `operation` (`create`, `overwrite`, `rename`, `link`, `symlink`, `truncate`, `clone` or `copy`), the subject's `image` and user, the `target_path` written and, when the directory came from a class, `member_class`. A monitor rule emits `mitigation.would_block`, whose `culprit` has `kind: file_write`, the program as `process_path`, its `user`, and the file as `target`. Neither carries file content or a command line.

The sensor folds repeats: one report per mitigation, process, operation and directory for 60 seconds. An archive that drops 40 files into a Startup folder is one event with `denials: 40`. At most 8 denials per rule per second are queued on the host, and the sensor sends at most 10 events per mitigation per minute and says when it suppressed some. See [Events](events.md).

## Limits

Write these into a record's `breaks` or description when they matter:

- **Children of the subject are not covered.** A helper program the subject starts writes freely. Use [a child-by-location exec deny](exec-deny-by-location.md) or an exec deny of the helper when the flaw is reached through one.
- **Multi-step folder swaps by code that is already running are out of scope.** The rule defends against a single write that the program can be made to do: path traversal, zip slip, a symlink or hard link in an archive. A subject that already runs an attacker's code can rename a directory away and put a prepared one in its place, set a reparse point on a directory, or mount over it. Code execution beats the rule that way, as it can by starting a child process. No ancestor of a covered directory is guarded, so renaming or deleting a directory above it is allowed. For the same reason, a prepared directory renamed onto the name of an absent folder *above* a covered one (a tree renamed to `~/.config` while it does not exist) is allowed on every platform, and its files arrive in that one rename. A rename onto the covered member's own name is refused.
- **A link or redirect the sensor did not follow is not a protected path.** The link's own name is guarded, but a write through it lands outside the protection (see [Links and redirects](#links-and-redirects)).
- **A handle opened before the apply keeps working** until it is closed.
- **Windows:** an open by file id with write intent is let through and counted, because its name is not known at that point. A directory reached through a loopback UNC path or an administrative share (`\\localhost\C$\...`, `\\127.0.0.1\C$\...`) is not matched by an absolute path: a write through an administrative share to the host itself is judged on its share name, not on the path behind it. The `startup` class does match it. A running copy of the subject that finds no room in the driver's table of marked processes (3,072 entries) is not judged until it is marked; the host shows "applied, not confirmed" meanwhile (see [Verification](#verification)). A redirected Startup folder is read from the user hives that are loaded at the check, so an account that has not logged on since the sensor started is covered by the `startup` class's name match, not by its redirect, until it logs on.
- **Linux:** a call that the kernel preempts under `fmod_ret` can be skipped, and is counted. A directory another program renames onto an absent member's name is guarded from the next check, not at once. Paths are the host's paths: a program or a directory that exists only inside a container is not covered. A subject whose path is a container's binary reports `target_missing`.
- **macOS:** needs macOS 13 or later. Homes come from the local user records, so an account that exists only in a directory service is not covered until it has a local record.
- **Counts and sizes:** at most 64 `file_write_deny` and [`file_read_deny`](file-read-deny.md) rules per sensor, counted together (a rule past that is `failed` with `host_write_failed`, and the detail says the limit was reached), 32 file keys per rule (a subject with more links or images is `refused` with `subject_too_many_keys`), 8 directory entries per record, and after a class is expanded 64 directories per rule on Windows and macOS. On Linux the sensor has room for 1,024 registered directories and files plus 4,096 name guards (member files and absent directories), per sensor. Per-home members cover up to 4,096 homes per host. A rule past a limit covers the first members in the order of the class table and reports `members_truncated`.

### Writes let through unjudged

The sensor never waits for its own process and never blocks the host to decide. When it cannot judge an operation of the subject, it lets it through and counts it. The host's evidence lists each count since the rule was added, and the console says "N writes let through unjudged":

| Counter | When |
| --- | --- |
| `name_unresolved` | The file name could not be read (Windows), or macOS marked the path as truncated. |
| `path_too_long` | The path is longer than the judge's buffer: 32,767 characters on Windows, 4,096 bytes elsewhere. |
| `walk_truncated` | Linux: the path has more than 64 parent directories. |
| `hook_skipped` | Linux, `fmod_ret` only: the call was skipped under preemption. |
| `open_by_id` | Windows: an open by file id with write intent. |

These counts, `members_truncated` and `links_not_followed` never make a host fail verification: what is covered is enforced, and the counts say what is not. The counts and `members_truncated` make a monitor window `incomplete`.

## Writing a record for it

`validate` returns two warnings that relate to this action:

- `write_deny_shared_runtime`: the subject is an interpreter or runtime (`java`, `javaw`, `python`, `python3` and other `python*` names, `node`, `perl`, `ruby`, `php*`, `dotnet`, `pwsh`, `powershell`, `sh`, `bash`, `cmd`). Every program that runtime runs is the subject, so the rule is wider than it looks.
- `catalog_has_narrower`: an exec deny of a whole program, when the catalog has a `file_write_deny` for one of the same CVEs. For a flaw that makes a program write where it should not, deny that program's writes into the directories the exploit needs before you deny the program.

When the [AI agent](ai-drafting.md#how-the-ai-chooses-a-mitigation) drafts a record for a write-shaped CVE, it prefers this action to an exec deny of the program, and says in the description that children are not covered when the product writes through a helper.

## Reference

| Item | Details |
| --- | --- |
| `action.type` | `file_write_deny`. One type on every platform. |
| `action.args` | `subject` and `directories`, nothing else. |
| `subject` | `{path}`, `{path, sha256}` (1 to 16 values), or on macOS `{team_id, signing_id}`. |
| `directories` | 1 to 8 entries, each `{class}` or `{path}`. |
| Classes | `startup` (Windows), `autostart` (Linux), `launch_agents` (macOS). |
| Monitorable | Yes, on Windows, Linux and macOS (on macOS, only this type and `file_read_deny` are). |
| Run a test | No. |
| In-use check | None: `when_in_use: skip` never skips a host where the subject runs, which is the host that needs the rule. |
| Host reasons | `target_missing`, `target_not_vulnerable`, `target_not_regular`, `target_too_large`, `target_hardlinked`, `symlink_in_path`, `directory_missing`, `subject_too_many_keys`, `platform_binary_protected`, `sip_protected`, `self_protected`, `write_enforcer_unavailable`, `file_filter_disabled`, `platform_unsupported`, `host_write_failed` (Windows, `subject_unmarked`; on every platform, a rule past the 64-rule limit). |
| Host row coverage | `fail_open` (writes let through unjudged), `members_truncated`, `links_not_followed`. |
| Request refusals | `action_args_invalid`, `path_not_absolute`, `path_traversal`, `prefix_too_broad`, `self_protected`. |
| Incomplete reasons | `file_filter_unregistered`, `write_enforcer_lost`, `judge_fail_open`, `members_truncated`. |
| Events | `mitigation.blocked` and `mitigation.would_block`, `kind: file_write`. |
