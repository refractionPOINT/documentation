# Reference: Endpoint Agent Commands

## What a successful task means

Sending a task succeeds once LimaCharlie has written the command to the sensor's live connection. It does not mean the sensor received the command or ran it. For commands that have one, the reply event listed in the table below is what confirms that the command ran. For commands the table lists with `N/A`, no reply event confirms it.

A sensor's network path can fail without the connection closing, for example when a Wi-Fi link drops or a firewall or NAT device forgets the connection. Until LimaCharlie notices that the connection is dead, a task sent to that sensor can be reported as sent and never arrive. Once LimaCharlie has noticed, tasks fail with a `SENSOR_NOT_CONNECTED` error until the sensor reconnects.

### When the sensor's link is busy

LimaCharlie writes tasks to a sensor one at a time, in order. On a slow link, a large task (a big payload or policy, for example) can still be being written after its own call has been answered. Two answers cover that case. Both come back as HTTP `400` with the code inside the `error` field, after `TASK_SENDING_FAILED`:

| Code | `retry` | Meaning | What to do |
| --- | --- | --- | --- |
| `SENSOR_BUSY` | `true` | Earlier tasks to this sensor are still being written. This task was **not** sent. | Send it again later, once the earlier tasks have arrived. Back off for seconds to minutes rather than retrying at once, since every attempt counts against your [API rate limit](api-rate-limits.md) and the task sits behind the earlier ones anyway. |
| `TASK_DELIVERY_IN_PROGRESS` | `false` | This task was still being written when the call had to answer. It will most likely arrive. | Do **not** send it again: a second copy can run twice. Wait for its reply event, if the command has one. |

For example:

```json
{"error": "lc_error_code:TASK_SENDING_FAILED - lc_error_code:SENSOR_BUSY - 1 earlier tasks to this sensor are still being written after their call was answered, its link is slow; this task was not sent, send it again once they have arrived", "retry": true}
```

On Windows, macOS and Linux sensors, a task sent again with the same idempotent key (the `x-idempotent-key` header) while its first copy is still being written is also answered `TASK_DELIVERY_IN_PROGRESS`, not `SENSOR_BUSY`. A retry loop that reuses the key therefore stops there instead of sending the task twice.

[Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md) and the D&R [`task`](response-actions.md#task) action handle both answers for you.

When a command must reach the sensor, send it with [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md). Until the task's TTL expires, it keeps the task until the sensor confirms receipt, and sends it again each time the sensor reconnects. The `restart` and `upgrade_core` commands send no receipt, so they count as delivered once sent (see the note on that page).

## Supported Commands by OS

For commands which emit a report/reply event type from the agent, the corresponding event type is provided.

| Command | Report/Reply Event | macOS | Windows | Linux | Chrome | Edge |
| --- | --- | --- | --- | --- | --- | --- |
| [app\_control\_policy](#app_control_policy) | [APP\_CONTROL\_POLICY\_REP](edr-events.md#app_control_policy_rep) | ☑️ | ☑️ |  |  |  |
| [artifact\_get](#artifact_get) | [LOG\_GET\_REP](edr-events.md#log_get_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [cert\_store\_list](#cert_store_list) | [CERT\_STORE\_LIST\_REP](edr-events.md#cert_store_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [container\_list](#container_list) | [CONTAINER\_LIST\_REP](edr-events.md#container_list_rep) |  |  | ☑️ |  |  |
| [crash\_dump\_info](#crash_dump_info) | [CRASH\_DUMP\_INFO\_REP](edr-events.md#crash_dump_info_rep) |  | ☑️ |  |  |  |
| deny\_tree | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [dir\_find](#dir_find) | [DIR\_FIND\_REP](edr-events.md#dir_find_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [dir\_find\_hash](#dir_findhash) | [DIR\_FINDHASH\_REP](edr-events.md#dir_findhash_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [dir\_list](#dir_list) | [DIR\_LIST\_REP](edr-events.md#dir_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [dns\_resolve](#dns_resolve) | [DNS\_REQUEST](edr-events.md#dns_request) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [doc\_cache\_get](#doc_cache_get) | [GET\_DOCUMENT\_REP](edr-events.md#get_document_rep) | ☑️ | ☑️ |  |  |  |
| [get\_debug\_data](#get_debug_data) | [DEBUG\_DATA\_REP](edr-events.md#debug_data_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [exfil\_add](#exfil_add) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [exfil\_del](#exfil_del) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [exfil\_get](#exfil_get) | [GET\_EXFIL\_EVENT\_REP](edr-events.md#get_exfil_event_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_del](#file_del) | [FILE\_DEL\_REP](edr-events.md#file_del_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_get](#file_get) | [FILE\_GET\_REP](edr-events.md#file_get_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_grep](#file_grep) | [FILE\_GREP\_REP](edr-events.md#file_grep_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_hash](#file_hash) | [FILE\_HASH\_REP](edr-events.md#file_hash_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_info](#file_info) | [FILE\_INFO\_REP](edr-events.md#file_info_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_mov](#file_mov) | [FILE\_MOV\_REP](edr-events.md#file_mov_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_place](#file_place) | [FILE\_PLACE\_REP](edr-events.md#file_place_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_remove](#file_remove) | [FILE\_REMOVE\_REP](edr-events.md#file_remove_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [file\_verify](#file_verify) | [FILE\_VERIFY\_REP](edr-events.md#file_verify_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [fim\_add](#fim_add) | [FIM\_ADD](edr-events.md#fim_add) | ☑️ | ☑️ | ☑️ |  |  |
| [fim\_del](#fim_del) | [FIM\_REMOVE](edr-events.md#fim_remove) | ☑️ | ☑️ | ☑️ |  |  |
| [fim\_get](#fim_get) | [FIM\_LIST\_REP](edr-events.md#fim_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [force\_sync](#force_sync) | FORCE\_SYNC\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [hidden\_module\_scan](#hidden_module_scan) | [HIDDEN\_MODULE\_DETECTED](edr-events.md#hidden_module_detected) |  | ☑️ | ☑️ |  |  |
| [history\_dump](#history_dump) | [HISTORY\_DUMP\_REP](edr-events.md#history_dump_rep) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [log\_get](#log_get) | [LOG\_GET\_REP](edr-events.md#log_get_rep) | ☑️ | ☑️ | ☑️ |  |  |
| logoff | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [mem\_find\_handle](#mem_find_handle) | [MEM\_FIND\_HANDLES\_REP](edr-events.md#mem_find_handles_rep) |  | ☑️ |  |  |  |
| [mem\_find\_string](#mem_find_string) | [MEM\_FIND\_STRING\_REP](edr-events.md#mem_find_string_rep) | ☑️ | ☑️ | ☑️ |  |  |
| mem\_handles | [MEM\_HANDLES\_REP](edr-events.md#mem_handles_rep) |  | ☑️ |  |  |  |
| [mem\_map](#mem_map) | [MEM\_MAP\_REP](edr-events.md#mem_map_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [mem\_read](#mem_read) | [MEM\_READ\_REP](edr-events.md#mem_read_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [mem\_strings](#mem_strings) | [MEM\_STRINGS\_REP](edr-events.md#mem_strings_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [netstat](#netstat) | [NETSTAT\_REP](edr-events.md#netstat_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_autoruns](#os_autoruns) | [OS\_AUTORUNS\_REP](edr-events.md#os_autoruns_rep) | ☑️ | ☑️ |  |  |  |
| [os\_drivers](#os_drivers) | N/A |  | ☑️ |  |  |  |
| [os\_kill\_process](#os_kill_process) | [OS\_KILL\_PROCESS\_REP](edr-events.md#os_kill_process_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_packages](#os_packages) | [OS\_PACKAGES\_REP](edr-events.md#os_packages_rep) |  | ☑️ | ☑️ | ☑️ | ☑️ |
| [os\_processes](#os_processes) | [OS\_PROCESSES\_REP](edr-events.md#os_processes_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_resume](#os_resume) | [OS\_RESUME\_REP](edr-events.md#os_resume_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_security\_state](#os_security_state) | [OS\_SECURITY\_STATE\_REP](edr-events.md#os_security_state_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_services](#os_services) | [OS\_SERVICES\_REP](edr-events.md#os_services_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_suspend](#os_suspend) | [OS\_SUSPEND\_REP](edr-events.md#os_suspend_rep) | ☑️ | ☑️ | ☑️ |  |  |
| os\_users | [OS\_USERS\_REP](edr-events.md#os_users_rep) |  | ☑️ |  |  |  |
| [os\_version](#os_version) | [OS\_VERSION\_REP](edr-events.md#os_version_rep) | ☑️ | ☑️ | ☑️ |  |  |
| put | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [rejoin\_network](#rejoin_network) | [REJOIN\_NETWORK](edr-events.md#rejoin_network) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [repair\_core\_config](#repair_core_config) | SERVICE\_CONFIG\_REPAIR\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [repo\_list](#repo_list) | [REPO\_LIST\_REP](edr-events.md#repo_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| restart | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [restart\_core](#restart_core) | SERVICE\_RESTART\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [run](#run) | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [seal](#seal) | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [segregate\_network](#segregate_network) | [SEGREGATE\_NETWORK](edr-events.md#segregate_network) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| set\_performance\_mode | N/A | ☑️ | ☑️ | ☑️ |  |  |
| shutdown |  | ☑️ | ☑️ | ☑️ |  |  |
| [toaster\_notify](#toaster_notify) | [TOASTER\_NOTIFY\_REP](edr-events.md#toaster_notify_rep) | ☑️ | ☑️ |  |  |  |
| [uninstall](#uninstall) | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [usb\_list\_devices](#usb_list_devices) | [USB\_DEVICE\_LIST\_REP](edr-events.md#usb_device_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [upgrade\_core](#upgrade_core) | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [yara\_scan](#yara_scan) | [YARA\_DETECTION](edr-events.md#yara_detection) | ☑️ | ☑️ | ☑️ |  |  |
| yara\_update | N/A | ☑️ | ☑️ | ☑️ |  |  |
| epp\_status | [EPP\_STATUS\_REP] | ☑️ |  |  |  |  |
| [epp\_scan](#epp_scan) | [EPP\_SCAN\_REP] | ☑️ |  |  |  |  |
| [epp\_list\_exclusions](#epp_list_exclusions) | [EPP\_LIST\_EXCLUSIONS\_REP] | ☑️ |  |  |  |  |
| [epp\_add\_exclusion](#epp_add_exclusion) | [EPP\_ADD\_EXCLUSION\_REP] | ☑️ |  |  |  |  |
| [epp\_rem\_exclusion](#epp_rem_exclusion) | [EPP\_REM\_EXCLUSION\_REP] | ☑️ |  |  |  |  |
| [epp\_list\_quarantine](#epp_list_quarantine) | [EPP\_LIST\_QUARANTINE\_REP] | ☑️ |  |  |  |  |

## Command Descriptions

### app_control_policy

Report the [Application Control](../5-integrations/extensions/limacharlie/app-control.md)
policy the sensor is actually running: its mode, stance and generation, the
signing keys the sensor accepts a policy from, where the cached copy of the
policy lives on the host, and the rules themselves. Use it to confirm that a
host received the policy you expect, or to find out why a sensor refuses the
policies it is sent.

A host with no policy installed still answers, with mode `0` (off) and no
rules. That is the expected state before the first policy reaches it.

The command only reads. It changes nothing on the host.

> **Note:** Requires sensor version 5.4.0 or later, 5.4.4 on Linux. Older sensors silently drop the request.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Reading the reply.** `APP_CONTROL_STATUS` is the same status block the sensor
sends in its `SYNC`, plus `APP_CONTROL_KEY_ID`, the ids of the policy signing
keys the sensor holds. When a policy was refused, `APP_CONTROL_STATUS` carries
`APP_CONTROL_REFUSED` with the refused generation and the reason. Compare the
two to tell the causes apart:

| What the reply shows | Likely cause |
| --- | --- |
| Refusal reason `24` (unknown signing key), and the policy's key id is not in `APP_CONTROL_KEY_ID` | A key rotation reached the cloud before this sensor |
| `APP_CONTROL_KEY_ID` absent | The sensor was never given a policy signing key |
| Refusal reason `21` (invalid signature), and the key id is in `APP_CONTROL_KEY_ID` | The policy was altered after it was signed |

The refusal reasons are listed under [Managed alerts](../5-integrations/extensions/limacharlie/app-control.md#managed-alerts).

The reply lists at most 256 rules. `APP_CONTROL_N_RULES` always gives the
policy's true rule count, so a reply listing fewer rules than that was
capped.

**Response Event:** [APP_CONTROL_POLICY_REP](edr-events.md#app_control_policy_rep)

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'app_control_policy'
```

---

### artifact_get

Collect one or more artifacts from a sensor and upload them to Artifact Collection.

Exactly one of `--file` or `--root-dir` must be given. `--root-dir`
selects the bounded multi-file mode, which walks a directory tree and uploads
every file matching the include expressions, subject to the budgets below.

To collect a Windows Event Log once, copy its `.evtx` file with `--file` (see the `log_get` example below).
For continuous collection of Windows Event Logs or macOS Unified Logs, use an Artifact Collection rule.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--file`: Single file path to collect from the sensor
- `--root-dir`: Root directory for bounded multi-file retrieval
- `-x, --file-exp` (optional): Glob to retrieve under `--root-dir`, repeatable; defaults to all files
- `-X, --exclude-exp` (optional): Glob to exclude under `--root-dir`, repeatable
- `-d, --depth` (optional): Maximum directory depth for multi-file retrieval (default: 6, max: 32)
- `--max-files` (optional): Maximum files to upload (default: 25, max: 100)
- `--max-file-size` (optional): Maximum size in bytes of each uploaded file (default: 8388608, max: 67108864)
- `--max-total-bytes` (optional): Maximum bytes uploaded across all files (default: 67108864, max: 1073741824)
- `--max-files-scanned` (optional): Maximum filesystem entries to examine (default: 250000)
- `--max-seconds` (optional): Wall-clock discovery budget in seconds (default: 120, max: 900)
- `--type` (optional): Artifact type (e.g., "pcap")
- `--payload-id` (optional): Idempotent payload ID for the request (auto-generated if not
  provided). Not valid with `--root-dir`; multi-file mode generates one payload ID per file.
- `--days-retention` (optional): Number of days the artifact should be retained (default: 30)
- `--is-ignore-cert` (optional): If set, the sensor will ignore SSL certificate mismatches during artifact upload

**Response Event:** LOG_GET_REP

**Usage Examples:**

```bash
limacharlie task send --sid <SID> --task 'artifact_get --file "C:\\Windows\\System32\\drivers\\etc\\hosts"'
```

Collect every `.conf` file under `/etc`, at most 10 files and 8 MB in total:

```bash
limacharlie task send --sid <SID> --task 'artifact_get --root-dir /etc -x "*.conf" --max-files 10 --max-total-bytes 8388608'
```

**Sample Response (multi-file):**

```json
{
  "event": {
    "FILES": [
      {
        "FILE_PATH": "/etc/ssh/sshd_config",
        "PAYLOAD_ID": "4e6f2f1a-2c3d-4b5e-8a90-1f2e3d4c5b6a",
        "ERROR": 200
      }
    ],
    "SCAN_ENTRIES_SCANNED": 812,
    "SCAN_FILES_SCANNED": 137,
    "SCAN_BYTES_PROCESSED": 48213,
    "SCAN_IS_TRUNCATED": 0,
    "SCAN_STOPPED_REASON": "complete"
  }
}
```

Each entry reports the per-file upload status in `ERROR` (200 on success), with
`ERROR_MESSAGE` present when an individual file fails. A partial run still
returns the files it did upload.

---

### cert_store_list

List the certificates a host trusts, store by store: each certificate's SHA-256
and SHA-1 fingerprints, subject, issuer, serial number and validity period. Use
it to find hosts that still trust a distrusted root, to spot a root certificate
planted for TLS interception by diffing hosts against a baseline, or to inventory
which certificates are about to expire.

The command only reads. It never adds, removes or changes a certificate, and it
starts no process on the host.

> **Note:** Requires sensor version 5.4.2 or later. Older sensors silently drop the request.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--store <text>` (optional): Only list the stores whose label contains this
  text. The match is case-insensitive and on part of the label, not the whole of
  it. Omit it to list every store on the host. An explicitly empty value
  (`--store ''`) is rejected rather than read as "every store".
- `--max-results <n>` (optional): Maximum number of certificates to report, from
  1 to 10000. When omitted the agent reports up to 2000. A value above 10000 is
  rejected when the command is issued.

**Store labels.** Each certificate in the reply carries the label of the store it
was found in, as `CERT_STORE`, and `--store` matches against that label. Running
the command once without `--store` shows the exact labels on a host.

| Platform | Stores read | Label |
| --- | --- | --- |
| Windows | The machine certificate stores `ROOT`, `CA`, `AuthRoot`, `Disallowed`, `TrustedPublisher` and `TrustedPeople` | `LocalMachine\ROOT`, `LocalMachine\CA`, and so on |
| Windows | Certificates pushed into those stores by Group Policy | `LocalMachineGroupPolicy\ROOT`, `LocalMachineGroupPolicy\CA`, ... |
| Windows | Certificates pushed into those stores by enterprise (Active Directory) policy | `LocalMachineEnterprise\ROOT`, `LocalMachineEnterprise\CA`, ... |
| Linux | The system CA bundles that exist on the host: `/etc/ssl/certs/ca-certificates.crt`, `/etc/pki/tls/certs/ca-bundle.crt`, `/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem`, `/etc/ssl/ca-bundle.pem`, `/etc/ssl/cert.pem`, `/etc/pki/tls/cacert.pem` | The file's path |
| Linux | Every certificate file in the trust anchor directories, where an administrator places a root before the bundle is regenerated: `/usr/local/share/ca-certificates`, `/etc/pki/ca-trust/source/anchors`, `/usr/share/pki/trust/anchors`, `/etc/ca-certificates/trust-source/anchors` | The file's path |
| Linux | Java keystores: `/etc/ssl/certs/java/cacerts`, `/etc/pki/ca-trust/extracted/java/cacerts`, and the `cacerts` of each JDK under `/usr/lib/jvm` | The file's path |
| macOS | The system root certificates | `SystemRoots` |
| macOS | The administrator and system trust settings | `TrustSettings.Admin`, `TrustSettings.System` |
| macOS | The System keychain | `System.keychain` |
| macOS | Each user's login keychain | Its path, such as `/Users/jdoe/Library/Keychains/login.keychain-db` |

On Windows, a certificate is reported once, under the store it is actually
stored in: a root pushed by Group Policy appears as
`LocalMachineGroupPolicy\ROOT` and not a second time as `LocalMachine\ROOT`.
Per-user Windows certificate stores are not read.

Because the match is on part of the label:

| `--store` value | Matches |
| --- | --- |
| `ROOT` | `LocalMachine\ROOT`, `LocalMachineGroupPolicy\ROOT`, `LocalMachineEnterprise\ROOT`, and also `LocalMachine\AuthRoot` |
| `LocalMachine\ROOT` | `LocalMachine\ROOT` only |
| `Disallowed` | The Windows certificates explicitly distrusted on the host |
| `ca-certificates.crt` | The Debian and Ubuntu system bundle |
| `anchors` | Every file in the Red Hat, SUSE and Arch anchor directories |
| `cacerts` | Every Java keystore |
| `keychain` | `System.keychain` and every login keychain |

**What each certificate carries.** The fingerprints are computed over the
certificate's exact bytes, so they match what `openssl x509 -fingerprint`,
`certutil` or `security` print for the same certificate. A certificate that
cannot be parsed is still reported, with its fingerprints and a parse-error
flag, because a malformed certificate in a trust store is itself worth knowing
about. The fields are described under
[CERT_STORE_LIST_REP](edr-events.md#cert_store_list_rep).

Each certificate that parses also reports its key algorithm, key size or curve,
signature algorithm and a post-quantum readiness status (`PQ_STATUS`), so one
command inventories which trusted certificates are weak today (RSA under 2048
bits, SHA-1 or MD5 signatures) and which will need replacing. These fields
require the first sensor release after 5.4.5. See
[Certificate and signature cryptography](edr-events.md#certificate-and-signature-cryptography).

**Bounds.** The listing is bounded so it cannot run away on a host with an
unusually large store. When a bound stops it, the reply says so with
`IS_TRUNCATED` set to `1` and `SCAN_STOPPED_REASON` naming the bound, so a
truncated listing is never mistaken for a complete one.

**Response Event:** [CERT_STORE_LIST_REP](edr-events.md#cert_store_list_rep)

**Usage Examples:**

Every certificate on the host:

```bash
limacharlie task send --sid <SID> --task 'cert_store_list'
```

Only the Windows trusted root stores:

```bash
limacharlie task send --sid <SID> --task 'cert_store_list --store ROOT'
```

Only the Debian or Ubuntu system bundle, reporting at most 500 certificates:

```bash
limacharlie task send --sid <SID> --task 'cert_store_list --store ca-certificates.crt --max-results 500'
```

---

### container_list

Inventory the containers running on a Linux host, and optionally the local
container images, across the Docker, containerd, Podman and CRI-O runtimes.

Containers are discovered from cgroups, so they are reported even when no
container daemon is reachable. Docker and Podman can supply the image reference,
digest, state and creation time. On Kubernetes nodes, sensors with CRI v1
support can also report the namespace, pod, container name and image for running
containers. Records the runtime cannot fully enrich are marked
`CONTAINER_IS_PARTIAL`. This includes records discovered only through cgroups
and records named from kubelet log symlinks. See
[CONTAINER_LIST_REP](edr-events.md#container_list_rep) for details.

**Platforms:** Linux

**Parameters:**

- `--runtime` (optional): Runtime to query: `docker`, `containerd`, `podman`, `crio`, or `all` (default: `all`)
- `--include-images` (optional): Also list local Docker/Podman images
- `--include-stopped` (optional): Also list stopped Docker/Podman containers
- `--limit` (optional): Maximum total records (default: 500, max: 5000)

**Response Event:** CONTAINER_LIST_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'container_list --runtime docker --include-images'
```

**Sample Response:**

```json
{
  "event": {
    "CONTAINERS": [
      {
        "CONTAINER_ID": "b66423fa5cb15cb7dad7ee901e91d4e022916fdc977ba43c30b8ca2f953e8d79",
        "CONTAINER_RUNTIME": "docker",
        "NAME": "web-frontend",
        "CONTAINER_IMAGE_REF": "nginx:1.27",
        "CONTAINER_IMAGE_DIGEST": "9c2b0f6cd1a54e5f3f8c2b1d7e4a09b3c65d8e2f1a4b7c093d6e5f8a2b1c4d7e",
        "STATE": "running",
        "PROCESS_ID": 4812
      }
    ],
    "SCAN_ENTRIES_SCANNED": 217,
    "CONTAINER_DAEMON_ERRORS": 0,
    "CONTAINER_IS_PARTIAL": 0,
    "SCAN_IS_TRUNCATED": 0
  }
}
```

---

### crash_dump_info

List and analyze the kernel crash dumps (blue screens) a Windows host has
written. For each dump the sensor reports the stop code and its parameters,
when the crash happened and on which Windows build, the drivers that were
loaded, the crashing thread's stack resolved to modules, and the drivers the
evidence implicates, strongest first. Use it to answer "which driver crashed
this host?" without collecting the dump and opening it in a debugger.

The analysis runs on the host and needs no debugging symbols. The command only
reads: it never deletes or changes a dump.

> **Note:** Requires sensor version 5.4.2 or later. Older sensors silently drop the request.

**Platforms:** Windows

**Parameters:**

- `--file-path <path>` (optional): Analyze this one dump instead of listing.
- `--limit <n>` (optional): Maximum number of dumps to report, from 1 to 50.
  When omitted the agent reports up to 10. A value above 50 is rejected when
  the command is issued.
- `--force` (optional): List every dump on the host, newest first, instead of
  only the dumps written since the last listing.

**Where it looks.** The sensor reads the dump locations Windows is configured
with under `HKLM\SYSTEM\CurrentControlSet\Control\CrashControl`:

- the small memory dumps, in `MinidumpDir` (by default `%SystemRoot%\Minidump`)
- the memory dump, `DumpFile` (by default `%SystemRoot%\MEMORY.DMP`)
- the live kernel reports under `%SystemRoot%\LiveKernelReports`. The kernel
  writes these without stopping the machine, so they are not crashes, and the
  reply marks them with `CRASH_DUMP_IS_LIVE`

Only a small memory dump carries the driver list and the stack. For a dump of
any other kind the reply carries the stop code, its parameters and the machine
details, but no driver, stack or culprit fields: finding them in a larger dump
needs symbols an endpoint does not have.

**The three ways to run it:**

| Invocation | What it reports |
| --- | --- |
| `crash_dump_info` | The dumps written since the previous plain `crash_dump_info`, oldest first |
| `crash_dump_info --force` | Every dump on the host, newest first |
| `crash_dump_info --file-path <path>` | That one dump |

A plain listing remembers where it stopped, so calling it repeatedly pages
through a backlog of dumps without skipping or repeating one. This makes it
suitable for running on a schedule to collect each new crash once. `--force`
and `--file-path` do not move that position.

The position moves when the reply is built, not when it reaches the cloud. If
a reply to a plain listing is lost, run the command with `--force` to see the
dumps it held.

**Response Event:** [CRASH_DUMP_INFO_REP](edr-events.md#crash_dump_info_rep)

**Usage Examples:**

The dumps written since the last listing:

```bash
limacharlie task send --sid <SID> --task 'crash_dump_info'
```

The 5 most recent dumps on the host:

```bash
limacharlie task send --sid <SID> --task 'crash_dump_info --force --limit 5'
```

One dump:

```bash
limacharlie task send --sid <SID> --task 'crash_dump_info --file-path "C:\\Windows\\Minidump\\102526-12345-01.dmp"'
```

---

### dir_list

List files and directories at a specified path on the endpoint.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `rootdir` (positional): Root directory where to begin the listing from
- `fileexp` (positional): File name expression supporting basic wildcards like `*` and `?` (e.g., "*.exe")
- `-d, --depth` (optional): Maximum depth of the listing, defaults to a single level

**Response Event:** DIR_LIST_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'dir_list "C:\\Windows\\System32" "*.exe" --depth 1'
```

**Sample Response:**

```json
{
  "event": {
    "DIRECTORY_LIST": [
      {
        "FILE_PATH": "C:\\Windows\\System32\\cmd.exe",
        "FILE_SIZE": 289792,
        "LAST_MODIFIED": 1579000000
      }
    ]
  }
}
```

---

### dir_find

Search a directory tree for files matching metadata criteria, and optionally
return their hashes. This is the general form of
[dir\_findhash](#dir_findhash): it can filter on size, modification time and
hash at once, and it is bounded by explicit time, entry and byte budgets so a
search cannot run away on a large filesystem.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `rootDir` (positional, required): Root directory to search
- `-x, --file-exp` (optional): Glob to include, repeatable; defaults to all files
- `-X, --exclude-exp` (optional): Glob to exclude, repeatable; matching directories are pruned
- `-d, --depth` (optional): Maximum directory depth (default: 1, max: 32)
- `--min-size` (optional): Minimum file size in bytes
- `--max-size` (optional): Maximum file size in bytes
- `--newer-than` (optional): Only files modified after this Unix epoch second
- `--older-than` (optional): Only files modified before this Unix epoch second
- `--hash` (optional): MD5, SHA-1 or SHA-256 digest to match, repeatable
- `--with-hashes` (optional): Return MD5, SHA-1 and SHA-256 for every hit
- `--limit` (optional): Maximum results (default: 1000, max: 10000)
- `--max-files-scanned` (optional): Maximum filesystem entries to examine (default: 250000, max: 5000000)
- `--max-seconds` (optional): Wall-clock budget in seconds (default: 120, max: 900)
- `--max-bytes` (optional): Maximum bytes read for hashing (default: 1073741824)
- `--one-file-system` (optional): Do not cross filesystem boundaries
- `--include-dirs` (optional): Also return matching directories

**Response Event:** DIR_FIND_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'dir_find "C:\\Users" -x "*.exe" -X "AppData" --depth 4 --newer-than 1756684800 --with-hashes'
```

**Sample Response:**

```json
{
  "event": {
    "FILES": [
      {
        "FILE_PATH": "C:\\Users\\jdoe\\Downloads\\setup.exe",
        "FILE_SIZE": 481232,
        "MODIFICATION_TIME": 1756771200000,
        "HASH_MD5": "77a097c81e679798f68f968be1498620",
        "HASH_SHA1": "55c92f35ad24bc59ca2ea74028203ae3a3a7d493",
        "HASH": "aeb6310a1ac57c1beb98d74361c58b056522780c1b4d60e7a6c605ecaed47e01"
      }
    ],
    "SCAN_ENTRIES_SCANNED": 18422,
    "SCAN_FILES_SCANNED": 15310,
    "SCAN_BYTES_PROCESSED": 4812331,
    "SCAN_IS_TRUNCATED": 0,
    "SCAN_STOPPED_REASON": "complete"
  }
}
```

---

### dir_findhash

Search for files matching a specific hash across a directory tree.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `dir_path` (required): Root directory to search
- `hash` (required): Hash value to search for (MD5, SHA1, or SHA256)
- `depth` (optional): Maximum recursion depth

**Response Event:** DIR_FINDHASH_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> dir_findhash --dir_path "/var" --hash <HASH_VALUE>
```

---

### dns_resolve

Perform DNS resolution on the endpoint to determine what DNS server responds.

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:**

- `hostname` (required): Hostname to resolve

**Response Event:** DNS_REQUEST

**Usage Example:**

```bash
limacharlie sensor task <SID> dns_resolve --hostname "example.com"
```

---

### doc_cache_get

Retrieve a previously cached document from the sensor's local cache.

**Platforms:** macOS | Windows

**Parameters:**

- `hash` (required): Hash of the cached document

**Response Event:** GET_DOCUMENT_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> doc_cache_get --hash <DOC_HASH>
```

---

### exfil_add

Start sending an event type from this sensor to the cloud. Which events a sensor sends is decided by the organization's [exfil rules](../5-integrations/extensions/limacharlie/exfil.md); `exfil_add` adds an event to that for one sensor, for example to turn a verbose event on for a single host while it is being investigated, or from a D&R rule that wants more context after a match.

The add is held in memory only. Nothing is persisted, so a sensor restart clears every ad-hoc add. Older sensors also dropped every ad-hoc add whenever the organization's exfil rules were updated.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `event` (required, positional): Name of the event type to start sending, for example `NEW_PROCESS` or `DNS_REQUEST`
- `--expire` / `-e` (optional): Number of seconds after which the sensor stops sending the event. Without it the add is permanent.

**How long an add lasts:**

- Without `--expire`, the event is sent until `exfil_del` removes it or the sensor restarts. Repeating the command adds nothing (the receipt is still `0`), and one `exfil_del` undoes it.
- With `--expire N`, the event is sent for `N` seconds. Each such add is counted separately and an expiry only ends the add it belongs to, so a D&R rule that re-issues `exfil_add EVENT --expire N` on every match keeps the event on until `N` seconds after the *last* match.
- Adding an event the sensor is already sending succeeds with `0`.

**Response Event:** [RECEIPT](edr-events.md#receipt)

| `ERROR` | Meaning |
| --- | --- |
| `0` | The event is now being sent, or already was |
| `31` | No event was given, or the add could not be recorded |

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'exfil_add NEW_PROCESS'
limacharlie task send --sid <SID> --task 'exfil_add DNS_REQUEST --expire 3600'
```

From a D&R rule, re-issued on every match so the event stays on while the activity continues:

```yaml
# Response
- action: task
  command: exfil_add NEW_PROCESS --expire 600
```

---

### exfil_del

Stop sending an event type from this sensor. One command takes back one reason the event is being sent, in this order:

1. A permanent `exfil_add` of that event, if there is one.
2. Otherwise one expiring `exfil_add` of it: the one that would have kept the event on longest.
3. Otherwise the organization's own exfil rule entry for that event. That entry comes back the next time the sensor receives its exfil rules, so this silences the event until the next rules update or sensor restart; it does not change the rules.

Like `exfil_add`, the change is held in memory only and does not survive a sensor restart.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `event` (required, positional): Name of the event type to stop sending

**Response Event:** [RECEIPT](edr-events.md#receipt)

| `ERROR` | Meaning |
| --- | --- |
| `0` | One reason to send the event was removed |
| `87` | No event was given |
| `1168` | Nothing left to remove: the sensor is not sending that event |

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'exfil_del NEW_PROCESS'
```

---

### exfil_get

List the event types this sensor is currently sending to the cloud. The reply's `LIST_NOTIFICATIONS` holds one entry per reason an event is sent: the organization's exfil rules first, then permanent `exfil_add` entries, then expiring ones. An event added on top of a rule, or added several times with `--expire`, therefore appears more than once, and `exfil_del` removes one entry at a time.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** [GET_EXFIL_EVENT_REP](edr-events.md#get_exfil_event_rep)

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'exfil_get'
```

---

### file_del

Delete a file from the endpoint filesystem.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file_path` (required): Path to the file to delete

**Response Event:** FILE_DEL_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> file_del --file_path "/tmp/suspicious_file"
```

---

### file_get

Retrieve a file from the endpoint and upload it to LimaCharlie cloud storage.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file_path` (required): Path to the file to retrieve

**Response Event:** [FILE_GET_REP](edr-events.md#file_get_rep)

**Linux kernel files.** On Linux, most files under `/proc`, and those under
`/sys/kernel/security`, report a size of 0 even though they hold data. Files
under `/sys` report 4096 whatever they hold. Sensors from version 5.4.2 read
such a file to its end, up to the usual size limit, and report the size they
actually read. Kernel state such as `/proc/sys/kernel/yama/ptrace_scope`,
`/proc/modules`, `/proc/cmdline` and `/sys/kernel/security/lockdown` can
therefore be retrieved with `file_get`. Older sensors return no content for
these files.

Sensors from version 5.4.2 also add `IS_TRUNCATED` to the reply. It is `1`
when the file continues past what was returned, because of the size limit or
because the read failed partway. Use it, rather than comparing `FILE_SIZE` with
the size of the content, to tell whether you received the whole file. Other
things that report a size of 0, such as an empty file, a device or a named
pipe, come back empty and are never read, since reading one could wait
forever.

**Usage Example:**

```bash
limacharlie sensor task <SID> file_get --file_path "C:\\Windows\\System32\\calc.exe"
```

Reading a Linux kernel setting:

```bash
limacharlie task send --sid <SID> --task 'file_get /proc/sys/kernel/yama/ptrace_scope'
```

---

### file_grep

Search the contents of files under a directory tree for one or more literal
byte patterns. Patterns are literal, not regular expressions.

Use `--no-content` to return only the path, pattern index, offset and length of
each match and never any file bytes. This lets an operator confirm that a
secret or indicator is present on a host without exfiltrating the surrounding
data.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `rootDir` (positional, required): Root directory to search
- `-p, --pattern` (required): Literal byte pattern to find, repeatable
- `-x, --file-exp` (optional): Glob to include, repeatable; defaults to all files
- `-X, --exclude-exp` (optional): Glob to exclude, repeatable; matching directories are pruned
- `-d, --depth` (optional): Maximum directory depth (default: 1, max: 32)
- `-i, --ignore-case` (optional): Use ASCII case-insensitive matching
- `--context-bytes` (optional): Surrounding bytes to return for each match (max: 4096)
- `--no-content` (optional): Return only path and offsets, never file bytes
- `--max-file-size` (optional): Maximum file size to read in bytes (default: 16777216, max: 67108864)
- `--max-matches-per-file` (optional): Maximum matches returned per file (default: 10, max: 1000)
- `--limit` (optional): Maximum total matches (default: 500, max: 10000)
- `--max-files-scanned` (optional): Maximum filesystem entries to examine (default: 250000, max: 5000000)
- `--max-seconds` (optional): Wall-clock budget in seconds (default: 120, max: 900)
- `--max-bytes` (optional): Maximum bytes read (default: 1073741824)
- `--binary` (optional): Also scan files that contain NUL bytes
- `--one-file-system` (optional): Do not cross filesystem boundaries

**Response Event:** FILE_GREP_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'file_grep /home -x "*.env" -p "AWS_SECRET_ACCESS_KEY" --depth 5 --no-content'
```

**Sample Response:**

```json
{
  "event": {
    "FILE_MATCHES": [
      {
        "FILE_PATH": "/home/jdoe/app/.env",
        "MATCH_PATTERN_INDEX": 0,
        "MATCH_OFFSET": 412,
        "MATCH_LENGTH": 21,
        "FILE_CONTENT": "REJfSE9TVD0xMC4wLjAuNQpleHBvcnQgQVdTX1NFQ1JFVF9BQ0NFU1NfS0VZPXdKYWxyWFV0bkZFTUkvSzdNREVORwoj"
      }
    ],
    "SCAN_ENTRIES_SCANNED": 9014,
    "SCAN_FILES_SCANNED": 7781,
    "SCAN_BYTES_PROCESSED": 33814402,
    "SCAN_IS_TRUNCATED": 0,
    "SCAN_STOPPED_REASON": "complete"
  }
}
```

`MATCH_PATTERN_INDEX` is the zero-based index of the `--pattern` that matched.
`FILE_CONTENT` carries the matched bytes plus any requested context, and is
absent when `--no-content` is used.

---

### file_hash

Calculate cryptographic hashes (MD5, SHA1, SHA256) for a file.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file_path` (required): Path to the file to hash

**Response Event:** FILE_HASH_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> file_hash --file_path "/etc/passwd"
```

**Sample Response:**

```json
{
  "event": {
    "FILE_PATH": "/etc/passwd",
    "HASH": "abc123...",
    "MD5": "def456...",
    "SHA1": "ghi789...",
    "SHA256": "jkl012..."
  }
}
```

---

### file_info

Get detailed metadata about a file without retrieving its contents.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file_path` (required): Path to the file

**Response Event:** FILE_INFO_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> file_info --file_path "C:\\Program Files\\app.exe"
```

**Sample Response:**

```json
{
  "event": {
    "FILE_PATH": "C:\\Program Files\\app.exe",
    "FILE_SIZE": 1048576,
    "CREATED": 1579000000,
    "MODIFIED": 1580000000,
    "ACCESSED": 1581000000
  }
}
```

---

### file_mov

Move or rename a file on the endpoint filesystem.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `src_path` (required): Source file path
- `dst_path` (required): Destination file path

**Response Event:** FILE_MOV_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> file_mov --src_path "/tmp/file.txt" --dst_path "/tmp/renamed.txt"
```

---

### File placement commands: file_place, file_verify, file_remove

Three commands that create a file with given content and owner, check that a path still holds exactly that content, and remove it only if it still does. They never overwrite: if anything exists at the path, nothing changes. [Deception](../5-integrations/extensions/limacharlie/deception.md) uses them to place, check and remove decoy files, and you can use them for any file that must be put in place safely and taken back only if nobody changed it.

**Requirements** (all three commands):

- **Sensor version:** 5.5.0 or later. An older sensor does not run them: it sends only the usual `RECEIPT`, never a reply event of these commands. The sensor reports whether it can run them in its [`DEBUG_DATA_REP`](edr-events.md#debug_data_rep) (see below).
- **Permission:** `sensor.task`. They can change any file on the host as the sensor's account (root or SYSTEM), like `file_del`, `file_mov` and `put`.
- **An expiry on every task.** The task must be sent with an expiry (the `expiry` parameter of the tasking API: a Unix time in seconds, in the future and at most 15 minutes ahead). A task without one, or with a later one, is refused before it is sent. The sensor does not start a task whose expiry has passed, so a task delayed in transit is not run late. Because of this, these commands cannot be sent with `limacharlie sensor task` or from the sensor console, which send no expiry: send them through the API with `expiry`, for example:

    ```bash
    EXPIRY=$(( $(date +%s) + 300 ))
    curl -s -X POST "https://api.limacharlie.io/v1/<SID>" \
      -H "Authorization: Bearer $JWT" \
      --data-urlencode "tasks=file_verify --path /opt/app/config.bak --sha256 <SHA256>" \
      --data-urlencode "expiry=$EXPIRY"
    ```

- **Platforms:** Windows, Linux and macOS. On a Linux sensor that runs in a container, the host's files must be visible and writable to the sensor: see [Decoys on container sensors](../2-sensors-deployment/endpoint-agent/containers/clusters.md#decoys-and-writable-host-mounts).
- **Content is never echoed.** The file's content is not in the reply, not in the command's receipt and not in the audit log of the task.
- One command runs on a sensor at a time. A second one waits up to 5 seconds for the first to finish, then answers `busy` (at once when two already wait, or when the running one is past its deadline). A `busy` command changed nothing and can be sent again.
- Kernel file monitoring must be active on the sensor (see [FILE_CREATE](edr-events.md#file_create)): otherwise the commands answer `no_file_events`. This keeps the sensor's own file activity from being mistaken for someone else's.

A sensor that has the commands says so in its `DEBUG_DATA_REP`: `FILE_PLACE_VERSION` is `1` or more. When a sensor has the commands but cannot run them right now, the reply has no `FILE_PLACE_VERSION`, and carries `FILE_PLACE_UNAVAILABLE` with the reason:

| `FILE_PLACE_UNAVAILABLE` | Meaning |
| --- | --- |
| `no_module_pin` | The sensor's core executable is too old for this feature, and a version change does not replace it. Reinstall the sensor. |
| `pid_namespace` | A containerized sensor on a Linux kernel that cannot identify the sensor's own file activity from inside a container. |
| `no_host_fs` | A Linux sensor in a container that cannot prove it sees the host's root file system: `HOST_FS` is not set or is not a mount of the host's root, the container lacks `SYS_CHROOT` or `SYS_PTRACE` (or the host PID namespace), or it runs in a remapped user namespace (not supported). See [Decoys on container sensors](../2-sensors-deployment/endpoint-agent/containers/clusters.md#decoys-and-writable-host-mounts). |
| `host_fs_read_only` | A Linux sensor in a container whose view of the host's files is read-only. Mount the host's files writable. |
| `state_unwritable` | The sensor cannot write its own state directory. It recovers by itself once a write succeeds. |
| `no_kernel_file_events` | The sensor has no kernel file events on this host. It recovers by itself when kernel acquisition returns. |

While a reason is set, each of the three commands answers `unavailable` with that reason and changes nothing.

---

### file_place

Create a file exclusively with the given content, owner and permissions. The file is written under a temporary name, read back and hashed, given its owner, mode, times and attributes, and only then put at its final name without replacing anything. Anything already at the path, of any kind, is left alone and the answer is `exists`.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--path` (required): absolute path of the file. Absolute and clean for the host (`/…` on Linux and macOS, `X:\…` on Windows), no `.` or `..` component, at most 4096 bytes and 255 per component. On Windows, no UNC or `\\?\` path, no `"<>|*?`, no trailing dot or space, no `:` in a component.
- `--content-b64` (required): the content, standard base64. 1 to 262,144 bytes once decoded.
- `--sha256` (required): SHA-256 of the content, 64 hexadecimal digits. The task is refused when it does not match the content, and the sensor checks it again against what it wrote.
- `--owner` (required): the user that owns the file. On Windows, `DOMAIN\user` is accepted.
- `--tmp-name` (required): the one path component the file is written under before it is put in place: a `.`, then at most 200 bytes of the file's name, a `.`, and 16 lowercase hexadecimal digits. It is never the file's own name. If something is already at that name, the answer is `tmp_exists` and nothing changes.
- `--mode`: Linux and macOS only (refused on Windows). Permission bits as 3 or 4 octal digits, without setuid, setgid or sticky. Default `0600`.
- `--mtime-days`: 0 to 3650. Sets the file's modification and access times that many days in the past. Default 0 (leave the times as created).
- `--create-from`: the file's directory or one of its ancestors. Directories missing below it, at most 8 levels, are created and owned by `--owner`. Without it, the directory must already exist (otherwise `not_found`). A directory that exists is never changed, and a symbolic link on the way is refused (on Windows also a junction, a volume mount point or any other reparse point).
- `--file-attrs`, `--dir-attrs`: Windows only. `hidden`, `system` or `hidden,system`, set on the file and on the created directories (`--dir-attrs` needs `--create-from`).

**Response Event:** [FILE_PLACE_REP](edr-events.md#file_place_rep)

**Usage Example** (the command line, sent with an expiry as described above):

```text
file_place --path /opt/app/config.bak --sha256 <SHA256> --content-b64 <BASE64> --owner root --tmp-name .config.bak.0123456789abcdef --mode 0640 --create-from /opt/app
```

---

### file_verify

Check that a path still holds exactly what was placed. Without `--probe` it writes nothing.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--path` (required): absolute path, as for `file_place`.
- `--sha256`: expected SHA-256. With it the answer is `match`, or `changed` when the file holds other content (the reply's `HASH` says what it holds). Without it the command only observes: the answer is `present` with the `HASH` of what the file holds, or a code that says why it is not a plain file.
- `--probe`: `read` or `modify` (needs `--sha256`). Runs a real read, or a write that gives one byte the value it already has, from a separate short-lived process, so you can check that your monitoring sees an access. The content never changes. The answer is `read` or `modified` (and carries the probe process's id and times).
- `--create-from`: also report the identity of every directory from there down to the file's parent. Nothing is created.
- `--tmp-name` (repeatable, at most 8): report whether each temporary name exists (`present` or `absent`).

**Response Event:** [FILE_VERIFY_REP](edr-events.md#file_verify_rep)

**Usage Example:**

```text
file_verify --path /opt/app/config.bak --sha256 <SHA256> --probe read
```

---

### file_remove

Remove a file only if it is still exactly what was placed, then remove the temporary names and directories the placement created. A file whose content changed, or that has other hard links, is left in place.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--path` (required): absolute path, as for `file_place`.
- `--sha256`: SHA-256 the file must still have. Without it the file's own name is left alone (answer `skipped`) and only the temporary names and directories listed are cleaned. At least one of `--sha256`, `--tmp-name` and `--rm-dir` is required.
- `--rm-dir` (repeatable, at most 8): `<absolute directory>=<identity>`, deepest first, each an ancestor of the path and shallower than the one before. The identity is `<hex>-<hex>`, as reported by the placement. A directory is removed only if it is still the one that was created and is empty.
- `--tmp-name` (repeatable, at most 8): remove each temporary name that is a regular file with one link and at most 262,144 bytes.

**Response Event:** [FILE_REMOVE_REP](edr-events.md#file_remove_rep)

**Usage Example:**

```text
file_remove --path /opt/app/config.bak --sha256 <SHA256> --rm-dir /opt/app=1a2b-3c4d
```

---

#### Result codes of the file placement commands

Every reply carries `FILE_PLACE_RESULT` with one of these. A reply to a command that did not run also carries an `ERROR`.

| Code | Commands | Meaning |
| --- | --- | --- |
| `created` | place | The file was created, written, read back, set up and put in place. |
| `exists` | place | Something exists at the path (any kind). Nothing changed. |
| `tmp_exists` | place | Something exists at the temporary name. Nothing changed. |
| `not_found` | place | A directory that must exist does not. |
| `present` | verify without `--sha256` | One regular file with one link; `HASH` says what it holds. |
| `match` | verify | One regular file with one link, and the content hash is the expected one. |
| `read`, `modified` | verify with `--probe` | The content matches and the probe ran. |
| `absent` | remove, verify | Nothing at the path, or a directory on the way is missing. |
| `skipped` | remove without `--sha256` | The file's own name was not asked about. |
| `removed` | remove | The file was ours and is gone. |
| `changed` | verify, remove | A regular file with other content (`HASH` says which), or too large to be ours. |
| `linked` | verify, remove | The file has more than one hard link. |
| `same_file` | verify, remove (Linux) | The temporary name and the file's name are links to the same file; remove takes the temporary name away. |
| `hardlinked` | place | A hard link to the new file appeared during the placement; the file was taken back. |
| `not_regular` | all | A symbolic link, pipe, directory, device or reparse point at the path. |
| `symlink_in_path` | all | A symbolic link on the way (on Windows also a junction or a volume mount point; any other reparse point is `unsupported_fs`). |
| `dir_raced` | place | A directory of the `--create-from` chain appeared during the placement; it was not used. |
| `path_changed` | place, remove | The path stopped being the file the command holds between two steps. |
| `owner_unknown` | place | The owner does not resolve to a user. |
| `denied` | all | The operating system refused (permission, or macOS privacy controls). |
| `read_only_fs` | place, remove, verify with `--probe modify` | The directory is on a read-only file system, in the sensor's container or on the host. |
| `locked` | all | Another process holds the file in a way the sensor does not wait for (an oplock or lease, a byte-range lock or a sharing violation). On Linux and macOS also a file whose own flags forbid changes (`chattr +i` or `+a`; `chflags uchg`, `schg`, `uappnd` or `sappnd`): `file_verify --probe modify` answers `locked` before any probe runs, and `file_remove` answers `locked`. A plain `file_verify` and `--probe read` of such a file run as usual. The sensor never clears a flag, and nothing changes. |
| `unsupported_fs` | all | A directory on the way is on a file system the sensor does not enter. Only the host's own local disks are entered: never a network or FUSE file system (NFS, SMB, sshfs and the like); on Linux only ext2/3/4, XFS, Btrfs, ZFS, F2FS, tmpfs and overlay, and never a mount whose source is a loop device (a disk image), except the host's root; on macOS only APFS and HFS+ volumes on the boot disk (never an attached disk image or an external drive); on Windows only local NTFS and ReFS volumes (never FAT or exFAT), and never a reparse point that is not a link, such as a folder held by a cloud-files provider (OneDrive Known Folder Move). A `file_verify` or `file_remove` of a file that such a mount now covers answers `unsupported_fs`, never `absent`. |
| `hash_mismatch` | place | The content does not match `--sha256`, or the read-back does not. |
| `write_failed`, `create_failed`, `mkdir_failed`, `chown_failed`, `chmod_failed`, `attrs_failed`, `rename_failed`, `unlink_failed`, `open_failed`, `probe_failed` | as named | That step failed; anything the command made was taken back. |
| `timed_out` | all | The command passed its 30 second deadline. A final reply (`FILE_PLACE_LATE`) may follow when it finishes (a sensor that restarts or reloads in the meantime sends none). |
| `cancelled` | all | The sensor stopped the command between steps; what it made was taken back except what the reply lists. |
| `busy` | all | Another file placement command is running on the sensor. Send it again. |
| `unavailable` | all | The sensor reports a `FILE_PLACE_UNAVAILABLE` reason, named in the reply. |
| `no_file_events` | all | Kernel file monitoring is off right now. Nothing changed. |
| `state_unwritable` | all | The sensor cannot write its state directory. Nothing changed. |
| `expired` | all | The task's expiry had passed. Nothing changed. |
| `clock_off` | all | The sensor's clock is more than 30 seconds behind LimaCharlie's. Nothing changed. |
| `bad_args`, `bad_path` | all | The sensor's own validation refused the command (a task without an expiry is `bad_args`). |

---

### fim_add

Add a File Integrity Monitoring (FIM) watch for a specific path or pattern.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file_path` (required): Path or pattern to monitor (supports wildcards)

**Response Event:** FIM_ADD_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> fim_add --file_path "C:\\Windows\\System32\\*.dll"
```

---

### fim_del

Remove a File Integrity Monitoring watch.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file_path` (required): Path pattern to stop monitoring

**Response Event:** FIM_REMOVE (note: event name is FIM_REMOVE, not FIM_DEL_REP)

**Usage Example:**

```bash
limacharlie sensor task <SID> fim_del --file_path "C:\\Windows\\System32\\*.dll"
```

---

### fim_get

List all active File Integrity Monitoring watches on the sensor.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** FIM_LIST_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> fim_get
```

---

### force_sync

Make the sensor send its sync to the cloud now, instead of at the next sync interval (up to five minutes later). Use it so that a configuration change, such as a new exfil or FIM rule, reaches a host right away.

The forced sync is an extra one: the regular sync keeps its own schedule. To keep a rule that fires on every sync, or on this command's own reply, from flooding the cloud, the sensor refuses a forced sync within 10 seconds of the previous one.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** FORCE_SYNC_REP

| `ERROR` | Meaning |
| --- | --- |
| `0` | The sync was sent |
| `170` | Refused: the previous forced sync was less than 10 seconds ago |

> **Note:** Requires sensor version 5.4.0 or later. Older sensors silently drop the request.

**Usage Example:**

```bash
limacharlie sensor task <SID> force_sync
```

---

### get_debug_data

Retrieve internal sensor debug data for troubleshooting.

**Platforms:** Windows

**Parameters:** None

**Response Event:** DEBUG_DATA_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> get_debug_data
```

Sensors running version 5.3.6 or later include a `LOSS_ACCOUNTING` sequence in the reply, reporting how many events the sensor's outbound queue has evicted or refused (in events and in bytes), how deep the queue currently is, and the bounds it is enforcing. See [the LOSS_ACCOUNTING field reference](edr-events.md#loss_accounting) for a description of each value.

---

### hidden_module_scan

Scan for hidden or stealthy modules loaded in process memory that may not appear in normal module lists.

**Platforms:** Windows

**Parameters:**

- `pid` (optional): Specific process ID to scan (default: all processes)

**Response Event:** HIDDEN_MODULE_DETECTED

**Usage Example:**

```bash
limacharlie sensor task <SID> hidden_module_scan --pid 1234
```

---

### history_dump

Export a dump of recent events from the sensor's local event cache.

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:** None

**Response Event:** HISTORY_DUMP_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> history_dump
```

---

### log_get

Alias of [`artifact_get`](#artifact_get): it accepts the same parameters and returns the same `LOG_GET_REP` response.

To retrieve a Windows Event Log once, collect its `.evtx` file with `--file`. On Windows, if the file is locked by
the operating system, the sensor reads it through its kernel component when available.

**Platforms:** macOS | Windows | Linux

**Parameters:** Same as [`artifact_get`](#artifact_get).

**Response Event:** [LOG_GET_REP](edr-events.md#log_get_rep)

**Usage Example:**

```bash
limacharlie sensor task <SID> log_get --file 'C:\Windows\System32\winevt\Logs\Security.evtx'
```

For continuous collection of Windows Event Logs (`wel://<Channel>:<filter>`) or macOS Unified Logs
(`mul://<predicate>`), use Artifact Collection rules instead. See
[Ingesting Windows Event Logs](../2-sensors-deployment/tutorials/windows-event-logs.md),
[macOS Unified Logs](../2-sensors-deployment/tutorials/macos-unified-logs.md) and the
[Artifact extension](../5-integrations/extensions/limacharlie/artifact.md).

---

### mem_find_string

Search process memory for specific string patterns.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (required): Process ID to scan
- `strings` (required): String or list of strings to search for

**Response Event:** MEM_FIND_STRING_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> mem_find_string --pid 1234 --strings "password"
```

---

### mem_find_handle

Find handles (file, registry, process) held by a process on Windows.

**Platforms:** Windows

**Parameters:**

- `pid` (optional): Specific process ID (default: all processes)
- `needle` (optional): Handle name pattern to search for

**Response Event:** MEM_FIND_HANDLE_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> mem_find_handle --pid 1234 --needle "malware.exe"
```

---

### mem_map

Get memory map of a process showing loaded modules and memory regions.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (required): Process ID to map

**Response Event:** MEM_MAP_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> mem_map --pid 1234
```

---

### mem_read

Read raw memory from a process at a specific address.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (required): Process ID
- `base_address` (required): Memory address to read from (hex format)
- `size` (required): Number of bytes to read

**Response Event:** MEM_READ_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> mem_read --pid 1234 --base_address 0x00400000 --size 1024
```

---

### mem_strings

Extract all readable strings from a process's memory.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (required): Process ID to scan

**Response Event:** MEM_STRINGS_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> mem_strings --pid 1234
```

---

### netstat

Get current network connections on the endpoint (similar to netstat command).

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** NETWORK_CONNECTIONS

**Usage Example:**

```bash
limacharlie sensor task <SID> netstat
```

**Sample Response:**

```json
{
  "event": {
    "NETWORK_ACTIVITY": [
      {
        "STATE": "ESTABLISHED",
        "LOCAL_ADDRESS": "192.168.1.100",
        "LOCAL_PORT": 50234,
        "REMOTE_ADDRESS": "93.184.216.34",
        "REMOTE_PORT": 443,
        "PID": 1234,
        "PROCESS": "chrome.exe"
      }
    ]
  }
}
```

---

### network_summary

Get aggregated network statistics and active connections summary.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** NETWORK_SUMMARY

**Usage Example:**

```bash
limacharlie sensor task <SID> network_summary
```

---

### os_kill_process

Terminate a running process.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (required): Process ID to terminate

**Response Event:** OS_KILL_PROCESS_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> os_kill_process --pid 1234
```

---

### os_packages

List installed software packages on the endpoint.

**Platforms:** Windows (via registry) | macOS (future) | Linux (future)

**Response Event:** [OS_PACKAGES_REP](edr-events.md#os_packages_rep)

Package entries may include `OS_PACKAGE_PUBLISHER`, `OS_PACKAGE_UNINSTALL_STRING`, and `OS_PACKAGE_INSTALL_LOCATION` on newer Windows sensors. These Windows-only fields are optional and omitted when their registry values are empty; see the response event reference for field descriptions and RPCM tags.

**Usage Example:**

```bash
limacharlie sensor task <SID> os_packages
```

**Sample Response:**

```json
{
  "event": {
    "PACKAGES": [
      {
        "PACKAGE_NAME": "Google Chrome",
        "PACKAGE_VERSION": "120.0.6099.130",
        "OS_PACKAGE_PUBLISHER": "Google LLC"
      }
    ]
  }
}
```

---

### os_processes

Get a list of all running processes with detailed information.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** EXISTING_PROCESS (multiple events, one per process)

**Usage Example:**

```bash
limacharlie sensor task <SID> os_processes
```

**Sample Response:**

```json
{
  "event": {
    "PROCESS_ID": 1234,
    "PARENT_PROCESS_ID": 5678,
    "COMMAND_LINE": "C:\\Windows\\System32\\notepad.exe",
    "FILE_PATH": "C:\\Windows\\System32\\notepad.exe",
    "USER_NAME": "DOMAIN\\user"
  }
}
```

---

### os_resume

Resume a suspended process.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (required): Process ID to resume

**Response Event:** OS_RESUME_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> os_resume --pid 1234
```

---

### os_security_state

Take a snapshot of the host's security posture: the kernel, firmware and
operating system settings that decide whether common privilege-escalation and
credential-theft techniques work on it. Examples are unprivileged user
namespaces and eBPF on Linux, Secure Boot and Credential Guard on Windows, and
System Integrity Protection on macOS.

The command only reads. It changes no setting, and it starts no process on the
host. Everything is read from files, the registry, WMI or system calls, so it
does not depend on tools such as `sysctl`, `mokutil` or `csrutil` being
installed or allowed to run.

> **Note:** Requires sensor version 5.4.2 or later. Older sensors silently drop the request.

**Platforms:** macOS | Windows | Linux

**Parameters:** None.

**How to read the reply.** The reply is a list of items, each with a stable
dotted name such as `linux.sysctl.kernel.yama.ptrace_scope`, a status, the raw
value and where it was read from. The status is what keeps an unknown setting
from being mistaken for a disabled one:

| Status | Meaning | Value |
| --- | --- | --- |
| `0` | Read | The raw value, exactly as the operating system reports it |
| `1` | Absent: the setting does not exist on this host, such as an efivar on a BIOS machine or a registry value that was never set | None |
| `2` | Unreadable: the setting exists, or should, but could not be read | None |
| `3` | Invalid: the setting was read but is not in a known shape | None |

A value is present only when the status is `0`. Interpret values against the
operating system's own documentation: they are reported raw, not scored. A
missing registry value, for example, means Windows applies its default, which is
not always "off".

**Items reported on Linux:**

| Item | What it is |
| --- | --- |
| `linux.sysctl.kernel.unprivileged_userns_clone` | Whether unprivileged users may create user namespaces (Debian and Ubuntu) |
| `linux.sysctl.user.max_user_namespaces` | The per-user limit on user namespaces; `0` disables them |
| `linux.sysctl.kernel.yama.ptrace_scope` | Who may `ptrace` another process: `0` anyone with the same user, `1` only a parent, `2` only administrators, `3` nobody |
| `linux.sysctl.kernel.unprivileged_bpf_disabled` | Whether unprivileged users may load eBPF programs |
| `linux.sysctl.kernel.io_uring_disabled` | Whether `io_uring` is disabled for all (`2`), for unprivileged users (`1`) or for nobody (`0`) |
| `linux.sysctl.fs.protected_hardlinks`, `linux.sysctl.fs.protected_symlinks` | Link-following protections |
| `linux.sysctl.kernel.kptr_restrict` | Whether kernel addresses are hidden from unprivileged users |
| `linux.sysctl.kernel.dmesg_restrict` | Whether the kernel log is restricted to administrators |
| `linux.sysctl.kernel.modules_disabled` | Whether loading kernel modules has been disabled until the next boot |
| `linux.sysctl.kernel.kexec_load_disabled` | Whether loading a new kernel with `kexec` has been disabled |
| `linux.sysctl.kernel.perf_event_paranoid` | How much of `perf` unprivileged users may use |
| `linux.sysctl.kernel.randomize_va_space` | Address space layout randomization: `2` is full |
| `linux.kernel.cmdline` | The kernel's boot command line |
| `linux.kernel.release` | The running kernel's release |
| `linux.lsm.list` | The active Linux security modules |
| `linux.lsm.lockdown` | The kernel lockdown mode, for example `none [integrity] confidentiality`, where the bracketed mode is active |
| `linux.selinux.enforce` | `1` when SELinux is enforcing, `0` when permissive |
| `linux.apparmor.enabled` | Whether AppArmor is enabled |
| `linux.apparmor.profiles_enforce`, `linux.apparmor.profiles_complain` | How many AppArmor profiles are loaded in enforce and in complain mode |
| `linux.efi.present` | `1` when the host booted through UEFI, `0` for BIOS |
| `linux.efi.secure_boot` | `1` when Secure Boot is on |
| `linux.efi.setup_mode` | `1` when the firmware is in setup mode, in which Secure Boot keys can be replaced |
| `linux.efi.mok_sb_state` | Present when Secure Boot validation has been disabled through the shim's Machine Owner Key settings |
| `linux.kvm.dev_mode`, `linux.kvm.dev_owner` | The permissions and owner of `/dev/kvm` |
| `linux.modules.count` | How many kernel modules are loaded |

On Linux the reply also lists every loaded kernel module, and every `blacklist`
and `install` rule in the modprobe configuration (`/etc/modprobe.d`,
`/run/modprobe.d`, `/usr/lib/modprobe.d`, `/lib/modprobe.d`), each with the file
and line it came from. Together they show whether a vulnerable module, such as
one an exploit relies on, is loaded or blocked from loading.

**Items reported on Windows:**

| Item | What it is |
| --- | --- |
| `windows.secureboot.enabled` | `1` when Secure Boot is on |
| `windows.secureboot.uefica2023status` | Progress of the update to the 2023 Microsoft Secure Boot certificates, which replace the 2011 certificates expiring in 2026 |
| `windows.secureboot.uefica2023error` | The error recorded by that update, when it failed |
| `windows.secureboot.available_updates` | The Secure Boot updates pending on the host |
| `windows.deviceguard.enable_vbs` | Whether virtualization-based security (VBS) is configured on |
| `windows.deviceguard.require_platform_security_features` | Which hardware protections VBS is configured to require |
| `windows.deviceguard.hvci_enabled` | Whether memory integrity (HVCI) is configured on |
| `windows.deviceguard.credential_guard_enabled` | Whether Credential Guard is configured on |
| `windows.vbs.status` | Whether VBS is actually running: `0` off, `1` configured but not running, `2` running |
| `windows.vbs.services_running`, `windows.vbs.services_configured` | The VBS services running and configured, as a comma-separated list: `1` is Credential Guard, `2` is HVCI |
| `windows.vbs.credential_guard_running`, `windows.vbs.hvci_running` | `1` when Credential Guard or HVCI is actually running, `0` when not |
| `windows.ci.policy_enforcement_status`, `windows.ci.um_policy_enforcement_status` | Whether a kernel-mode and a user-mode code integrity policy are enforced |
| `windows.ci.vulnerable_driver_blocklist` | Whether the Microsoft vulnerable driver blocklist is on |
| `windows.ci.smart_app_control` | Smart App Control: `0` off, `1` enforcing, `2` evaluating |
| `windows.lsa.runasppl` | Whether LSA runs as a protected process |
| `windows.lsa.lsacfgflags` | The Credential Guard configuration flags |
| `windows.wdigest.uselogoncredential` | `1` when WDigest keeps plaintext credentials in memory |
| `windows.smb1.server` | Whether the SMBv1 server is enabled |
| `windows.smb1.client_start` | The start type of the SMBv1 client driver; absent when the driver is not installed |
| `windows.bitlocker.volumes` | How many volumes BitLocker knows of |
| `windows.bitlocker.<drive>.protection_status` | For each lettered volume, such as `windows.bitlocker.c.protection_status`: `0` unprotected, `1` protected, `2` unknown |
| `windows.bitlocker.<drive>.volume_type` | `0` operating system volume, `1` fixed data volume, `2` removable volume |

The items that say whether VBS, HVCI and Credential Guard are *configured* come
from the registry. The ones that say whether they are *running* come from the
system itself. The two differ on a host whose hardware cannot run what its
policy asks for.

**Items reported on macOS:**

| Item | What it is |
| --- | --- |
| `macos.sip.config` | The raw System Integrity Protection configuration, in hexadecimal |
| `macos.sip.enabled` | `1` when System Integrity Protection is fully on |
| `macos.gatekeeper.prefs_enabled` | Whether Gatekeeper is enabled |
| `macos.gatekeeper.managed_enable_assessment` | The Gatekeeper setting enforced by a configuration profile, when there is one |
| `macos.firewall.globalstate` | The application firewall state. Usually absent on macOS 15 and later, which no longer keep it where it can be read |
| `macos.firewall.managed_enable` | The firewall setting enforced by a configuration profile, when there is one |
| `macos.mdm.dep_activation_record` | Whether the Mac received an Automated Device Enrollment activation record |
| `macos.mdm.profiles_installed` | Whether configuration profiles are installed |
| `macos.filevault.enabled` | Always unreadable (status `2`): only the `fdesetup` tool can report it, and the command starts no process |
| `macos.mdm.enrolled` | Always unreadable (status `2`), for the same reason |

**Bounds.** The snapshot is bounded, including the module and rule lists. When a
bound cuts it short, `IS_TRUNCATED` is `1` in the reply. The fields are
described under [OS_SECURITY_STATE_REP](edr-events.md#os_security_state_rep).

**Response Event:** [OS_SECURITY_STATE_REP](edr-events.md#os_security_state_rep)

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_security_state'
```

---

### os_services

List all services/daemons running on the endpoint.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** OS_SERVICES_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> os_services
```

---

### os_suspend

Suspend (pause) a running process.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (required): Process ID to suspend

**Response Event:** OS_SUSPEND_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> os_suspend --pid 1234
```

---

### os_autoruns

List programs configured to run automatically at system startup.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** OS_AUTORUNS_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> os_autoruns
```

---

### os_drivers

List all loaded kernel drivers/modules.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** OS_DRIVERS_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> os_drivers
```

---

### os_version

Get detailed operating system version information.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** OS_VERSION_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> os_version
```

**Sample Response:**

```json
{
  "event": {
    "OS_NAME": "Windows 11",
    "OS_VERSION": "10.0.22631",
    "ARCHITECTURE": "x64"
  }
}
```

---

### rejoin_network

Re-enable network connectivity for a sensor that was previously isolated.

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:** None

**Response Event:** None (sensor reconnects)

**Usage Example:**

```bash
limacharlie sensor task <SID> rejoin_network
```

---

### repair_core_config

Check the installed sensor's service configuration against what the installer should have written, and repair any setting that has drifted. Service configuration is written once, at install, and upgrading the sensor does not revisit it, so this is how a fix to that configuration reaches hosts that already have the sensor.

The command only touches a fixed list of individual settings, changes only the ones that differ, and never regenerates the service definition. Running it twice is safe: the second run finds nothing to change. It currently covers one setting, the Windows service recovery option that lets the service manager restart a sensor that failed to start. On macOS and Linux there is nothing to check yet, and the command reports the service as at standard.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--dry-run` (optional): Report whether the service configuration is at standard without changing anything

**Response Event:** SERVICE_CONFIG_REPAIR_REP

The reply's `ERROR` answers whether the service configuration is what it should be once the command has run:

| `ERROR` | Meaning |
| --- | --- |
| `0` | The configuration is at standard, whether or not this run had to change anything |
| `13` | The configuration is not at standard. On a dry run, drift was found and left alone; on a real run, a setting could not be written |
| `170` | Another lifecycle command (`upgrade_core`, `uninstall --native`, `restart_core`) is already in progress; try again |
| Any other value | The sensor could not inspect its service configuration |

`ERROR_MESSAGE` lists which settings differed. A dry-run sweep therefore returns non-zero on exactly the hosts that need a repair, and a dry run after a real repair returning `0` confirms it took.

> **Note:** Requires sensor version 5.3.10 or later. Older sensors silently drop the request.

**Usage Example:**

```bash
limacharlie sensor task <SID> repair_core_config --dry-run
limacharlie sensor task <SID> repair_core_config
```

---

### repo_list

Report the git working copies present on a host, and what each one is: its
checked-out revision, its remotes and, optionally, its declared submodules. Use
it to find source checkouts on machines that are not meant to hold code, or to
inventory which repositories an engineering fleet has cloned.

The search is bounded by explicit depth, repository, entry and time budgets so
it cannot run away on a large filesystem.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-r, --root` (optional): Root directory to search from, repeatable. When
  omitted the agent uses its own per-platform roots, described below, and never
  scans the whole volume. An explicitly empty root is rejected rather than
  ignored.
- `-d, --depth` (optional): Maximum directory depth below each root (default: 6, max: 32)
- `--with-submodules` (optional): Also report the submodules declared in each repository's `.gitmodules`
- `--max-repos` (optional): Maximum repositories to report before stopping (default: 200, max: 5000)
- `--max-entries` (optional): Maximum filesystem entries to examine before stopping (default: 500000)
- `--max-seconds` (optional): Wall-clock budget in seconds (default: 120, max: 900)

Out-of-range budgets are rejected when the command is issued rather than being
silently clamped, so a value the agent would not honour fails at the prompt.

With no `--root`, the default roots are:

| Platform | Default roots |
| --- | --- |
| Windows | `C:\Users` |
| macOS | `/Users`, `/opt`, `/srv` |
| Linux | `/home`, `/root`, `/opt`, `/srv` |

**Response Event:** REPO_LIST_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'repo_list --with-submodules --depth 4'
```

Restricting the search to specific roots:

```bash
limacharlie task send --sid <SID> --task 'repo_list -r "C:\\Users\\jdoe\\src" -r "D:\\code" --max-repos 50'
```

**Sample Response:**

```json
{
  "event": {
    "REPOSITORY_LIST": [
      {
        "DIRECTORY_PATH": "C:\\Users\\jdoe\\src\\lc-test-repo",
        "REPOSITORY_GIT_DIR": "C:\\Users\\jdoe\\src\\lc-test-repo\\.git",
        "REPOSITORY_HEAD_COMMIT": "0123456789abcdef0123456789abcdef01234567",
        "REPOSITORY_HEAD_REF": "refs/heads/main",
        "MODIFICATION_TIME": 1756771200000,
        "REPOSITORY_REMOTES": [
          {
            "NAME": "origin",
            "URL": "https://github.com/example/lc-test-repo.git"
          }
        ]
      }
    ],
    "DIRECTORY_LIST_DEPTH": 6,
    "SCAN_ENTRIES_SCANNED": 1195,
    "SCAN_MAX_ENTRIES": 500000,
    "SCAN_MAX_RESULTS": 200,
    "SCAN_MAX_SECONDS": 120,
    "SCAN_IS_TRUNCATED": 0,
    "SCAN_STOPPED_REASON": "complete"
  }
}
```

---

### restart_core

Restart the sensor process. The sensor shuts down exactly as it would for an administrative stop, and its service manager (systemd, launchd, or the Windows Service Control Manager) starts it again. This restarts the sensor itself, unlike `restart`, which only restarts its connection to the cloud.

The sensor refuses the command when nothing would bring it back, such as a sensor running in the foreground rather than as a service, so it cannot take a host offline permanently.

**During network isolation**, avoid restarting the sensor on Linux and Windows. Stopping the service can briefly restore network access. Sensors with the isolation check refuse `restart_core` unless the kernel component confirms that isolation is off. Older sensors may accept the command. On macOS, the network filter stays active across a sensor process restart.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--is-confirmed` (required): Must be specified as a confirmation that you want to restart the sensor

**Response Event:** SERVICE_RESTART_REP

A refusal includes `ERROR` and an explanation in `ERROR_MESSAGE`.

| ERROR | What it means |
| --- | --- |
| `5` | Network isolation is active. Keep the sensor running while containment is required. |
| `50` | The sensor cannot rely on a service manager to restart it. |
| `110` | The kernel component cannot report isolation status. This can happen when the driver is missing or unavailable. The sensor cannot confirm whether the host is isolated. |
| `170` | The sensor is busy. Check the reason and retry when the operation has finished. |

On success the sensor may exit before sending its reply. Check that it reconnects and has a new process ID to confirm the restart.

> **Note:** Requires sensor version 5.3.10 or later. Older sensors silently drop the request.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'restart_core --is-confirmed'
```

---

### run

Execute a command or script on the endpoint (out-of-band execution).

**Platforms:** macOS | Linux

**Parameters:**

- `command` (required): Command line to execute

**Response Event:** EXEC_OOB

**Usage Example:**

```bash
limacharlie sensor task <SID> run --command "ps aux | grep chrome"
```

---

### seal

Seal or unseal the sensor. A sealed sensor cannot be stopped, replaced or uninstalled locally, even by an administrator.

**Platforms:** Windows, macOS, Linux (macOS and Linux need sensor version 5.5.0 or later)

**Parameters:**

- `--enable`: seal the sensor
- `--disable`: remove the seal

**Response Event:** None

The sensor keeps its seal across restarts. The cloud, however, applies your organization's recorded setting every time the sensor connects, so a seal sent directly with this command can be undone at the next connection. To keep a sensor sealed, seal it from the web app, the CLI (`limacharlie endpoint-policy seal`) or the [`seal` response action](response-actions.md#seal). See [Tamper Resistance](../2-sensors-deployment/endpoint-agent/tamper-resistance.md).

---

### segregate_network

Isolate a sensor from the network (except LimaCharlie cloud connectivity).

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:** None

**Response Event:** None (sensor becomes isolated)

**Usage Example:**

```bash
limacharlie sensor task <SID> segregate_network
```

---

### toaster_notify

Show a notice on the desktop of every user signed in to the host, as a system
notification. Use it to tell users about an investigation in progress, an
upcoming reboot, or why a host was isolated.

The sensor delivers the notice through a small per-user tray application that
it installs and starts in each session when there is something to show. The
tray is removed again after about 10 minutes with nothing to show. A notice
sent while no tray is running yet is held and shown as each tray starts.

> **Note:** Requires sensor version 5.4.0 or later. Older sensors silently drop the request.

**Platforms:** macOS | Windows

**Parameters:**

- `-t, --title <text>` (optional): One-line heading, at most 80 characters.
- `-m, --text <text>` (optional): The message, at most 240 characters. Line
  breaks are kept. Windows line endings (CRLF) are accepted and shown as one
  line break.
- `-p, --priority <level>` (optional): How urgent the notice is, defaulting to
  `information`. An `information` notice goes away on its own, a `warning`
  stays on screen longer, and a `critical` notice stays until the user
  dismisses it.

At least one of `--title` and `--text` must contain something other than
whitespace.

**Rejected when issued.** The command is refused before it reaches the sensor
when:

| Error | Cause |
| --- | --- |
| `MISSING_MESSAGE` | Neither `--title` nor `--text` contains anything to show |
| `INVALID_PRIORITY` | `--priority` is not `information`, `warning` or `critical` |
| `TITLE_TOO_LONG`, `TEXT_TOO_LONG` | The title is over 80 characters, or the text is over 240 |
| `TITLE_INVALID_CHARACTER`, `TEXT_INVALID_CHARACTER` | The string contains a control character, or a character that changes how text displays without being visible (bidirectional overrides, zero-width characters). A line break is allowed in the text only |
| `TITLE_INVALID_UTF8`, `TEXT_INVALID_UTF8` | The string is not valid UTF-8 |

**Rate limit.** To keep a rule from flooding users' desktops, the sensor
refuses a notice identical to one shown in the last 30 seconds, and any notice
once 5 have been shown in the last minute. A refused notice is answered with
`ERROR` `170`.

**Response Event:** [TOASTER_NOTIFY_REP](edr-events.md#toaster_notify_rep)

**Usage Examples:**

```bash
limacharlie task send --sid <SID> --task 'toaster_notify --title "Security notice" --text "IT Security is investigating this computer. Please save your work and keep it powered on."'
```

A notice that stays until the user dismisses it:

```bash
limacharlie task send --sid <SID> --task 'toaster_notify -p critical -t "Reboot required" -m "This computer will restart at 18:00 to finish a security update."'
```

---

### uninstall

Uninstall the sensor from the endpoint.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--is-confirmed` (required): Must be specified as a confirmation that you want to uninstall the sensor
- `--msi` (optional): Windows only — must be specified if the sensor was installed via MSI
- `--native` (optional): Use the sensor's built-in (native) uninstall procedure instead of the default legacy shell-based procedure

By default, the sensor uninstalls itself by running a shell command that invokes the on-disk agent's own uninstaller. This legacy procedure works on every sensor version. With `--native`, the sensor performs the uninstallation itself without spawning a shell command.

> **Note:** `--native` requires sensor version 5.3.3 or later. Older sensors silently ignore the native uninstall request — nothing happens on the endpoint. If you are unsure of a sensor's version, omit `--native`.

`--msi` takes precedence over `--native`: the native procedure does not unregister the MSI product, so sensors installed via MSI should use `--msi`.

**Response Event:** None (sensor uninstalls and disconnects)

**Usage Example:**

```bash
limacharlie sensor task <SID> uninstall --is-confirmed
limacharlie sensor task <SID> uninstall --is-confirmed --native
```

---

### usb_list_devices

List every USB device currently attached to the host, whatever its class. This
is the general form of `usb_list_keys`, which reports only mass-storage keys.
The command takes no arguments.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** USB_DEVICE_LIST_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'usb_list_devices'
```

**Sample Response:**

```json
{
  "event": {
    "USB_DEVICES": [
      {
        "USB_VENDOR_ID": 2385,
        "USB_PRODUCT_ID": 5734,
        "USB_DEVICE_CLASS": 0,
        "USB_USB_VERSION": 300,
        "USB_MANUFACTURER_STRING": "Kingston",
        "USB_SERIAL_NUMBER": "BAD0USB",
        "USB_INTERFACES": [
          {
            "USB_INTERFACE_CLASS": 8,
            "USB_INTERFACE_SUBCLASS": 6,
            "USB_INTERFACE_PROTOCOL": 80
          }
        ]
      }
    ],
    "ERROR": 0
  }
}
```

A host with no USB devices attached returns an empty list, not an error:

```json
{
  "event": {
    "USB_DEVICES": [],
    "ERROR": 0
  }
}
```

---

### upgrade_core

Task the sensor to upgrade its own on-disk agent (the installed service) to a new release. The sensor downloads, verifies, and installs the release itself; if the new version fails to start, it automatically rolls back to the previous one. See [Service Upgrades](../2-sensors-deployment/endpoint-agent/service-upgrades.md) for the full upgrade procedure.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--beta` (required): Opt in to the native upgrade procedure; the command is rejected without it while the feature is in beta
- `--force` (optional): Upgrade even if the sensor already reports the latest available release
- `--version` (optional): Pin the exact release to install (e.g. `5.3.3`), downgrades included; defaults to the latest available release

> **Note:** Requires sensor version 5.3.3 or later. Sensors running an older version silently drop the request and no upgrade takes place.

**Response Event:** None

**Usage Example:**

```bash
limacharlie sensor task <SID> upgrade_core --beta
limacharlie sensor task <SID> upgrade_core --beta --version 5.3.3
```

---

### yara_scan

Scan a file, a directory, or process memory with YARA rules.

**Platforms:** macOS | Windows | Linux

**Syntax:** `yara_scan <rule> [<rule> ...] <target>`

**Rules (positional, at least one):** every argument that is not a flag is a rule. A rule can be:

- `hive://yara/<name>`: a rule stored in the `yara` Hive, such as the rule sets the [YARA Manager](../5-integrations/extensions/limacharlie/yara-manager.md) syncs
- `https://...` or an [Authenticated Resource Locator](authentication-resource-locator.md) like `[github,owner/repo/path]`: a rule fetched from a URL
- the literal rule text, or the rule text encoded in base64

Several rules are combined into one rule set. A file or directory path is never a rule: pass it with `-f` or `-r`.

**Target (pick one):**

- `--pid <pid>` / `-p`: scan the memory of one process
- `--processExpr <expr>` / `-e`: scan every process whose full path matches the expression
- `--filePath <path>` / `-f`: scan one file
- `--root-dir <dir>` / `-r`: scan the files in a directory, with:
  - `--file-exp <pattern>` / `-x` (optional): only scan file names matching this pattern, with `*` and `?` wildcards (default `*`)
  - `--depth <n>` / `-d` (optional): how many directory levels to go down (default: only the directory itself)

**Other options:**

- `--is-no-validation` (optional): skip the backend check that the rules compile before the task is sent

**Response Event:** [YARA_DETECTION](edr-events.md#yara_detection) for each match

**Usage Example:**

```bash
# Scan a process's memory with a rule from the yara Hive
limacharlie task send --sid <SID> --task 'yara_scan hive://yara/malware-rule --pid 1234'

# Scan one file
limacharlie task send --sid <SID> --task 'yara_scan hive://yara/malware-rule -f "C:\\suspicious.exe"'

# Scan the PHP files in /var/www, three levels deep
limacharlie task send --sid <SID> --task 'yara_scan hive://yara/yara-webshells -r /var/www -x "*.php" -d 3'

# Scan with a literal rule
limacharlie task send --sid <SID> --task 'yara_scan "rule test { strings: $a = \"malware\" condition: $a }" --pid 1234'
```

If a rule does not compile, the task is not sent and the error names the rule argument that failed. A path passed without `-f` or `-r` (for example `yara_scan hive://yara/my-rules /tmp`) is rejected with a message saying to use `-r /tmp` or `-f /tmp`.

---

### pcap_ifaces

List available network interfaces for packet capture.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** PCAP_INTERFACES_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> pcap_ifaces
```

---

### pcap_start

Start capturing network packets on a specified interface.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `iface` (required): Network interface ID or name
- `max_size` (optional): Maximum capture size in MB

**Response Event:** PCAP_START_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> pcap_start --iface eth0 --max_size 100
```

---

### pcap_stop

Stop an active packet capture and upload the PCAP file.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `iface` (optional): Specific interface to stop (default: all)

**Response Event:** PCAP_STOP_REP, followed by EXPORT_COMPLETE

**Usage Example:**

```bash
limacharlie sensor task <SID> pcap_stop
```

---

### reg_list

List Windows registry keys and values.

**Platforms:** Windows

**Parameters:**

- `reg` (required, positional): Registry path to list. Must start with one of `hkcr`, `hkcc`, `hkcu`, `hklm`, `hku` (e.g., `hklm\software`). Backslashes must be escaped.

**Response Event:** REGISTRY_LIST_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> reg_list "hklm\\software\\microsoft\\windows\\currentversion\\run"
```

---

### reg_get

Fetch a single named value from a Windows registry key. Complements `reg_list`, which enumerates a whole key.

> **Note:** Added in sensor version 5.3.0.

**Platforms:** Windows

**Parameters:**

- `reg` (required, positional): Registry key to read from. Must start with one of `hkcr`, `hkcc`, `hkcu`, `hklm`, `hku` (e.g., `hklm\software`). Backslashes must be escaped.
- `name` (optional, positional): Name of the value to fetch; omit for the key's default (unnamed) value

**Response Event:** REGISTRY_GET_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> reg_get "hklm\\software\\microsoft\\windows\\currentversion\\run" "OneDrive"
```

---

### epp_scan

Trigger an Endpoint Protection (EPP) scan on a file or directory.

**Platforms:** Windows

**Parameters:**

- `file_path` (required): Path to scan

**Response Event:** EPP_SCAN_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> epp_scan --file_path "C:\\Users\\Public"
```

---

### epp_list_exclusions

List EPP scan exclusions currently configured on the sensor.

**Platforms:** Windows

**Parameters:** None

**Response Event:** EPP_LIST_EXCLUSIONS_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> epp_list_exclusions
```

---

### epp_add_exclusion

Add a path, process or file extension to EPP scan exclusions.

**Platforms:** Windows

**Parameters:**

- `value` (positional, required): Value of the exclusion to add (a file/directory path, a process name, or a file extension)
- `--type` / `-t` (required): Type of exclusion. Options are: `extension`, `path`, `process`

**Response Event:** EPP_ADD_EXCLUSION_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> epp_add_exclusion "C:\\safe_app" --type path
limacharlie sensor task <SID> epp_add_exclusion "safe_app.exe" --type process
```

---

### epp_rem_exclusion

Remove a path, process or file extension from EPP scan exclusions.

**Platforms:** Windows

**Parameters:**

- `value` (positional, required): Value of the exclusion to remove (a file/directory path, a process name, or a file extension)
- `--type` / `-t` (required): Type of exclusion. Options are: `extension`, `path`, `process`

**Response Event:** EPP_REM_EXCLUSION_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> epp_rem_exclusion "C:\\safe_app" --type path
```

---

### epp_list_quarantine

List files currently in EPP quarantine.

**Platforms:** Windows

**Parameters:** None

**Response Event:** EPP_LIST_QUARANTINE_REP

**Usage Example:**

```bash
limacharlie sensor task <SID> epp_list_quarantine
```

---

## Command Usage Notes

**General Syntax:**

```bash
limacharlie sensor task <SENSOR_ID> <COMMAND_NAME> [--param value ...]
```

**Platform Abbreviations:**

- macOS: Apple macOS and OS X
- Windows: Microsoft Windows (7, 8, 10, 11, Server editions)
- Linux: Linux distributions (Ubuntu, CentOS, Debian, etc.)
- Chrome: Chrome browser extension sensor
- Edge: Microsoft Edge browser extension sensor

**Response Events:**
Most commands generate a response event (typically ending in `_REP`) that can be:

- Viewed in the LimaCharlie web interface under Sensor > Timeline
- Retrieved via API
- Triggered on with D&R rules

**Error Handling:**
Response events typically include an `ERROR` field:

- `ERROR: 0` indicates success
- Non-zero ERROR values indicate specific error conditions

**Permissions:**
Some commands require elevated privileges (root/administrator) on the endpoint to execute successfully.

**Timeouts:**
Commands have default timeouts (typically 30-60 seconds). Long-running operations may timeout and can be made persistent using the Reliable Tasking extension.
