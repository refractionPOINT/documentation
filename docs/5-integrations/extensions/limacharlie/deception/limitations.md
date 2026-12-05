# Deception: Known Limitations

Read this page before you rely on Deception. It lists what Deception does not cover and the limits that change what you can expect from it.

## Not available

- **Fake Active Directory accounts** (`phantom-ad-credentials`, `win-groups-xml`, `win-unattend-xml`, and the `ad` form of `phantom_account`) and **decoy hostnames under your own internal domain** (`hostname-internal-inventory`, the `internal` form of `hostname`). Your configuration accepts these templates, but nothing is placed for them, and `plan`, `coverage` and `test_fire` report them as unavailable.
- **Successful sign-ins under a phantom account do not alert.** Only failed sign-ins do. If a planted name later becomes a real account, remove or rotate that decoy.
- **Excel and PDF documents.** Documents are Word (`docx`) or SVG (`svg`).
- **Decoys on sensors that run in containers, including Kubernetes DaemonSet sensors, need a writable view of the host's files.** By default these sensors see the host read-only (or not at all) and get no decoys; the host says why. Mounting the host's files writable is an opt-in: see [Decoys and writable host mounts](../../../../2-sensors-deployment/endpoint-agent/containers/clusters.md#decoys-and-writable-host-mounts). On nodes whose own root is read-only by design (Bottlerocket, Talos, Container-Optimized OS), decoys go only where the node has writable file systems. A sensor installed on the node itself is covered.
- **Decoys need a recent sensor.** Hosts whose sensor is older than 5.5.0 get no decoys and show the cause "sensor too old". See [Sensor requirements](decoys.md#sensor-requirements-for-placement).
- **The extension does not respond on its own.** It never isolates, tags or starts anything. Write your own D&R rule: see [Respond to a hit](detections.md#respond-to-a-hit).

## Sensors and platforms

- **Hosts that can't report file activity get no decoys.** That covers Windows sensors whose kernel acquisition is not running, Linux sensors with no kernel monitoring (for example in an unprivileged container), and Macs whose system extension is not running. They are planned again by themselves once kernel monitoring starts. See [Hosts that can't report file activity](board.md#hosts-that-cant-report-file-activity).
- **Sensor modes.** Sensors in `lc:epp` or `lc:sleeper` mode get no decoys. Sensors in `lc:response` or performance mode get decoys that alert on use only. The extension never changes a sensor's mode.
- **File systems.** Decoys go only on the host's own local disks. A folder on a network or FUSE file system, on Linux a volume that is not ext2/3/4, XFS, Btrfs, ZFS, F2FS, tmpfs or overlay or a loop-device mount (a disk image), on macOS a volume off the boot disk (an attached disk image or an external drive), or on Windows a volume that is not NTFS or ReFS or a folder held by a cloud-files provider (OneDrive Known Folder Move) gets no decoy, and the decoy says why. See [Sensor requirements for placement](decoys.md#sensor-requirements-for-placement).
- **Decoys someone locked.** A decoy that another program holds open, or whose flags forbid changes (`chflags uchg` on macOS, `chattr +i` on Linux), keeps alerting, but it cannot be removed while that lasts (one held open also cannot be re-checked). An uninstall lists such a decoy as left behind. See [Sensor requirements for placement](decoys.md#sensor-requirements-for-placement).
- **How file reads are reported.** On Windows a read is reported once per file each time a different process reads it, and never for the process that created the file. On macOS every open counts as a read, including opens for writing. On Linux an open for read-write is reported as a modification, which also alerts.
- **Busy Linux servers.** The Linux file collector can drop records under load, so a decoy read on a very busy server can be missed.
- **DNS lookups.** Windows sensors report failed lookups. Linux and macOS sensors report a lookup only if the name resolves.
- **Command lines** are truncated at 511 bytes on Linux eBPF sensors.
- **Watch rules.** A sensor keeps at most 100 Exfil watch rules, shared with everything else you collect on it. See [Watch-rule budget](decoys.md#watch-rule-budget).
- **Sensor tags.** The platform keeps 256 tags per sensor. On a sensor already at that limit, decoys are placed but their read, modify and delete alerts do not reach it.

## Detection

- **A decoy used outside LimaCharlie's view is not caught.** Decoy keys copied to another machine and used against the real service fail there, and nothing is reported. The read of the file on the original host is still caught.
- **Copied decoys** on another host raise use and command-line hits, not plain read or modify hits, unless that host holds a decoy of the same template. See [Copied decoys](decoys.md#copied-decoys).
- **The first minutes of a new template on a host.** A sensor picks up the read and modify rules of a template about every 5 minutes, so a plain read right after the first decoy of a template lands on a host can be missed. Use alerts are not affected.
- **Only a hit seen by the decoy's own sensor can act on the host.** A secret used over the network and a sign-in with a phantom account carry a source address, and an address does not prove which machine used the secret. These hits raise their detection, but they have no [host copy](detections.md#the-host-copy-deception_host_hit), so a response rule cannot isolate a host for them.
- **Approving a reader needs what the event names.** On Windows a reader is approved by its code signer, and on Linux and macOS by its program path. A read whose event names neither keeps alerting. `list_readers` shows these reads with the reason. See [Reader allowlist](configuration.md#reader-allowlist).
- **Some Spotlight reads on macOS keep alerting even when approved.** On current sensors, the reads of Spotlight's worker (`mdworker_shared`) are reported under `/usr/libexec/xpcproxy`, the launcher that started it, and `xpcproxy` is never approved by path: approving it would approve every program launchd starts, a user's own LaunchAgent included. So an `mdworker_shared` entry approves nothing until the sensor reports the worker's own path, and those reads keep alerting. Reads reported under `mds` and `mds_stores` are approved once you add their entries. More generally, on macOS a process that replaces its program with another one is reported under the program it started as, which is why macOS path entries refuse `/bin`, `/usr/bin` and launchers.
- **A Lookup that can't be read approves nothing**, so the reads it was meant to approve alert. It never hides a read.
- **Documents depend on the viewer.** Word's Protected View blocks the image until **Enable Editing**, and an SVG loads its image only in a browser. Following the document's visible link raises a hit from any viewer. See [Documents](drops.md#documents).
- **Mail sandboxes look like people.** A mail security product that opens links in a real browser raises a critical token hit. Start such tokens in observe mode. See [Link previews](drops.md#link-previews-and-mail-scanners).
- **Sign-in sources.** Phantom accounts depend on your identity provider logging failed sign-ins for unknown usernames. Entra ID sign-in logs need Entra ID P1 or P2, and Google Workspace is not supported. Confirm with a test sign-in against your tenant before you rely on them. Deception does not alert when a sign-in source goes quiet: monitor your Entra ID and Okta sources yourself.
- **Latency.** Cloud sign-in logs add their own delay. A file read that happens while the extension is working on that decoy can be held for about 40 minutes, or longer under a backlog, while the extension rules out its own activity.
- **Duplicate hits.** In rare failure cases a hit is delivered more than once, with the same `hit_id`. Deduplicate on `hit_id` if you need exactly-once handling.
- **Edited shipped rules are not judged.** If you edit a shipped detection rule, `coverage` reports it as `unverified (rule edited: <rule>)`. See [Rule integrity](decoys.md#rule-integrity).

## Security

- **On Windows, test-fire runs a small probe program** that the sensor keeps in its own data folder. Application control or attack-surface-reduction rules may block it; the test then reports that the test probe could not run. Placement itself runs inside the sensor and is not affected.
- **Decoys are placed by the sensor, and anyone who can task the sensor can read them.** No program is copied to the host and no payload is stored in your organization. The file content travels in the placement task, which is never written to the audit log or to the sensor's receipt, but a person who is allowed to task the sensor (`sensor.task`) or to read the host's files can read a decoy.
- **People with read access to your organization can learn some decoys** from detections, placement events and the files on disk. No request returns the secret of a decoy placed on a host. A token's value is returned by `create_drop`, `get_drop` and `rotate_drop`, because you paste it: treat those answers as secret.
- **Names are per organization, not per attacker.** Decoy names and the fake services' answers differ in every organization, but someone who has seen decoys in your environment can learn your names. `rotate` replaces secrets and paths.
