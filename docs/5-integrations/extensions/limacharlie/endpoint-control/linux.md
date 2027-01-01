# Programs on Linux

## Overview

On Linux, [Endpoint Control](../endpoint-control.md) uses the same policies, rules, modes and events as on Windows and macOS. Controlling programs needs endpoint agent **5.4.4** or later: an older Linux sensor ignores that part of the policy. This page covers what is different on Linux for programs: how the sensor enforces, what a host needs, what stands in for code signatures, the limits, and how to check a host before you roll out. For connections on Linux, see [Network](network.md#platform-support).

- The sensor is the enforcement point. It asks the kernel to be consulted before a program file is opened for execution and answers allow or deny. There is no kernel module and no driver.
- Linux programs carry no code signature. OS vendor trust comes from the package manager instead: a file counts as the vendor's own when a package signed by the distribution owns it and its content still matches what the package installed.
- The policy applies to program files: executables, the dynamic loader, and script files started through `#!`.

## Requirements

- Endpoint agent **5.4.4** or later, installed as the service, so that it runs as root. See [Linux installation](../../../../2-sensors-deployment/endpoint-agent/linux/installation.md).
- Kernel **5.0** or later, built with `CONFIG_FANOTIFY_ACCESS_PERMISSIONS`. Every mainstream distribution kernel released since 2019 has it. A host on an older kernel, such as the 3.10 kernel of RHEL and CentOS 7, cannot enforce. Give it a policy with `mode: audit`: it then reports would-be blocks. In `rehearsal` or `enforcing` it blocks nothing and reports no executions.
- `CAP_SYS_ADMIN` in the initial user namespace. The service install has it. A sensor running in a container, or under a service unit that drops capabilities, cannot take exec permission events.
- `dpkg` (Debian, Ubuntu) or `rpm` (Red Hat Enterprise Linux, Fedora, CentOS, Rocky Linux, AlmaLinux, Amazon Linux, Oracle Linux, SUSE, openSUSE) for OS vendor trust. On a host with neither, nothing is vendor trusted. An enforcing policy that blocks by default then [runs in rehearsal](#when-the-host-has-no-package-information) instead. To enforce on such a host, use `default: allow` and block what you don't want.
- The extension and the rest of the [requirements](../endpoint-control.md#requirements).

A policy without `platforms` covers Linux too. To leave Linux out, write `platforms: [windows, macos]`.

Program control on Linux has been exercised on Ubuntu 20.04, 24.04 and 26.04, Oracle Linux 9 and Fedora 45. On CentOS 7 the sensor reports but cannot enforce.

## How it works on Linux

The sensor places a fanotify exec-permission mark on every mounted filesystem it can see. From then on the kernel pauses each `execve` until the sensor has answered for the file being opened. The sensor judges the file in the [usual order](decisions.md#programs), with package provenance in the place of OS vendor trust, and answers. A blocked execution fails with `Operation not permitted` before any of its code runs. An allowed one proceeds; the round trip is well under a millisecond for a path or vendor decision.

Points worth knowing:

- **Every filesystem on the host is covered, as it appears.** The sensor re-reads the mount table when it changes, so a filesystem mounted after the sensor started is marked within a few seconds. Pseudo filesystems (`proc`, `sysfs`, `cgroup`, `devpts` and the like), every FUSE filesystem and `overlay` (container images, see [Containers](#containers)) are left unmarked on purpose.
- **Private mount namespaces are covered too.** The mark is placed on each filesystem, not on one view of it, so it follows a process into a mount namespace of its own: a systemd service with `PrivateTmp` or `ProtectSystem`, a program started with `unshare -m`, or a container running a program from a host volume. The policy judges those executions like any other.
- **A decision has a budget** of 1.5 seconds, which hashing a large file from a slow disk can exceed. With endpoint agent **5.6.0** and later, the sensor then answers with the decision it can reach [without the hash](programs.md#programs-the-sensor-cannot-hash): when the policy blocks by default, a program that only its hash could have allowed is refused with reason `13`. Otherwise the execution is allowed, and anything the sensor then reports about it shows `APP_CONTROL_IS_ENFORCED` `0`.
- **Interpreters and scripts.** The dynamic loader (`ld-linux-x86-64.so.2`) is opened for execution by the kernel for every dynamically linked program, so it is judged like any program and must be allowed. A script started directly, through its `#!` line, is judged as a file. In an enforcing policy, a refused script fails with `bad interpreter: Operation not permitted`: the script file is refused, not the interpreter. A script read by an interpreter from standard input or passed with `-c` is not, because no file is opened for execution. With endpoint agent **5.6.0** and later, `audit` also reports the `#!` scripts that `enforcing` would block. Older sensors judge only the interpreter in `audit`, so do not rely on their reports to find the scripts you need to allow.
- **Lineage.** Trusted installers work as on the other platforms. On Linux the sensor also looks through subshells and pipelines, which fork without executing a file, so a command started from `$( )` inside a package maintainer script still inherits the installer's trust.
- **The sensor's own commands are not judged.** Programs the sensor starts itself, such as a `run` task sent from the cloud, run without a verdict.

!!! warning "Fail-open"
    The sensor is the only enforcement point. When the sensor is not running, the kernel releases every pending execution and every program runs. A sensor restart, and the sensor's own module upgrades, pause enforcement for about two seconds each. Nothing on the host can block while the sensor is down. Ubuntu's `needrestart` restarts the sensor after an `apt install`, which opens the same two-second window.

## Rules on Linux

| In a rule | On Linux |
| --- | --- |
| `path` | Matches. A value ending in `/` matches every file under that directory. Matching is case-insensitive for ASCII characters, as on the other platforms. |
| `sha256` | Matches, when the sensor [can hash the file](programs.md#programs-the-sensor-cannot-hash). |
| `signer`, `signing_id`, `signer_root` | Never match. A Linux file carries no signature, so an app named this way is simply never found on a Linux host. |
| `trusted_installer` | Works, with the app named by `path`. |

Two things about paths:

- **The file that was opened is what is judged.** A program started through a symbolic link is judged under the link's target. Name real files in rules. On Fedora, `dnf` is a link to `/usr/bin/dnf5`; on RHEL 9 and its derivatives, `dnf` and `yum` are links to `/usr/bin/dnf-3`.
- **A path rule that allows a directory allows whatever can be written into it.** Keep path allows to directories only root can change, such as `/usr/local/bin/` or `/opt/<vendor>/`, never to `/tmp/`, `/home/` or `/var/tmp/`.

### Package managers as trusted installers

When the policy blocks by default, package installation and upgrades need the package manager named as a [trusted installer](rules.md#trusted-installers), because the maintainer scripts a package runs are written to temporary locations at install time and belong to no package: `dpkg` runs them from `/var/lib/dpkg/tmp.ci/`, `rpm` writes each scriptlet to `/var/tmp/` and runs it with the shell. Without the rule, the sensor refuses the first maintainer script and the install fails half way.

One rule can name all the package manager binaries on your hosts. A path that a host doesn't have does no harm.

| Distribution family | Package manager binaries |
| --- | --- |
| Debian, Ubuntu | `/usr/bin/apt`, `/usr/bin/apt-get`, `/usr/bin/dpkg` |
| RHEL 8 and 9 and derivatives, Oracle Linux, Amazon Linux 2023 | `/usr/bin/rpm`, `/usr/bin/dnf-3`, `/usr/bin/microdnf` when present |
| Fedora 41 and later | `/usr/bin/rpm`, `/usr/bin/dnf5`, `/usr/bin/dnf-3` when present |

For Debian and Ubuntu, saved as `apt-dpkg.yaml`:

```yaml
apps:
  - path: /usr/bin/apt
  - path: /usr/bin/apt-get
  - path: /usr/bin/dpkg
trusted_installer: true
policies: [linux-servers]
```

Put the names of your normal Linux policies in `policies`, and leave out `lockdown`. Without `policies`, the rule also counts during a [lockdown](lockdown.md#what-keeps-running), and whatever the package manager starts or wrote could run then.

```bash
limacharlie endpoint-control rule set --key apt-dpkg --input-file apt-dpkg.yaml --enabled
```

The rule needs no `run: allow`, because the distribution owns these files and vendor trust already lets them run. `apt` and `apt-get` are named as installers because they run the packages' configuration scripts, through `dpkg-preconfigure` and debconf, before `dpkg` is involved. The three together are the set the Debian and Ubuntu upgrades were verified with. You can name any other installer you rely on the same way, such as a configuration-management agent or `pip`. It is then [trusted as broadly](programs.md#self-updating-software-and-trusted-installers).

## OS vendor trust: package provenance

With `trust_os_vendor: true`, the sensor builds an index of every file the host's packages installed, with the digest each package recorded, and treats a file as the vendor's own when all of the following hold:

1. A package owns the file's path.
2. The package is a **platform** package.
3. The file's content still matches the digest the package recorded for it.

What makes a package a platform package:

- **rpm.** The package header is signed by a key whose owner address belongs to the distribution: `redhat.com`, `fedoraproject.org`, `centos.org`, `rockylinux.org`, `resf.org`, `almalinux.org`, `amazon.com`, `oracle.com`, `suse.com`, `suse.de` or `opensuse.org`. The sensor reads the keys from `/etc/pki/rpm-gpg` and from the `gpg-pubkey` packages the host has imported. With endpoint agent **5.6.0** and later, it also reads `/usr/share/pki/rpm-gpg`, where a fresh Fedora 45 install keeps them. Older sensors find no platform package on such a host.
- **dpkg.** No signature survives installation, so the archive's own claim stands in. A package counts when its maintainer address is at `ubuntu.com`, `canonical.com` or `debian.org`, or when the installed version is listed in an apt index whose release file names the distribution as its origin. The second test goes stale on a host that has not run `apt update` in a long time.

With endpoint agent **5.6.0** and later, large package files, such as a distribution's Docker engine binary, are vendor trusted too: the sensor hashes a package's files up to 1 GiB. Older sensors do not vendor-trust a file over 50 MiB.

Vendor trust therefore does not cover:

- **Third-party packages**, even when they came from a signed repository: Docker, Google Chrome, Microsoft, HashiCorp and other vendor repositories, EPEL, and anything built locally. Allow them by `path` or `sha256`.
- **Snaps, Flatpaks and AppImages.** Their programs are not part of a package the distribution signed. A snap or Flatpak needs a path allow for its store (`/snap/`, `/var/lib/flatpak/`). An AppImage mounts itself through FUSE, so its inner programs are never judged at all; only the AppImage file itself is.
- **Executable configuration files that were edited.** The scripts that Debian and Ubuntu packages ship as `conffiles`, such as those in `/etc/update-motd.d/` or `/etc/cron.daily/`, are vendor trusted like any other packaged file while their content matches the digest dpkg recorded for them. One that an administrator has changed no longer matches. Allow that file by `path` or `sha256`, not its whole directory.

### Package upgrades

The index is rebuilt within about two seconds of a change to the package database, and the sensor knows when a transaction is in progress. During that window, a file a platform package owns, whose content no longer matches the index, is **allowed** rather than refused, and reported as `APP_CONTROL_UNRESOLVED` with reason `52`. That is what lets `glibc`, `systemd` and `coreutils` be replaced in an enforcing policy without refusing the system's own loader. Process 1 is never denied on any policy, and is reported with reason `53` when it would have been.

### When the host has no package information

On Linux, OS vendor trust comes entirely from the package index. If the index lists no platform package at all, for example on a host with neither `dpkg` nor `rpm`, or one whose package database the sensor cannot read, an enforcing policy that blocks by default would refuse every program the operating system ships, `sshd` and systemd's own helpers included.

So the sensor does not enforce such a policy there. It runs the policy in `rehearsal`: every execution is judged and reported, and nothing is refused. It returns to enforcing as soon as the index lists platform packages.

You can see this state in the host's `APP_CONTROL_STATUS`: `APP_CONTROL_MODE` reads `2` (rehearsal), and `APP_CONTROL_DEGRADED` has bit `0x400` set (see the [EDR events reference](../../../../8-reference/edr-events.md#app_control_policy_rep)).

This applies only when the index lists no platform package at all. On a host where some packages are recognized and others are not, the policy enforces, and programs from the unrecognized packages are refused unless a rule allows them.

## Programs that are already running

[`on_enable`](programs.md#programs-that-are-already-running) works as on the other platforms. On Linux, `terminate` never stops process 1 or 2, a kernel thread, or the sensor itself. With endpoint agent **5.6.0** and later, the sensor does not report its own process as `APP_CONTROL_RESIDENT`. A program refused only because no rule matched it, when the policy has trusted installers, is reported and left running.

## Containers

Programs in a container's image run without being judged, whatever the policy. The policy still applies to everything else a container runs.

| What a container runs | Judged |
| --- | --- |
| A program from the container's image, started by Docker, podman, containerd or CRI-O running as root | No. It runs, and no event is reported for it. |
| A file written inside the container at runtime, such as a binary dropped into its `/tmp` | Yes, under the host path of the container's writable layer. |
| A program on a host volume mounted into the container | Yes, under its host path. |
| A program in a rootless container (podman or Docker run by an unprivileged user) | Yes, under the host path of its layer. |

The sensor recognizes a program as an image's when the file is in a read-only layer of an overlay mounted in the host's own mount namespace, and every layer of that overlay is a directory that only root can change. The container runtimes running as root set up their storage that way. A rootless container's overlay is mounted inside a user namespace, where an unprivileged user could put anything in its layers, so it gets no such trust. The same goes for an overlay that root mounts inside a private namespace of its own.

Points worth knowing:

- **The image is trusted as a whole.** A malicious image runs, so control what images your hosts can pull, through your registry and runtime configuration.
- **When the policy blocks by default, rootless containers need rules.** Their programs belong to no host package, so they are refused unless a `path` or `sha256` rule allows them.
- **On older kernels, executions through an overlay are not reported to the sensor at all.** The 6 series kernels report them; the 5.4 kernel of Ubuntu 20.04 does not. On such a host, nothing a container runs from its own filesystem is judged, including files written at runtime. Programs on host volumes are still judged.

## Limitations

- **Program files only.** Shared libraries, `LD_PRELOAD`, `dlopen`, scripts fed to an interpreter from standard input or `-c`, and programs executed from memory (`memfd_create`) are not controlled.
- **No signatures.** `signer`, `signing_id` and `signer_root` rules never match. Third-party software has no durable identity on Linux, so it is allowed by path, with the exposure a path rule carries, or by hash, with the maintenance a hash rule carries.
- **FUSE filesystems are not covered.** Programs under `sshfs`, `gvfs`, AppImage mounts and other FUSE filesystems run unjudged and unreported.
- **Container images are trusted as a whole.** Programs from an image run unjudged and unreported; see [Containers](#containers). On older kernels, such as Ubuntu 20.04's 5.4, nothing a container runs from its own filesystem is judged.
- **Network filesystems are judged but never cached.** A program on NFS, CIFS or 9p is hashed on every execution when the policy needs its digest.
- **No user notification.** The policy's user notification and tray icon settings have no effect on Linux.
- **Fail-open while the sensor is down**, as described above.

## Events on Linux

The events are the ones described in [Read what would be blocked](programs.md#read-what-would-be-blocked) and in the [EDR events reference](../../../../8-reference/edr-events.md#app_control_denied), with these differences:

- `APP_CONTROL_SIGNER`, `APP_CONTROL_SIGNING_ID`, the thumbprints and the application identity fields are absent.
- `APP_CONTROL_SIGNATURE_STATUS` is present and is `2` (unsigned), because a Linux file carries no signature.
- `APP_CONTROL_VENDOR_TRUSTED` is `1` when package provenance vouched for the file.
- `HASH` is the file's SHA-256.
- `FILE_PATH` is the path of the file that was opened, after symbolic links.

- `APP_CONTROL_REASON` can be `12`: no rule matched, and the sensor could not verify the program's path. It happens when a process in a mount namespace of its own runs a file the host cannot name. `FILE_PATH` is then the name that process used, and no path rule can match it.
- `APP_CONTROL_REASON` can be `13`: nothing allowed the program, and [the sensor could not hash it](programs.md#programs-the-sensor-cannot-hash).
- With endpoint agent **5.6.0** and later, a refused execution carries the user (`USER_ID`) and the launching process (`PARENT`, with its path), even when the launcher exits right away.

Every Linux sensor also reports what its host can do, with or without a policy, in the `APP_CONTROL_HOST` sequence of `APP_CONTROL_STATUS`. It is sent in each `SYNC` and in the reply to the [`app_control_policy`](../../../../8-reference/endpoint-commands.md#app_control_policy) command:

| Field | Meaning |
| --- | --- |
| `APP_CONTROL_HOST_EXEC_HOOK` | `1` when the kernel delivers exec permission events and the sensor may take them. A host that reports `0` cannot enforce. |
| `APP_CONTROL_HOST_PRIVILEGED` | `1` when the sensor holds `CAP_SYS_ADMIN`. |
| `APP_CONTROL_HOST_BPF_LSM` | `1` when `bpf` is in the kernel's active LSM list. Informational. |
| `APP_CONTROL_HOST_MOUNTS_MARKED` | Mounts covered on the last pass over the mount table. |
| `APP_CONTROL_HOST_MOUNTS_SKIPPED` | Mounts left uncovered on purpose: pseudo filesystems, FUSE filesystems and `overlay` (container images). Grows with the number of running containers. |
| `APP_CONTROL_HOST_MOUNTS_FAILED` | Mounts the sensor tried to cover and could not. |
| `APP_CONTROL_HOST_ERROR` | The operating system's error text when the hook is unavailable. |
| `APP_CONTROL_HOST_KERNEL` | The kernel release, as `uname -r` reports it. |

## Observations on Linux

[Observations](observations.md) list Linux programs beside the others. Filter by platform to see only those. A row is one file content, so the same program on every server is one row, and its next version is a new one.

When you allow a Linux program, the rule is chosen in this order:

1. **The exact path**, when only root can write to the location by default. The rule keeps working when a package upgrade replaces the file.
2. **The SHA-256**, for everything else. It allows that content wherever it is. The next version of the program needs a rule of its own, and the plan says so.

`signer`, `signing_id` and `signer_root` are never offered for a program seen only on Linux, because its file carries no signature.

A path rule is accepted for a file under `/usr` (`/usr/local` included), `/bin`, `/sbin`, `/lib`, `/lib64` and `/opt`, for the directories of `/etc` where distributions ship scripts, such as `/etc/cron.daily/` and `/etc/update-motd.d/`, and for package scripts in `/var/lib/dpkg/info/`. It is refused for:

- **Anywhere else**: `/home`, `/root`, `/tmp`, `/var/tmp`, `/dev/shm`, `/run`, `/srv`, the rest of `/var`, mounted volumes and container layers.
- **Places inside those directories that others can often write to**: `tmp`, `cache`, `log`, `spool`, `home` and `workspace` directories, `/usr/src`, a vendor's `var` directory, container storage, the tool directories of CI runners, and toolchains that belong to the user who installed them, such as Conda.
- **Programs whose package gives their directory to a service account**, such as the Splunk and Datadog agents.
- **Snaps and Flatpaks.** Their path contains the revision, so it changes with every update. Allow them by hash, or write a path rule for the store yourself, as described in [OS vendor trust](#os-vendor-trust-package-provenance).
- **A path the sensor could not verify.** It is shown with **(unverified name)** in front.

These are the defaults of the distributions, not a check of your hosts. If you gave a directory under `/opt` or `/usr/local` to another user, allow its programs by `sha256` instead.

A `sha256` rule does not cover a program over 50 MiB that no distribution package or trusted installer put there, because the sensor [does not hash it](programs.md#programs-the-sensor-cannot-hash). Write a `path` rule for it yourself, in a location only root can change.

A path rule covers one place. When some hosts reported the same file elsewhere, the plan names another path it was seen at. Choose `sha256` to cover every copy.

Two things keep the list short on busy servers:

- **Name the package managers as [trusted installers](#package-managers-as-trusted-installers)**, so that package scripts are not reported at all.
- **Give build servers a policy of their own.** A host that runs freshly built binaries all day reports each one as a new program.

A script that is passed to an interpreter, as in `bash build.sh`, is not an execution of that file, so it is not judged and does not appear here. Programs from the image of a container run by root do not appear either, see [Containers](#containers).

## Checking a host before you roll out

Run these on the host, as root, before enrolling it or before adding it to an enforcing policy. Each one changes nothing.

### 1. Kernel version and configuration

```bash
uname -r
grep -E 'CONFIG_FANOTIFY(_ACCESS_PERMISSIONS)?=' "/boot/config-$(uname -r)"
```

Expect a kernel at 5.0 or later and both lines set:

```text
CONFIG_FANOTIFY=y
CONFIG_FANOTIFY_ACCESS_PERMISSIONS=y
```

On a distribution that does not ship `/boot/config-*`, read `zcat /proc/config.gz` instead.

### 2. Exec permission events

The sensor's own test, as a script: it opens a fanotify group, asks for an exec-permission mark on `/`, and closes the group again. Nothing is blocked, nothing is logged.

```bash
sudo python3 - <<'EOF'
import ctypes, os, sys
libc = ctypes.CDLL(None, use_errno=True)
libc.fanotify_init.argtypes = [ctypes.c_uint, ctypes.c_uint]
libc.fanotify_mark.argtypes = [ctypes.c_int, ctypes.c_uint, ctypes.c_uint64, ctypes.c_int, ctypes.c_char_p]
fd = libc.fanotify_init(0x4 | 0x1 | 0x2, os.O_RDONLY | os.O_CLOEXEC)  # FAN_CLASS_CONTENT | FAN_CLOEXEC | FAN_NONBLOCK
if fd < 0:
    print("exec permission events: unavailable (fanotify_init: %s)" % os.strerror(ctypes.get_errno()))
    sys.exit(1)
rc = libc.fanotify_mark(fd, 0x1, 0x40000, -100, b"/")  # FAN_MARK_ADD, FAN_OPEN_EXEC_PERM, AT_FDCWD
err = ctypes.get_errno()
os.close(fd)
if rc == 0:
    print("exec permission events: available")
else:
    print("exec permission events: unavailable (fanotify_mark: %s)" % os.strerror(err))
    sys.exit(1)
EOF
```

| Output | Meaning |
| --- | --- |
| `exec permission events: available` | The host can enforce. |
| `unavailable (fanotify_mark: Invalid argument)` | The kernel predates exec permission events (kernel 3.10 and 4.x). The host can only report, with `mode: audit`. |
| `unavailable (fanotify_init: Operation not permitted)` | Not run as root, or `CAP_SYS_ADMIN` is missing. Run it with `sudo`; inside a container, the sensor will fail the same way. |

### 3. Privilege of the sensor service

```bash
sudo capsh --print | grep -o cap_sys_admin
```

Expect `cap_sys_admin`. If the sensor runs under a unit with a `CapabilityBoundingSet` of its own, check that set instead. `capsh` comes with the `libcap` tools (`libcap2-bin` on Debian and Ubuntu, `libcap` on the rpm distributions).

### 4. Package provenance

On an rpm host, list the signing keys the host knows and count the installed packages by the key that signed them:

```bash
rpm -q gpg-pubkey --qf '%{VERSION} %{PACKAGER}\n'
rpm -qa --qf '%{RSAHEADER:pgpsig}\n' | awk '{print $NF}' | sort | uniq -c | sort -rn
```

The first command names each imported key with its owner; one whose owner address is at the distribution is a platform key. The second counts packages per signing key id, which matches the last 8 or 16 characters of a key's id. For example, on Oracle Linux 9:

```text
8d8b756f Oracle Linux (release key 1) <secalert_us@oracle.com>
   1066 bc4d06a08d8b756f
      2 (none)
```

Every package counted under a platform key is vendor trusted. Packages under another key, or `(none)`, need rules of their own (the two unsigned ones here are the `gpg-pubkey` records themselves, which own no file).

On a dpkg host, count the packages whose maintainer is the distribution against the total, and list the rest:

```bash
dpkg-query -W -f='${Maintainer}\n' | wc -l
dpkg-query -W -f='${Maintainer}\n' | grep -cE '@([a-z0-9.-]+\.)?(ubuntu\.com|canonical\.com|debian\.org)>'
dpkg-query -W -f='${Package} ${Maintainer}\n' | grep -vE '@([a-z0-9.-]+\.)?(ubuntu\.com|canonical\.com|debian\.org)>'
```

The last command prints the packages that vendor trust will not cover, such as a vendor's own `.deb` for a browser or a container runtime. Those are the programs to allow by path before enforcing.

### 5. Filesystems the hook does not cover

```bash
findmnt -rno TARGET,FSTYPE | awk '$2 ~ /^fuse/'
```

Every line is a FUSE filesystem whose programs run unjudged. A desktop host lists `gvfs` and the portal mount of the logged-in user; a server normally lists nothing.

### 6. After the sensor is installed

Once the sensor is enrolled, read the host's own report:

```bash
limacharlie task request --sid <SID> --command app_control_policy
```

Look at `APP_CONTROL_STATUS` → `APP_CONTROL_HOST`. A host that can enforce reports `APP_CONTROL_HOST_EXEC_HOOK: 1` and `APP_CONTROL_HOST_PRIVILEGED: 1`; otherwise `APP_CONTROL_HOST_ERROR` says why.

To find every Linux host that cannot enforce without asking each one, a D&R rule on the `SYNC` event does it fleet-wide. Each matching host produces a detection:

```yaml
detect:
  event: SYNC
  op: is
  path: event/APP_CONTROL_STATUS/APP_CONTROL_HOST/APP_CONTROL_HOST_EXEC_HOOK
  value: 0
respond:
  - action: report
    name: app-control-linux-no-exec-hook
```

Then [roll out in steps](../endpoint-control.md#roll-out-in-steps): `audit` first, read the `APP_CONTROL_DENIED` events or the [Observations](#observations-on-linux), add the trusted installers and the path rules the reports call for, and only then move the host to `rehearsal` and `enforcing`.

!!! warning "Enroll new hosts into `audit`, not `enforcing`"
    When an enforcing policy blocks by default, a host that gets it at enrollment is judged from that moment. A host whose package index lists no platform package at all is [held in rehearsal](#when-the-host-has-no-package-information), but a host where only some packages are recognized is not: the policy refuses the programs of every other package, which can include the host's own daemons. Target enforcing policies by tag and add the tag only after the host's first `audit` reports show the system's own programs as vendor trusted.

## See Also

- [Programs](programs.md)
- [Policies](policies.md)
- [Rules](rules.md)
- [Linux installation](../../../../2-sensors-deployment/endpoint-agent/linux/installation.md)
- [EDR events reference](../../../../8-reference/edr-events.md#app_control_denied)
