# Deception: Decoys and Coverage

## Decoy kinds

A **kind** is a mechanism built into the extension: how a decoy is placed, how a hit on it is detected, and what it needs from your organization. A **template** is data: one concrete decoy of a kind. Most new decoys are a new template of an existing kind, and you can write them yourself. Run `list_kinds` for each kind's version and JSON schema of its settings.

| Kind | What it plants | Alerts |
| --- | --- | --- |
| `file` | A credential file, service configuration or note on the endpoint. Secrets inside point at LimaCharlie's collector. | read, modify, delete (sensor); use (collector) |
| `hostname` | A file (inventory note, FTP/SFTP client config) naming decoy hostnames under LimaCharlie-operated decoy domains. | read, modify, delete (sensor); use (DNS lookup seen by the sensor, request on the collector) |
| `phantom_account` | A file naming a cloud account (`user@domain`) that exists nowhere, with a fake password, for Entra ID or Okta. | read, modify, delete (sensor); use (failed sign-in in your logs) |
| `document` | A generated Word (`docx`) or SVG (`svg`) document whose linked image and visible link are on the collector. | read, modify, delete (sensor); use (the document opened in a viewer that loads the image, or its link followed, see [Documents](drops.md#documents)) |

Decoys that no sensor places (a link, a QR code, a host name or a document you put in a wiki, a ticket or an email) are [tokens](drops.md).

### Alert layers

Every hit carries a `layer`:

| Layer | Meaning | Default rule |
| --- | --- | --- |
| `read` | The decoy file was opened, or its path appeared on a command line. | Priority 10 |
| `modify` | The decoy file was modified. | Priority 10 |
| `delete` | The decoy file was deleted unexpectedly. The decoy is planted again afterward. | Priority 5 |
| `use` | A secret inside the decoy was used, or a document decoy was opened. | Priority 10 |

Priority 10 applies to the default rules, which you can edit. While a policy is in [observe mode](configuration.md#observe-mode), its read and modify hits are priority 2 instead; its use hits stay priority 10. Under [`alert_on: use_only`](configuration.md#alert-on-use-only), read, modify and delete hits on the decoy's own host are recorded for context and raise no alert.

A `use` hit that arrives from the collector or a sign-in log is never `on_host`, even when the secret is used from the original host: a network address does not prove which machine used the secret, so such a hit has no [host copy](detections.md#the-host-copy-deception_host_hit) and a response rule cannot act on a machine for it. Only an event reported by the decoy's own sensor is on-host: a read, a modification, a command-line match, or the DNS lookup of a `hostname` decoy's name. See [Respond to a hit](detections.md#respond-to-a-hit).

A modification counts as a hit because on Linux an open for read-write is reported as a modification, not a read. An unexpected delete is more often cleanup than an attack, so it gets a lower priority.

### One access, one hit

One access to a decoy raises one alert, even when the sensor reports it in several ways. A shell that names the decoy on its command line and then reads it (for example `type <decoy>`) is one hit, and so are a launcher shell and the shell it starts. The events must come from the same process and its parent or child, on the same decoy and layer, within 30 seconds.

### The extension's own reads never alert

Placing, verifying and removing a decoy makes the sensor itself touch the file. None of it raises a hit: the extension confirms with the sensor which process it is before it treats a read as its own. Any read it cannot confirm is a real hit. A `file_hash` of a decoy that you run from the console or the API alerts like any other read.

## Default template library

The library is built into the extension and ships with each release, so a newer release can add or improve templates. `list_kinds` returns it in its `library` field, and the **Templates** tab of the web app shows it under **Add from library**. Adding a template copies it into your organization's configuration: the copy is yours to edit, and the library itself never changes. The library entries are starting points for your own templates. Nothing in the library is placed until you copy a template into your configuration and a policy selects it.

| Template | Kind | Platforms | What it imitates |
| --- | --- | --- | --- |
| `aws-config-backup` | file | Linux, macOS, Windows | A saved AWS CLI config with a decoy profile whose `endpoint_url` points at the collector. Use is caught when the file is passed with `AWS_CONFIG_FILE` and its profile is selected with `--profile` or `AWS_PROFILE`. |
| `aws-credentials-backup` | file | Linux, macOS, Windows | A saved AWS credentials file whose profile carries `endpoint_url`, so the key goes to the collector when the file is used: pass it with `AWS_SHARED_CREDENTIALS_FILE` and select its generated profile with `--profile` or `AWS_PROFILE` (the profile is named, not `default`). The AWS CLI and boto3 read `endpoint_url` from the credentials file; other SDKs may not. |
| `kubeconfig-backup` | file | Linux, macOS | Old kubeconfig whose server is a fake Kubernetes API |
| `docker-config-backup` | file | Linux, macOS, Windows | Docker `config.json` backup naming a fake registry |
| `env-ops-file` | file | Linux, macOS, Windows | `.env` with internal API base URLs and bearer tokens |
| `llm-env-file` | file | Linux, macOS, Windows | A leftover `.env` with an Anthropic and an OpenAI API key next to `ANTHROPIC_BASE_URL` and `OPENAI_BASE_URL` on the collector. A script, agent or tool that loads it sends the key to the collector, which answers like the API: listing models works, a request for a completion is refused as an account with no credit. |
| `llm-proxy-config` | file | Linux, macOS, Windows | An LLM gateway's model list routing models to each vendor, each with a key and an `api_base` on the collector. |
| `git-credentials-backup`, `git-checkout-config-leftover` | file | Linux, macOS, Windows | Git credentials file and a leftover checkout config pointing at a fake git server |
| `npmrc-backup`, `pypirc-backup` | file | Linux, macOS, Windows | Package registry credentials for a fake registry |
| `pip-conf-backup` | file | Linux, macOS | `pip.conf` pointing at a fake index |
| `rclone-backup`, `minio-client-backup`, `s3cfg-backup` | file | Linux, macOS, Windows (`s3cfg-backup`: Linux, macOS) | Storage client configs whose endpoint is the collector |
| `mcp-config-ops` | file | Linux, macOS, Windows | A standalone MCP server configuration pointing at a fake MCP server |
| `ops-runbook-breadcrumb` | file | Linux, macOS, Windows | A runbook naming the decoy API, decoy MCP server and decoy credentials, so an agent follows several decoys in sequence |
| `passwords-note`, `passwords-csv` | file | Linux, macOS, Windows | A notes file and an exported-browser-passwords CSV naming decoy login pages |
| `root-api-config`, `root-backup-credentials` | file | Linux | Root-only files in `/root`, `/etc`, `/opt` or `/var/backups` |
| `win-web-config` | file | Windows | A leftover IIS `web.config` with an API base URL and key on the collector, under a generated folder. It has no database connection string. |
| `mysql-dump-backup` | file | Linux, macOS, Windows | A `mysqldump` of an application database in a backup folder: a planted account and password hash, and a settings row naming a sign-in portal on the collector with that account's password. A sign-in with it is a use hit. Nothing listens for MySQL itself. |
| `svn-auth-cache` | file | Linux, macOS, Windows | A leftover copy of a Subversion credential cache entry for a repository server on the collector. Using the credential (`svn ls <url> --username … --password …`) is a use hit. |
| `wallet-seed-note`, `wallet-electrum-file`, `wallet-keystore-backup` | file | Linux, macOS, Windows | A crypto wallet recovery phrase in Documents or Desktop, a second Electrum wallet in Electrum's wallets folder (only on hosts that have it), and an exported Ethereum keystore. None of them opens a real wallet. **Read alerts only**: they have no use alert. Desktop search indexers read files in Documents and Desktop, so approve them in your [reader allowlist](configuration.md#reader-allowlist) or start in observe mode. |
| `doc-network-passwords-docx`, `doc-vpn-setup-docx` | document | Windows, macOS | A Word note of office Wi-Fi and router logins, and of a VPN setup, in a folder of the user's documents. Opening it in Word, or following its link, on the host or after it was copied off, is a use hit. |
| `doc-network-diagram-svg` | document | Linux, macOS, Windows | An SVG network diagram in the user's documents. Opening it in a browser is a use hit. A file-share and desktop decoy, not one to mail. |
| `hostname-registry-inventory` | hostname | Linux, macOS, Windows | An inventory note naming decoy hosts under a decoy domain |
| `win-filezilla-sitemanager`, `win-winscp-ini` | hostname | Windows | FileZilla and WinSCP site lists naming decoy hosts |
| `win-desktop-ini-folder` | hostname | Windows | **Opt-in.** A generated System folder whose `desktop.ini` icon is on a decoy host that does not resolve. Showing the folder in Explorer (browsing its parent) makes Windows look the host up, and the sensor reports the lookup as a use hit. Windows stops at the failed lookup: it never connects and never offers a login. Fires for anyone who browses the parent folder, the machine's own user included, and never for a shell, so it suits hosts nobody browses and interactive (RDP) intruders. |
| `phantom-upn-credentials` | phantom_account | Linux, macOS, Windows | A note with a phantom cloud account |

The library also lists `hostname-internal-inventory`, `phantom-ad-credentials`, `win-groups-xml` and `win-unattend-xml`, for decoy hostnames under your internal domain and fake Active Directory accounts. They are not available: nothing is placed for them.

The service names a decoy uses (for example the fake Kubernetes API or fake AWS API) are per-organization labels under the decoy domains. Names written inside decoy files (clusters, users, folders, hosts) come from the same per-organization vocabulary. Nothing on the collector's public side names LimaCharlie, and a template whose content mentions `limacharlie` is rejected.

## What the collector answers

Decoy secrets that carry their own destination point at a public collector that answers like the real service, so the attacker keeps going and the extension learns more. It serves a fake Kubernetes API, a fake AWS API (including STS identity, S3 listings and Secrets Manager), web logins and JSON APIs (SSO login, Grafana, Jenkins, Vault), a fake MCP server (a tool call is the hit, connecting and listing tools is not), a git server, and npm and PyPI registries. Its answers are derived per organization, from a private key that only LimaCharlie holds: the fake MCP server's name and tools, bucket and secret names, identities and pages differ in every organization, and a fake host label belongs to one fake application, so every path, link and redirect on it answers like that application. A decoy login session carries the lifetime the fake service advertises and expires on it (for example a Vault login 32 days, a Grafana cookie 30 days, a Jenkins session 30 minutes, a portal session 12 hours; package registry tokens do not expire). An expired session authenticates nobody, but is still attributed to the decoy it came from. It records the source IP, User-Agent, an allowlist of headers and the token. The collector holds no organization credential. It only forwards what it receives, and the extension decides whether it is a real hit by looking the token up in its registry.

### Decoys that lead to more decoys (lures)

AI agents act on every answer they get, and move on when an answer is a dead end. So some of the collector's answers succeed and hand back a further decoy credential, a **lure**:

| Credential used | Answer that hands out a lure (`via`) | What it holds |
| --- | --- | --- |
| An AWS access key | `GetSecretValue` or `BatchGetSecretValue` on two of the secrets of that key's own account (`aws_secret_value`) | a git credential naming its repository, an npm token and its registry, or an Anthropic or OpenAI API key and its base URL |
| A git token | cloning its own repository, the one its credential names (`git_repo_file`) | a one-commit repository whose environment file (or `.npmrc`) holds an npm token or an LLM API key |
| An MCP token | two of the server's credential tools (`mcp_tool_result`) | a git, npm or LLM credential and where to use it |
| A Kubernetes service-account token (the `kubeconfig-backup` decoy, or a token a Kubernetes secret handed out) | getting the two secrets in `default` that its role allows it to read by name, as `kubectl auth can-i --list` shows (`k8s_secret`) | a service-account token secret holding a token of the same cluster (which may in turn read two secrets of its own), and a secret holding a git, npm or LLM credential and where to use it |

The other secrets, resources and tools keep refusing, as an account with narrow permissions would. Every credential is its own principal, at every depth: each AWS access key is its own account, each git credential owns one repository (any other repository is not found), and each Kubernetes token is the service account its token names, allowed to get a few objects by name and to list nothing (`kubectl get secrets` is forbidden; the fake API server accepts only service-account tokens). What exists, and what a list shows, is the same whichever credential asks; only what a credential may read differs. So two stolen credentials of one organization each see their own things, never one object two ways. Because each AWS access key is now its own account, an AWS decoy's account number and the secrets it lists change once, when lures are released. Each lure is unique to the planted decoy it came from and is the same every time it is asked for, its field names and file names differ from one organization to the next, and it points only at the collector: nothing real is touched, nothing is forwarded, and nothing a client sends is echoed back.

Using a lure is a use hit of the **planted decoy it descends from**: the same rules, the same incident grouping, the hit names the host, policy and template of the decoy that was stolen, and it carries [`lure`](detections.md#the-deception_hit-event) (`depth`, `via`, `via_kind`). A lure handed out by a planted decoy's answer is depth 2; a lure handed out by a depth-2 lure's answer is depth 3. A depth-3 credential's answers are refusals again, so the chain stops there. Using a lure is strong evidence: whoever uses it read a decoy's answer and acted on it, and it is the same actor as the first use.

Lures are always on; there is nothing to configure. Decoys planted before lures existed hand them out too. Limits: an AWS access key is never handed out as a lure, and a lure pasted into a file on a host raises no read hit (lures alert when they are used).

## File names and paths

- File names come from a vocabulary generated once per organization and never regenerated. A template refers to a vocabulary entry such as `{{vocab "kubeconfig_backup"}}`.
- Templates that use a generated file name work on Linux, macOS and Windows. A template with a fixed file name (`web.config`, `Groups.xml`, `unattend.xml`, `WinSCP.ini`, `sitemanager.xml`) is Windows-only and must sit under a generated folder. A bare common file name is never used as a match rule.
- A template whose folder has a fixed name (for example `~/.aws` or `~/.kube`) is placed only where that folder already exists. If it is missing on a host, the template is **skipped on purpose** there: the **Host decoys** tab shows it as "Folder not on host" (cause `directory_missing`), and it is not a fault. Nothing is broken, and the host's status is not lowered by it (see [Host status](#host-status)). The extension never creates a folder that other software owns, such as `~/.aws` or `~/.kube`, because a lone one would look planted. If the software is not on the host, do nothing. Otherwise check that the folder exists, or add a template whose folder exists there. The host is checked again by an explicit `deploy` (at most once every 10 minutes per target), by the next [rollout](operations.md#rollouts) round, and by the daily run's [retry of failed placements](#failed-decoys), which backs off after repeated misses.
- **A folder the sensor may not use.** If the sensor is refused the folder when it first looks at the decoy's path, nothing is placed and the decoy is failed with the reason: access denied, a read-only file system, or a file system decoys are never placed on. On macOS, "access denied" in a user's Documents, Desktop or Downloads folder usually means that the sensor does not have Full Disk Access: grant it in **System Settings > Privacy & Security**, or with an [MDM profile](../../../../2-sensors-deployment/endpoint-agent/macos/mdm-profiles.md). The host is checked again like one with a missing folder: by an explicit `deploy` (at most once every 10 minutes per target), by the next [rollout](operations.md#rollouts) round, and by the daily retry. After three refusals in a row it is checked only once a week, except by an explicit `deploy`.
- A template whose folder has a generated name (an ops or backup folder, a generated Windows web folder) is placed in a folder the host does not have, so the extension creates the generated levels itself. It never creates a folder that already exists, never follows a symbolic link or reparse point, and gives the folder a normal folder's permissions (POSIX `0755`, owned by the decoy's owner; on Windows it inherits the parent's ACL). It records each folder it made, and removes it again when the last decoy in it is removed (retire, rotate or uninstall), only if it is still the folder it made and holds nothing but the extension's decoy. A folder with anything else in it stays, and the removed decoy's reason says so.
- It never overwrites a file it did not create. If something already exists at the path, placement fails as `path in use` and is reported. A decoy whose contents changed is retired, never rewritten.
- Placement goes only at paths that look like leftovers (for example `~/.kube/config.prod-old`, `~/backup/aws-credentials`), never at a tool's default path. A template can name separate directories for Linux hosts with no human users (`linux-server`), such as `/root` or `/opt`.

## Platforms

The extension places decoys on Windows, Linux and macOS sensors that have the [file placement commands](../../../../8-reference/endpoint-commands.md#file-placement-commands-file_place-file_verify-file_remove) (see [Sensor requirements for placement](#sensor-requirements-for-placement)).

A template declares its platforms. The planner skips a host whose platform a template does not list, a host where the tool the template imitates is absent (`requires_packages`, `requires_files`), and a host where a fixed-name target folder does not exist. A folder with a generated name is created by the extension (see [File names and paths](#file-names-and-paths)).

## Sensor modes and what they cost

The extension never changes a sensor's mode. It plans around it:

| Sensor | Placement | Read / modify / delete alerts | Use alerts |
| --- | --- | --- | --- |
| Normal mode | Yes | Yes | Yes |
| Performance mode, `lc:response` | Yes | **No.** `lc:response` and, on Windows, performance mode do not send file events (the sensor's kernel monitoring still runs, so it can place). | Yes. Decoys here are use-only, and count as covered only once verified. |
| `lc:epp` | **No.** This mode turns off the sensor's file forensics collector, which runs the placement commands. | Not covered | Not covered |
| `lc:sleeper` | **No.** The sensor runs nothing. | Not covered | Not covered |
| Linux sensor in a container (including a Kubernetes DaemonSet sensor) | Only with a writable view of the host's files: see [Containers](#containers-and-kubernetes). | Same as a normal sensor, once placed | Same as a normal sensor, once placed |

A sensor in `lc:epp` or `lc:sleeper` mode gets no decoys (a sensor in performance mode or `lc:response` gets use-only decoys). A containerized sensor gets decoys only when it can write to the host's files. The extension works this out per sensor while it plans, and `list_hosts` shows the result per host: a targeted sensor that nothing can be placed on has the status `no_decoy` and a `rollout` outcome of `blocked` with the reason (`host_sleeper_mode`, `host_epp_mode`, `host_cloud_sensor`, or a sensor cause such as `sensor_too_old`: see [Host status](#host-status) and [Sensor requirements for placement](#sensor-requirements-for-placement)). `plan` gives counts per policy (sensors targeted, placed, to place, to retire), the missing requirements per policy and a list of issues. `coverage` is an organization-level view of each template and layer: it does not list hosts, and an `active` status is not proof that every selected host is covered. To see which sensors have decoys, use `list_hosts` or the **Host decoys** tab: a targeted sensor with no decoy is a `no_decoy` row.

On Linux, read alerts need the eBPF-capable sensor.

## Sensor requirements for placement

The sensor places, checks and removes the decoy files itself. Nothing is copied to the host and no other extension is involved. What the host needs:

- **A sensor of version 5.5.0 or later.** The extension reads whether the sensor can place files from the sensor's own inventory (`get_debug_data`) on every platform. A host whose sensor cannot gets nothing planned, shows the cause **sensor too old** (the sensor cannot place decoys: upgrade it) and its coverage says the same. Until the extension has read the sensor's inventory, the host shows `sensor_version_unread` ("the sensor's version was not read yet: decoys are placed once it is"). Existing decoys keep their last recorded state. Watch rules can still report activity, but the sensor cannot confirm that the files are still in place until it can run the commands again. Removing one waits ("remove pending", with the host's cause) and runs once the sensor can run the commands. Uninstall reports any still there as left behind with that cause.
- **Kernel file monitoring**, so the sensor can tell its own file activity from anyone else's: otherwise the host shows "file events unavailable" and decoys are paused (this recovers by itself when kernel monitoring returns: see [Recovery after a restart](#recovery-after-a-restart)).
- **A clock in step with LimaCharlie's.** Placement tasks carry a short expiry and the sensor checks its clock against the task. A host whose clock is more than 30 seconds behind, or far ahead of, LimaCharlie's shows "the sensor's clock is not in step with LimaCharlie's; decoys are paused until it is", and recovers by itself once the clock is right.

A host that cannot take decoys right now shows one cause at a time: the first of these that applies, in this order.

| Host cause | What it means | What to do |
| --- | --- | --- |
| `sensor_core_too_old` | The sensor's core executable predates this feature, and a version change does not replace it. | Reinstall the sensor (or run its binary upgrade). |
| `sensor_driver_too_old` | The sensor's file driver on this host is too old for decoy placement. | Upgrade the sensor. |
| `sensor_container_kernel_unsupported` | A containerized sensor runs on a kernel that cannot identify the sensor's own file activity from inside a container. A sensor upgrade does not fix it. | Install the sensor on the host itself, or run the container on a newer kernel. |
| `sensor_no_host_fs` | A Linux sensor in a container cannot see the host's files. | Give it the host file system (`HOST_FS`): see [Containers and Kubernetes](#containers-and-kubernetes). |
| `sensor_host_fs_read_only` | A Linux sensor in a container sees all of the host's files read-only. | Mount the host file system writable: see [Containers and Kubernetes](#containers-and-kubernetes). |
| `sensor_state_unwritable` | The sensor cannot write its own state directory. Decoys are paused. | Fix the host's disk or permissions. It recovers by itself (the sensor retries every 10 minutes). |
| `file_events_unavailable` | The sensor has no kernel file events on this host. Decoys are paused. | See [Hosts that can't report file activity](board.md#hosts-that-cant-report-file-activity). |
| `sensor_version_unread` | The extension has not read the sensor's inventory yet. | Nothing: decoys are placed once it is read. |
| `sensor_too_old` | The sensor is older than 5.5.0. | Upgrade the sensor. |
| `sensor_clock_off` | The sensor's clock is not in step with LimaCharlie's. Decoys are paused. | Fix the host's clock. It recovers by itself once the clock is right. |

When one decoy's folder or file is the problem, not the whole host, the failed decoy's `reason` says so:

| Reason | What it means | What happens |
| --- | --- | --- |
| "the sensor refused the placement: the decoy's folder is on a read-only file system" | The folder is on a read-only mount, for example on a node whose root is read-only by design. | The placement fails and is tried again later. |
| "the sensor refused the placement: the decoy's folder is on a file system decoys are never placed on" | The sensor answered `unsupported_fs`. It enters only the host's own local disks: on Linux only ext2/3/4, XFS, Btrfs, ZFS, F2FS, tmpfs and overlay (never FAT, exFAT, NTFS or squashfs volumes, network or FUSE file systems such as NFS, SMB and sshfs, or a mount whose source is a loop device, a disk image, other than the host's root); on macOS only APFS and HFS+ volumes on the boot disk (never a disk image attached with `hdiutil`, an external drive or a network share); on Windows only local NTFS and ReFS volumes (never FAT, exFAT or a network share), and never a folder held by a cloud-files provider such as OneDrive Known Folder Move, or another reparse point that is not a link. The sensor never places a decoy into such a mount. | The placement fails and is tried again with the day's next attempt. A decoy already in place that such a mount now covers is never reported missing and never placed again into the mount: it keeps its state, cannot be removed while the mount is there, and an uninstall lists it as left behind with this reason. |
| "the sensor refused the placement: another program holds the file locked" | Another program holds the file in a way the sensor never waits for (an oplock or lease, a byte-range lock or a sharing violation). | The placement fails and is tried again. |

**A decoy another program has open.** When a check of a verified decoy answers that another program holds it, the decoy stays verified and its host stays protected: it is on disk and still alerts. `list_hosts` adds a `decoy_locked` warning to the host ("Another program has this decoy open, so it could not be re-checked since …; it is still in place and still alerts"). The warning never changes the host's status or any count, and it goes away once a later check is answered with anything other than `locked`.

**A decoy locked by its own flags.** If someone sets flags on a decoy that forbid changing it (`chflags uchg` on macOS, `chattr +i` on Linux, and the append-only and system variants of both), it keeps alerting: reads are reported, a check still reads it as verified, and a read test-fire still detects. A modify test-fire cannot run on it, so the sensor answers `locked` before touching it and that test reports the path as not proven on the host. Removing it (a rotation, a retirement or an uninstall) also answers `locked`: the decoy stays until the flag is cleared, and an uninstall lists it as left behind ("the file is locked: another program holds it, or its flags forbid changes"). The sensor never clears these flags. On Windows the read-only attribute is not one of these flags: removing such a decoy answers `denied` and it is left in place ("access denied").

### Recovery after a restart

The causes `file_events_unavailable` and `sensor_state_unwritable` end by themselves. Right after a sensor restarts, its kernel file events can take a few minutes to come back, and in that time the sensor answers that it cannot run the commands. While the extension has work for the host's decoys (a placement, a check or a removal), it reads the sensor again on a back-off: after 5 minutes, then 10, 20, 40, 80 and 160 minutes, then every 320 minutes. A reconnect starts the back-off over. As soon as the sensor can run the commands again, everything that waited goes out, so a restart never stalls placement, checks or removal. A decoy can take up to the next 30-minute check round after that to read verified again. `sensor_clock_off` also ends by itself once the host's clock is right. The other causes end with an upgrade, a reinstall or a new container setup, each of which reconnects the sensor, and the extension reads it again after the reconnect.

### Containers and Kubernetes

A Linux sensor that runs in a container places decoys on the host only when it has a **writable** view of the host's files, so it changes host files exactly as a sensor installed on the host does. This is an opt-in with a few steps: see [Decoys and writable host mounts](../../../../2-sensors-deployment/endpoint-agent/containers/clusters.md#decoys-and-writable-host-mounts). A Kubernetes DaemonSet sensor follows the same rule: covered when it has a writable host view and kernel file events (a DaemonSet deployed without eBPF has none, see [Kernel file events](#kernel-file-events)), otherwise shown as not covered with the cause above. On nodes whose own root is read-only by design (Bottlerocket, Talos, Container-Optimized OS), decoys go only where the node has writable file systems.

## Kernel file events

Read, modify and delete alerts come from the sensor's file events, and the sensor also uses them to tell its own placement and checks from anyone else's. A sensor that has no kernel file events on a host therefore places no decoys there: the host shows the cause `file_events_unavailable` ("the sensor has no kernel file events on this host; decoys are paused"). This covers:

- A Linux or macOS sensor with **no kernel monitoring**: for example a sensor in a Linux container without the privileges it needs (an unprivileged LXD or ChromeOS container), or a Mac whose system extension is not running.
- A **Windows sensor whose kernel acquisition is not running** (its driver is not loaded on that host).

A Windows sensor older than 5.5.0 shows `sensor_too_old` instead (see [Sensor requirements for placement](#sensor-requirements-for-placement)). Windows sensors from 5.2.2 to 5.3.15 and from 5.4.0 to 5.4.2 also stop reporting file events after their first `ext-exfil` update, so upgrading is the fix for them too.

The extension reads this from the sensor itself during the daily inventory, which for a new sensor is right after it first connects. It recovers on its own. A new sensor connects a few seconds before its kernel monitoring is running, so the extension asks it again after 15, 30, 60 and 120 seconds, then after 5 minutes, then less and less often through the day. When the monitoring runs, the host is planned and its decoys are placed, with no new deploy. A host that has no kernel file events and reconnects is asked again the same way, at most 3 times a day. Decoys already on the host resume as described in [Recovery after a restart](#recovery-after-a-restart). An upgrade does not fix a host that has no kernel monitoring: the host has to give the sensor what it needs. The board counts these hosts and reads **Needs attention** (see [Hosts that can't report file activity](board.md#hosts-that-cant-report-file-activity)), and `list_hosts` with `file_events_unavailable: true` lists them.

## What each decoy needs from the organization

| Decoy | Needs | Without it |
| --- | --- | --- |
| File decoys, placement | A supported sensor on the host (see [Sensor requirements for placement](#sensor-requirements-for-placement)). No other extension. | The host gets no decoys and shows its cause, for example "sensor too old". |
| File decoys, read alert | `ext-exfil` subscribed, file collectors on, and a sensor that has [kernel file events](#kernel-file-events) | Each layer is judged on its own. A template that also alerts on use is still planted: the read layer shows `partial`, and use is caught (plus modify and delete when `ext-integrity` is subscribed). A template whose only alert is read has three layers (read, modify, delete): it is planted as long as at least one of them works, for example with `ext-integrity` subscribed and `ext-exfil` missing, when only modify and delete are caught. It is not planted, and shows `unavailable`, only when none of its layers can work. |
| File decoys, modify and delete alerts | `ext-integrity` subscribed, file collectors on | The modify and delete layers show `partial` or `unavailable` in the same way. Losing `ext-integrity` does not remove the read layer, which depends on `ext-exfil`. |
| File, MCP and registry-hostname decoys, use alert | Nothing else | Always available. |
| Document decoys | The same as file decoys for placement and the read, modify and delete alerts. The opened (use) alert needs nothing else. | As for file decoys. |
| [Tokens](drops.md) | Nothing: no sensor and no other extension. | Always available. |
| Phantom cloud accounts | Entra ID adapter with the `sign_ins` source (Entra ID P1 or P2), or the Okta adapter | Not planted. |

## Log sources and their limits

| Source | What the extension reads | Limits |
| --- | --- | --- |
| Entra ID, `sign_ins` source | Failed sign-ins with status `50034` (user not found), checked against the planted usernames | Needs Entra ID P1 or P2. |
| Okta, system log | Failed sign-ins (`FAILURE`), checked against the planted usernames | |
| Sensor DNS | `DNS_REQUEST` for names under decoy domains. | Failed lookups are reported by Windows sensors only. On Linux and macOS a lookup is reported only if the name resolves. |

Google Workspace is not a supported source. Phantom accounts depend on your identity provider logging failed sign-ins for unknown usernames: try a sign-in with a planted name against your tenant to confirm it before you rely on them.

**Quiet sign-in feeds.** When no sign-in has been seen from Entra ID or Okta for a day, the affected coverage items carry the note "no sign-in observed in N hours". It is information only and never changes a status: a tenant whose users rarely sign in has a healthy feed with no sign-ins. Monitor the health of your sign-in sources yourself.

**Successful sign-ins are not alerted.** Only failed sign-ins against a planted username raise a `use` hit. If a planted name later becomes a real account (for example because someone creates an account with that name), remove the decoy with `remove`, or replace it with `rotate`. Until then, that account's failed sign-ins (typos, for example) can raise `use` hits.

## Coverage statuses

`coverage` lists each template and layer with one status:

| Status | Meaning |
| --- | --- |
| `active` | Requirements are met and at least one verified decoy exists. |
| `partial` | Some layers of the template work and this one does not (for example "read alerts not covered"), or the layer's requirements are met but no decoy of the template is verified yet. |
| `unavailable` | A requirement is missing, named exactly (for example "Connect Entra ID with sign-in logs (needs Entra ID P1 or P2)"). |
| `broken` | A shipped alert rule the layer needs is missing or disabled (see below). A test that produced no detection never makes a layer `broken`: see **What a self-check proves** below. |

**What a self-check proves.** An active path has its required rules, sources and a verified decoy. A [self-check](board.md#the-self-check) tests whether a specific action actually produces a detection. If a check runs and produces no detection, `test_not_proven` identifies the test and host. The template keeps its coverage status. A successful use check does not establish that file reads or modifications are detected.

If a host shows **Protected** alongside a self-check warning, open **Host decoys** > **View: Hosts**. Check the last rollout result and when the decoy was last verified. A sensor can be online and still lack the commands needed to verify a file or run a read or modify check. Follow the [reported cause](#sensor-requirements-for-placement) to restore verification. For example, an older sensor version needs an upgrade to 5.5.0 or later, while an outdated core executable needs a binary upgrade or reinstall.

Select the host and use **All decoys of …** > **Verify all** to check its files. Then choose **Run self-check** in **Coverage** to test the alert paths. If a read or modify test cannot start, it does not replace the earlier result. Check the host and time of the last completed test.

**Observe mode and use only.** The items of a policy in [observe mode](configuration.md#observe-mode) say `observe: true` on their read, modify and delete layers: those touches alert at low priority. `coverage.observing` lists those policies. The read, modify and delete items of a policy with [`alert_on: use_only`](configuration.md#alert-on-use-only) say `context_only: true`: they are recorded and do not alert.

**Template tags.** The read, modify and delete alerts of a template reach a sensor only while it carries the template's tag (see [Per-host watch rules](#per-host-watch-rules)). When some sensors holding a verified decoy lack the tag, the item's note says how many and `coverage.tag_gaps` lists them. When none carries it, an `active` item becomes `partial` with the missing requirement `template-tag`. A `deploy` or the daily run adds the missing tags.

**Lower bounds.** On a very large organization, the decoy counts are lower bounds, and the item's note says so.

**Tokens.** The top-level `drops` of the `coverage` answer has one row per token form your organization uses: `active`, `broken` or `unverified`. See [Testing and coverage](drops.md#testing-and-coverage).

`broken` appears in `coverage` only. The extension does not send an alert or event when a path breaks, so check `coverage` after changes to a rule.

### Rule integrity

`coverage` checks each shipped detection rule in `dr-general` against what the extension wrote, including the rule's tags and expiry. It gives each rule one of three outcomes:

| Outcome | Meaning |
| --- | --- |
| verified | The stored rule is identical to the shipped one. |
| `unverified (rule edited: <rule>)` | The rule is enabled and differs from the shipped one in any way, its tags or expiry included (its detections carry the rule's tags, and an expiry stops it). The extension does not evaluate rules, so it neither calls an edit healthy nor broken. Check that the rule still fires on `deception_hit` events as the shipped one does, or restore it with `deploy` and `apply_pack`. |
| `broken` | The rule is missing, or disabled. |

Each issue also says `edited` (`true` or `false`): whether the rule's content (its detect, respond and the rest of the rule) differs from the shipped one, so that restoring it would replace your change. A rule that was only disabled, or whose only change is its tags or expiry, is not edited. On the [board](board.md#statuses) a content edit is the reason `rule_edited` and a tags-or-expiry change `rule_unverified`; both put the row in **Needs attention**.

A missing or disabled `deception-alert` marks the read, modify and use layers `broken`; a missing or disabled `deception-alert-decoy-deleted` marks the delete layer `broken`. For the other shipped rules the finding is reported but marks no path. The answer carries `pack_issues` and a `pack_check` object: `status` (`ok`: every rule verified; `issues`: one is missing or disabled; `unverified`: a rule was edited, or the check could not run, with a `reason`), `checked_at` (the last check that completed) and `attempted_at` (the latest attempt). Never read `unverified` as healthy.

## Host status

A host's status says whether it holds a decoy to touch. It is judged over the host's decoys that match the filters you are looking at (test decoys only with `include_test`), and over **current** failures only (see [Failed decoys](#failed-decoys)).

| Status | Meaning |
| --- | --- |
| `protected` | At least one decoy on the host is verified, none of the decoys its policies want there is missing because of a fault, and no template its policies select is still to place there. A decoy [skipped on purpose](#file-names-and-paths) does not count against it: such a host reads protected, with a "skipped" note. |
| `partial` | A decoy is verified, but another decoy the host's policy wants is missing: it has a current failure, or its template was added to the policy after the host's last planning pass (the host's `to_place` names it, for example because the host was offline when the rollout reached it). A host is never `protected` while something it should hold is missing. |
| `pending` | Decoys are planned or placed, and none is verified yet. |
| `failed` | No live decoy, and at least one decoy failed with a fault: nothing protects the host. |
| `skipped` | The host has no live decoy, no decoy failed with a fault, and the decoys that did not go on it were skipped on purpose, for example because the folder its templates need does not exist. Nothing is wrong and nothing needs fixing. |
| `no_decoy` | A policy targets the host and no decoy is placed on it yet. The host's `rollout.waiting` says when it is only waiting on itself, with nothing for you to do: `host_online` (it was offline, or its inventory got no answer in time; it gets its decoys when it next connects, and `rollout.last_seen` says when the platform last saw it) or `host_reply` (its inventory is under way). Otherwise the last rollout visit says why nothing was placed (blocked and why, nothing could be placed, or the deploy failed). |
| `not_reached` | A policy targets the host, but no rollout round has visited it yet (for example, it enrolled after the last round). No decoy is placed on it, and nothing is wrong. |
| `restricted` | A policy targets the host, but access-control scopes (ACLs) keep the extension's key from reaching the sensor, so no decoy is placed there. The host's `rollout` names the scopes involved. |
| `none` | Only retired or removed decoys. |

`list_hosts` lists **every targeted host**, with or without a decoy, so "which hosts are not protected" has an answer: a targeted host with nothing placed is a `no_decoy` row, not a missing one. Each row carries `rollout`, the outcome of the last rollout visit to that host (`offline`, `blocked` with the reason, `inventory`, `planned`, `nothing_planned` or `failed`), the policies that targeted it and when, so you can tell an offline host from one nothing can be placed on (a cloud sensor, a sensor in `lc:sleeper` or `lc:epp` mode, or a sensor that cannot place files: see [Sensor requirements for placement](#sensor-requirements-for-placement)). It is the state at that visit, not live. A targeted host the rollout has not reached is listed as `not_reached` once it has connected since the last round; until then it has no row, and while a round runs the response says how many targeted sensors it has not reached yet.

With `summary`, `list_hosts` also counts, under `waiting` (and `targeted.waiting`), the `no_decoy` hosts that wait on themselves (`host_online`, `host_reply`); the other `no_decoy` hosts are the ones worth a look.

The web app shows this in **Host decoys** > **View: Hosts**, with a count per status (an offline host reads **Offline**, with "Offline since" its last sight, not "No decoy yet"), and on the sensor's own **Overview** page. The Overview's **Place host decoys** step is done when the only hosts without decoys are offline: they get theirs when they are back. The Overview tab's **Hosts protected: N of M targeted** counts the hosts with a verified decoy out of the hosts your enabled policies target, and says how many have failed, are being placed, were offline at the last rollout, or have no decoy yet. A host number that is a lower bound reads "at least". `coverage` also returns the organization's host counts as `sensors` (hosts targeted, and hosts holding a placed or verified decoy: see [`coverage`](requests.md#coverage)).

## Failed decoys

The failed view lists what is **not protected now**, not every attempt that ever failed: one row per host, template and path, the latest attempt, and none while a live decoy of that template is on the host. The failed filter, the cause filter, the summary, the host counts and the host status all use these current failures. `include_superseded` on `list` and `list_hosts` brings back earlier attempts. A decoy skipped on purpose has the cause `directory_missing` and is flagged `skipped`; it is counted apart from faults everywhere (see [`list`](requests.md#list)).

**Failed placements are retried.** The daily run places again on an online sensor whose last placement of a wanted decoy failed, once the failure is at least 6 hours old: up to three days in a row, then once a week. A template that does reach the host starts over. The next rollout round also retries it.

**What `coverage` says about skips.** A skip is not a failed placement. The note "N placements failed" counts faults only, and skips are noted apart, with `skipped_sensors` and `skipped_platforms` on the item, so you can choose a template that fits those hosts. When skips are all that is missing, the path's one missing requirement is `decoy-skipped`: nothing to fix.

## New and short-lived sensors

A policy with `setup_on_new_sensors: true` places decoys when a matching sensor first connects, without waiting for the daily run. (A sensor a rollout already visited and found offline gets its decoys when it next connects, whatever this setting says: see [Rollouts](operations.md#rollouts).) The policy matches by sensor tags, so tags applied by the installation key at enrollment work. Placement only tasks a sensor that is online. The daily reconcile compares the registry with the sensor list: a sensor that is gone has its placement state dropped, but its tokens stay in the registry for a retention period, so a credential stolen from a node that no longer exists is still caught when used, and the hit names the original host.

A clone of a sensor carries the source host's decoy files at the template paths, so it gets no decoys of its own for those templates (they are skipped as `path in use`), and no template tags for them either. The copies on a clone alert on use and through the command-line rule, not on a plain file read (see [Copied decoys](#copied-decoys)).

## Per-host watch rules

Read, modify and delete alerts come from rules the extension writes in `ext-exfil` (watch rules, for reads) and `ext-integrity` (FIM rules, for modifications and deletions). Those rules reach only the sensors that hold a decoy of their template, so a sensor's rules grow with what is on that host, never with the number of templates or sensors in the organization:

- While a sensor holds a decoy of a template, the extension puts a tag named `deception-t-` followed by 16 hexadecimal characters on it (one tag per template; the name comes from a hash of the template's name). The tag goes on before the first decoy of the template is placed and comes off with the last one.
- The template's watch and FIM rules are filtered by that tag and by the platforms of the policies that select the template. Your policy's targeting tags decide where decoys go; they are not part of these rules.
- A `deploy`, a rollout, and the daily run put back a template tag that is missing on a sensor holding its decoy. The daily run also removes template tags that no decoy accounts for. Do not remove `deception-t-` tags yourself: a sensor without the tag stops reporting reads, modifications and deletions of that template's decoys until the tag is back (use alerts and the command-line rule keep working), and `coverage` reports it as a [tag gap](#coverage-statuses).
- A sensor reloads its watch and FIM rules about every 5 minutes, not when a tag changes. A plain read or modification in the first minutes after the first decoy of a template lands on a host can therefore be missed. The command-line rule and use alerts are not affected.
- The platform keeps at most 256 tags per sensor and silently ignores a tag past that. On a sensor already at that limit a decoy is placed, but its read, modify and delete rules never reach it.

### Copied decoys

A decoy copied to another host is caught there by its use, which names the host it was planted on, and by the command-line rule when a command names the file. A plain read or modification of the copy is not caught on a host that holds no decoy of that template, because no watch or FIM rule reaches that host.

## Watch-rule budget

A sensor keeps at most 100 Exfil watch rules, shared with everything else you collect on it. A template's read alert costs a sensor one watch rule per file-name pattern it watches, and only on sensors that hold a decoy of that template. So the cost on a host is the sum over the templates it holds, not over the organization.

`plan` returns `watch_budget` over the sensors it planned in detail (at most 100, so it is an estimate): the busiest of them (`sid`, the rules the extension `owned`, your own `customer` rules that reach it, the `total`, and `at_risk`: the newest rules that sensor would drop past the limit), plus `over` and up to 20 `over_sensors`. The **Coverage** tab shows the same figure under **Exfil watch rules**. Keep each sensor under 100.
