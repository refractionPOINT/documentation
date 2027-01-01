# Reference: Endpoint Agent Commands

## Supported Commands by OS

For commands which emit a report/reply event type from the agent, the corresponding event type is provided.

| Command | Report/Reply Event | macOS | Windows | Linux | Chrome | Edge |
| --- | --- | --- | --- | --- | --- | --- |
| [app\_control\_policy](#app_control_policy) | [APP\_CONTROL\_POLICY\_REP](edr-events.md#app_control_policy_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [artifact\_get](#artifact_get) | [LOG\_GET\_REP](edr-events.md#log_get_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [cert\_store\_list](#cert_store_list) | [CERT\_STORE\_LIST\_REP](edr-events.md#cert_store_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [container\_list](#container_list) | [CONTAINER\_LIST\_REP](edr-events.md#container_list_rep) |  |  | ☑️ |  |  |
| [crash\_dump\_info](#crash_dump_info) | [CRASH\_DUMP\_INFO\_REP](edr-events.md#crash_dump_info_rep) |  | ☑️ |  |  |  |
| [deny\_tree](#deny_tree) | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [dir\_find](#dir_find) | [DIR\_FIND\_REP](edr-events.md#dir_find_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [dir\_find\_hash](#dir_find_hash) | [DIR\_FINDHASH\_REP](edr-events.md#dir_findhash_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [dir\_list](#dir_list) | [DIR\_LIST\_REP](edr-events.md#dir_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [dlp\_status](#usb-dlp-commands) | DLP\_STATUS\_REP | ☑️ | ☑️ |  |  |  |
| [dlp\_usb\_add](#usb-dlp-commands) | DLP\_USB\_ADD\_SERIAL\_REP | ☑️ | ☑️ |  |  |  |
| [dlp\_usb\_enforcing](#usb-dlp-commands) | DLP\_SET\_ENFORCING\_REP | ☑️ | ☑️ |  |  |  |
| [dlp\_usb\_permissive](#usb-dlp-commands) | DLP\_SET\_PERMISSIVE\_REP | ☑️ | ☑️ |  |  |  |
| [dlp\_usb\_rem](#usb-dlp-commands) | DLP\_USB\_REM\_SERIAL\_REP | ☑️ | ☑️ |  |  |  |
| [dns\_resolve](#dns_resolve) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [doc\_cache\_get](#doc_cache_get) | [GET\_DOCUMENT\_REP](edr-events.md#get_document_rep) | ☑️ | ☑️ | ☑️ |  |  |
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
| [fim\_add](#fim_add) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [fim\_del](#fim_del) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [fim\_get](#fim_get) | [FIM\_LIST\_REP](edr-events.md#fim_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [force\_sync](#force_sync) | FORCE\_SYNC\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [heap\_walk](#heap_walk) | HEAP\_WALK\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [hidden\_module\_scan](#hidden_module_scan) | [HIDDEN\_MODULE\_DETECTED](edr-events.md#hidden_module_detected) |  | ☑️ | ☑️ |  |  |
| [history\_dump](#history_dump) | [HISTORY\_DUMP\_REP](edr-events.md#history_dump_rep) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [hollowed\_module\_scan](#hollowed_module_scan) | MODULE\_MEM\_DISK\_MISMATCH | ☑️ | ☑️ | ☑️ |  |  |
| [log\_get](#log_get) | [LOG\_GET\_REP](edr-events.md#log_get_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [logoff](#logoff) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ |  |  |  |
| [mem\_find\_handle](#mem_find_handle) | [MEM\_FIND\_HANDLE\_REP](edr-events.md#mem_find_handle_rep) |  | ☑️ |  |  |  |
| [mem\_find\_string](#mem_find_string) | [MEM\_FIND\_STRING\_REP](edr-events.md#mem_find_string_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [mem\_handles](#mem_handles) | [MEM\_HANDLES\_REP](edr-events.md#mem_handles_rep) |  | ☑️ |  |  |  |
| [mem\_map](#mem_map) | [MEM\_MAP\_REP](edr-events.md#mem_map_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [mem\_read](#mem_read) | [MEM\_READ\_REP](edr-events.md#mem_read_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [mem\_strings](#mem_strings) | [MEM\_STRINGS\_REP](edr-events.md#mem_strings_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [netstat](#netstat) | [NETSTAT\_REP](edr-events.md#netstat_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_autoruns](#os_autoruns) | [OS\_AUTORUNS\_REP](edr-events.md#os_autoruns_rep) | ☑️ | ☑️ |  |  |  |
| [os\_drivers](#os_drivers) | [OS\_DRIVERS\_REP](edr-events.md#os_drivers_rep) |  | ☑️ | ☑️ |  |  |
| [os\_kill\_process](#os_kill_process) | [OS\_KILL\_PROCESS\_REP](edr-events.md#os_kill_process_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_packages](#os_packages) | [OS\_PACKAGES\_REP](edr-events.md#os_packages_rep) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [os\_processes](#os_processes) | [OS\_PROCESSES\_REP](edr-events.md#os_processes_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_resume](#os_resume) | [OS\_RESUME\_REP](edr-events.md#os_resume_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_services](#os_services) | [OS\_SERVICES\_REP](edr-events.md#os_services_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_suspend](#os_suspend) | [OS\_SUSPEND\_REP](edr-events.md#os_suspend_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [os\_users](#os_users) | [OS\_USERS\_REP](edr-events.md#os_users_rep) |  | ☑️ |  |  |  |
| [os\_version](#os_version) | [OS\_VERSION\_REP](edr-events.md#os_version_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [pcap\_ifaces](#pcap_ifaces) | [PCAP\_LIST\_INTERFACES\_REP](edr-events.md#pcap_list_interfaces_rep) |  |  | ☑️ |  |  |
| [put](#put) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [reboot](#reboot) | [RECEIPT](edr-events.md#receipt) (not guaranteed) | ☑️ | ☑️ |  |  |  |
| [reg\_get](#reg_get) | [REGISTRY\_GET\_REP](edr-events.md#registry_get_rep) |  | ☑️ |  |  |  |
| [reg\_list](#reg_list) | [REGISTRY\_LIST\_REP](edr-events.md#registry_list_rep) |  | ☑️ |  |  |  |
| [rejoin\_network](#rejoin_network) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [repair\_core\_config](#repair_core_config) | SERVICE\_CONFIG\_REPAIR\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [repo\_list](#repo_list) | [REPO\_LIST\_REP](edr-events.md#repo_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [restart](#restart) | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [restart\_core](#restart_core) | SERVICE\_RESTART\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [run](#run) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [seal](#seal) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [segregate\_network](#segregate_network) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ | ☑️ | ☑️ |
| [set\_performance\_mode](#set_performance_mode) | [RECEIPT](edr-events.md#receipt) | ☑️ | ☑️ | ☑️ |  |  |
| [shutdown](#shutdown) | [RECEIPT](edr-events.md#receipt) (not guaranteed) | ☑️ | ☑️ |  |  |  |
| [toaster\_notify](#toaster_notify) | [TOASTER\_NOTIFY\_REP](edr-events.md#toaster_notify_rep) | ☑️ | ☑️ |  |  |  |
| [uninstall](#uninstall) | SERVICE\_UNINSTALL\_REP (with `--native`) | ☑️ | ☑️ | ☑️ |  |  |
| [usb\_list\_devices](#usb_list_devices) | [USB\_DEVICE\_LIST\_REP](edr-events.md#usb_device_list_rep) | ☑️ | ☑️ | ☑️ |  |  |
| [usb\_list\_keys](#usb_list_keys) | USB\_KEY\_LIST\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [upgrade\_core](#upgrade_core) | SERVICE\_UPGRADE\_REP | ☑️ | ☑️ | ☑️ |  |  |
| [yara\_scan](#yara_scan) | [YARA\_DETECTION](edr-events.md#yara_detection) | ☑️ | ☑️ | ☑️ |  |  |
| [yara\_update](#yara_update) | N/A | ☑️ | ☑️ | ☑️ |  |  |
| [varist\_scan](../5-integrations/extensions/limacharlie/varist.md#varist_scan) | VARIST\_SCAN\_FILE\_REP, VARIST\_SCAN\_REP |  | ☑️ | ☑️ |  |  |
| [varist\_start](../5-integrations/extensions/limacharlie/varist.md#varist_start) | VARIST\_START\_REP |  | ☑️ | ☑️ |  |  |
| [varist\_status](../5-integrations/extensions/limacharlie/varist.md#varist_status) | VARIST\_STATUS\_REP |  | ☑️ | ☑️ |  |  |
| [varist\_stop](../5-integrations/extensions/limacharlie/varist.md#varist_stop) | VARIST\_STOP\_REP |  | ☑️ | ☑️ |  |  |
| [epp\_status](#epp_status) | EPP\_STATUS\_REP | ☑️ | ☑️ |  |  |  |
| [epp\_scan](#epp_scan) | EPP\_SCAN\_REP |  | ☑️ |  |  |  |
| [epp\_list\_exclusions](#epp_list_exclusions) | EPP\_LIST\_EXCLUSIONS\_REP |  | ☑️ |  |  |  |
| [epp\_add\_exclusion](#epp_add_exclusion) | EPP\_ADD\_EXCLUSION\_REP |  | ☑️ |  |  |  |
| [epp\_rem\_exclusion](#epp_rem_exclusion) | EPP\_REM\_EXCLUSION\_REP |  | ☑️ |  |  |  |
| [epp\_list\_quarantine](#epp_list_quarantine) | EPP\_LIST\_QUARANTINE\_REP |  | ☑️ |  |  |  |

## Command Descriptions

### app_control_policy

Report the program policy of [Endpoint Control](../5-integrations/extensions/limacharlie/endpoint-control.md)
that the sensor is actually running: its mode, stance and generation, the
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

The refusal reasons are listed under [Refused program policies](../5-integrations/extensions/limacharlie/endpoint-control/alerts.md#refused-program-policies).

The reply lists at most 256 rules. `APP_CONTROL_N_RULES` always gives the
policy's true rule count, so a reply listing fewer rules than that was
capped.

The reply reaches you only if the organization collects
`APP_CONTROL_POLICY_REP`. Endpoint Control sets this up when the
[`ext-exfil`](../5-integrations/extensions/limacharlie/exfil.md) extension is
subscribed.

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
| macOS | The administrator and system trust settings: the certificates they trust as a root | `TrustSettings.Admin`, `TrustSettings.System` |
| macOS | The certificates those trust settings explicitly distrust (sensor version 5.4.3 and later) | `TrustSettings.Admin.Deny`, `TrustSettings.System.Deny` |
| macOS | The certificates whose trust setting could not be read, which are neither trusted nor distrusted by it (sensor version 5.4.3 and later) | `TrustSettings.Admin.Other`, `TrustSettings.System.Other` |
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
| `TrustSettings.Admin` | `TrustSettings.Admin`, and also `TrustSettings.Admin.Deny` and `TrustSettings.Admin.Other`, whose certificates that trust setting does not trust |
| `.Deny` | The macOS certificates explicitly distrusted on the host |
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
require sensor version 5.5.0 or later. See
[Certificate and signature cryptography](edr-events.md#certificate-and-signature-cryptography).

**Bounds.** The listing is bounded so it cannot run away on a host with an
unusually large store. When a bound stops it, the reply says so with
`IS_TRUNCATED` set to `1` and `SCAN_STOPPED_REASON` naming the bound, so a
truncated listing is never mistaken for a complete one.

**Response Event:** [CERT_STORE_LIST_REP](edr-events.md#cert_store_list_rep)

The reply reaches the cloud only if the sensor is set to send
`CERT_STORE_LIST_REP`, which the default
[exfil rules](../5-integrations/extensions/limacharlie/exfil.md) do not include.
Add the event to your exfil rules, or turn it on for one sensor with
[`exfil_add CERT_STORE_LIST_REP`](#exfil_add) before you run the command.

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

### deny_tree

Kill a process and all its running descendants, and keep killing any new process started in that tree. The sensor drops the block after about 10 minutes without a new process to kill. The block is held in memory, so it also ends when the sensor restarts.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `atom` (positional): Atom of the process at the root of the tree, such as the `routing/this` value of its `NEW_PROCESS` event. To give several, put them in one quoted value separated by spaces: `deny_tree "<ATOM_1> <ATOM_2>"`

**Response Event:** None.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'deny_tree <ATOM>'
```

In a D&R rule on `NEW_PROCESS`, use `deny_tree <<routing/this>>` for the new process, or `deny_tree <<routing/parent>>` for its parent. On other events, `<<routing/parent>>` is the process that produced the event.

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
        "MODIFICATION_TIME": 1579000000000
      }
    ]
  }
}
```

---

### dir_find

Search a directory tree for files matching metadata criteria, and optionally
return their hashes. This is the general form of
[dir\_find\_hash](#dir_find_hash): it can filter on size, modification time and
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

### dir_find_hash

Search for files matching a specific SHA-256 hash across a directory tree. To match an MD5 or SHA-1 hash, use [dir\_find](#dir_find) with `--hash`.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `rootDir` (positional, required): Root directory to search
- `fileExp` (positional, required): File name expression supporting basic wildcards like `*` and `?` (e.g., "*.exe")
- `hash` (positional, required): SHA-256 hash to search for, repeatable
- `-d, --depth` (optional): Maximum recursion depth, defaults to a single level

**Response Event:** DIR_FINDHASH_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'dir_find_hash "/var" "*" <SHA256_VALUE>'
```

---

### USB DLP commands

`dlp_status`, `dlp_usb_enforcing`, `dlp_usb_permissive`, `dlp_usb_add` and `dlp_usb_rem` read and change the [USB Data Loss Prevention](../5-integrations/extensions/limacharlie/dlp.md) state of one endpoint: its mode, and its allowlist of USB serial numbers. A command changes the endpoint, not your policy, and the change lasts only until the policy is applied again; see [Live response commands](../5-integrations/extensions/limacharlie/dlp.md#live-response-commands).

**Platforms:** macOS | Windows

| Command | Parameters | Response Event |
| --- | --- | --- |
| `dlp_status` | None | DLP_STATUS_REP, with the mode (`DLP_USB_ENFORCING`) and the allowlist (`DLP_USB_SERIAL_NUMBERS`) |
| `dlp_usb_enforcing` | None | DLP_SET_ENFORCING_REP |
| `dlp_usb_permissive` | None | DLP_SET_PERMISSIVE_REP |
| `dlp_usb_add` | `--usb <serial>` (required): USB serial number to add to the allowlist, repeatable | DLP_USB_ADD_SERIAL_REP |
| `dlp_usb_rem` | `--usb <serial>` (required): USB serial number to remove from the allowlist, repeatable | DLP_USB_REM_SERIAL_REP |

Each reply has an `ERROR`, which is `0` when the command worked.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'dlp_status'
limacharlie task send --sid <SID> --task 'dlp_usb_add --usb <SERIAL_NUMBER>'
```

---

### dns_resolve

Perform DNS resolution on the endpoint to determine what DNS server responds.

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:**

- `domain` (positional, required): Domain name to resolve

**Response Event:** [RECEIPT](edr-events.md#receipt). `ERROR` is `0` when the name resolved and `4294967295` when it did not. The reply does not hold the addresses. A regular [DNS_REQUEST](edr-events.md#dns_request) event may follow from the lookup, but it is not tied to the task.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'dns_resolve "example.com"'
```

---

### doc_cache_get

Retrieve a previously cached document from the sensor's local cache.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-f, --file_pattern` (optional): Pattern to match on the path and name of the document, with the wildcards `*` and `?`

The reply holds one document: the oldest one in the cache that matches the pattern, or the oldest one of all without a pattern. Use a precise pattern to get the document you want.

On macOS, the sensor's default configuration caches no documents, so the reply is empty.

**Response Event:** GET_DOCUMENT_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'doc_cache_get --file_pattern "*.docx"'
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

- `file` (positional, required): Path to the file to delete

**Response Event:** FILE_DEL_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'file_del "/tmp/suspicious_file"'
```

---

### file_get

Retrieve the content of a file from the endpoint. The content comes back in the
reply event itself, as `FILE_CONTENT`, at most 10 MB (10485760 bytes) per
request. To upload a file to LimaCharlie's Artifact storage instead, use
[artifact_get](#artifact_get).

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file` (positional, required): Path to the file to retrieve
- `-o, --offset` (optional): Offset in bytes, in base 10, to begin reading the file at
- `-s, --size` (optional): Maximum number of bytes to read, in base 10. At most 10 MB, which is also what is read when it is omitted

**Response Event:** [FILE_GET_REP](edr-events.md#file_get_rep)

**Files over 10 MB.** A request returns at most 10 MB of a file. When the file
continues past what was returned, the reply has `IS_TRUNCATED` `1` (see below):
read the rest with further requests, each with an `--offset` that starts where
the previous content ended. An `--offset` at or past the end of an ordinary
file is refused with `ERROR` `25`.

**Linux kernel files.** On Linux, most files under `/proc`, and those under
`/sys/kernel/security`, report a size of 0 even though they hold data. Files
under `/sys` report 4096 whatever they hold. Sensors from version 5.4.2 read
such a file to its end, up to the 10 MB limit, and report the size they
actually read. Kernel state such as `/proc/sys/kernel/yama/ptrace_scope`,
`/proc/modules`, `/proc/cmdline` and `/sys/kernel/security/lockdown` can
therefore be retrieved with `file_get`. Older sensors return no content for
these files.

Sensors from version 5.4.2 also add `IS_TRUNCATED` to the reply. It is `1`
when the file continues past what was returned, because of the size limit or
because the read failed partway. Use it, rather than comparing `FILE_SIZE` with
the size of the content, to tell whether you received the whole file. Of the
other things that report a size of 0, only an ordinary empty file comes back
empty. A device, a named pipe, `/proc/kmsg` and anything under tracefs,
debugfs or configfs is refused and never read, since reading one could wait
forever: the reply has `ERROR` `50` and no `FILE_SIZE`. A directory on Windows
is refused with `ERROR` `267`.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'file_get "C:\\Windows\\System32\\calc.exe"'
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

Calculate the SHA-256 hash of a file. For the MD5 and SHA-1 of a file, use [dir\_find](#dir_find) with `--with-hashes`.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file` (positional, required): Path to the file to hash

**Response Event:** FILE_HASH_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'file_hash "/etc/passwd"'
```

**Sample Response:**

```json
{
  "event": {
    "FILE_PATH": "/etc/passwd",
    "HASH": "abc123..."
  }
}
```

---

### file_info

Get detailed metadata about a file without retrieving its contents.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `file` (positional, required): Path to the file

**Response Event:** FILE_INFO_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'file_info "C:\\Program Files\\app.exe"'
```

**Sample Response:**

```json
{
  "event": {
    "FILE_PATH": "C:\\Program Files\\app.exe",
    "FILE_SIZE": 1048576,
    "CREATION_TIME": 1579000000000,
    "MODIFICATION_TIME": 1580000000000,
    "ACCESS_TIME": 1581000000000
  }
}
```

---

### file_mov

Move or rename a file on the endpoint filesystem.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `srcFile` (positional, required): Source file path
- `dstFile` (positional, required): Destination file path

**Response Event:** FILE_MOV_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'file_mov "/tmp/file.txt" "/tmp/renamed.txt"'
```

---

### File placement commands: file_place, file_verify, file_remove

Three commands that create a file with given content and owner, check that a path still holds exactly that content, and remove it only if it still does. They never overwrite: if anything exists at the path, nothing changes. [Deception](../5-integrations/extensions/limacharlie/deception.md) uses them to place, check and remove decoy files, and you can use them for any file that must be put in place safely and taken back only if nobody changed it.

**Requirements** (all three commands):

- **Sensor version:** 5.5.0 or later. An older sensor does not run them: it sends only the usual `RECEIPT`, never a reply event of these commands. The sensor reports whether it can run them in its [`DEBUG_DATA_REP`](edr-events.md#debug_data_rep) (see below).
- **Permission:** `sensor.task`. They can change any file on the host as the sensor's account (root or SYSTEM), like `file_del`, `file_mov` and `put`.
- **An expiry on every task.** The task must be sent with an expiry (the `expiry` parameter of the tasking API: a Unix time in seconds, in the future and at most 15 minutes ahead). A task without one, or with a later one, is refused before it is sent. The sensor does not start a task whose expiry has passed, so a task delayed in transit is not run late. Because of this, these commands cannot be sent with `limacharlie task send` or from the sensor console, which send no expiry: send them through the API with `expiry`, for example:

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

- `--pattern` (required): Path or pattern to monitor (supports wildcards), repeatable

**Response Event:** [RECEIPT](edr-events.md#receipt), with `ERROR` `0` on success

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'fim_add --pattern "C:\\Windows\\System32\\*.dll"'
```

---

### fim_del

Remove a File Integrity Monitoring watch.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--pattern` (required): Path pattern to stop monitoring, repeatable

**Response Event:** [RECEIPT](edr-events.md#receipt), with `ERROR` `0` on success and `3` when the pattern was not being monitored

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'fim_del --pattern "C:\\Windows\\System32\\*.dll"'
```

---

### fim_get

List all active File Integrity Monitoring watches on the sensor.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** FIM_LIST_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'fim_get'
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
limacharlie task send --sid <SID> --task 'force_sync'
```

---

### get_debug_data

Retrieve internal sensor debug data for troubleshooting.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** DEBUG_DATA_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'get_debug_data'
```

Sensors running version 5.3.6 or later include a `LOSS_ACCOUNTING` sequence in the reply, reporting how many events the sensor's outbound queue has evicted or refused (in events and in bytes), how deep the queue currently is, and the bounds it is enforcing. See [the LOSS_ACCOUNTING field reference](edr-events.md#loss_accounting) for a description of each value.

---

### heap_walk

Have the sensor measure its own memory heaps by walking them. It is a diagnostic of the sensor itself, used to tell a fragmented heap from a memory leak in the sensor process. It reads nothing about other processes.

> **Note:** A walk holds up every sensor thread that allocates memory for as long as it lasts, a fraction of a second on a healthy sensor. On a sensor whose heap is damaged, a walk can hang the sensor. Send it only to diagnose the sensor's own memory use.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** HEAP_WALK_REP, with the measurements in `HEAP_SUMMARY`. The sensor refuses a walk while another one is running, or less than 30 seconds after the last one ended: the reply then has `ERROR` `170` and no `HEAP_SUMMARY`.

> **Note:** Requires sensor version 5.4.5 or later. Older sensors silently drop the request.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'heap_walk'
```

---

### hidden_module_scan

Scan for hidden or stealthy modules loaded in process memory that may not appear in normal module lists.

**Platforms:** Windows | Linux

**Parameters:**

- `pid` (positional, optional): Specific process ID to scan (default: all processes)

**Response Event:** [HIDDEN_MODULE_DETECTED](edr-events.md#hidden_module_detected). Every scan, with or without a finding, ends with one `HIDDEN_MODULE_DETECTED` that holds only `ERROR` `0` and an `ERROR_MESSAGE` of `done`. A hidden module is reported by a `HIDDEN_MODULE_DETECTED` of its own, which describes the memory region (`BASE_ADDRESS`, `MEMORY_SIZE`) and the `PROCESS` it was found in, and has no `ERROR_MESSAGE`. A D&R rule on `HIDDEN_MODULE_DETECTED` should test `BASE_ADDRESS`, or it fires at the end of every scan.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'hidden_module_scan 1234'
```

---

### history_dump

Export a dump of recent events from the sensor's local event cache.

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:**

- `-r, --rootatom` (optional): Only dump the events in the tree rooted at this atom
- `-a, --atom` (optional): Only dump the event with this atom
- `-e, --event` (optional): Only dump events of this type (e.g., `NEW_PROCESS`)

Without a filter, the whole cache is dumped.

**Response Event:** HISTORY_DUMP_REP. Each dumped event arrives as an event of its own type, and `HISTORY_DUMP_REP` marks the end of the dump. On Chrome and Edge, a [RECEIPT](edr-events.md#receipt) event marks the end instead. A dumped event leaves the cache, so a second dump does not return it again.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'history_dump'
```

---

### hollowed_module_scan

Compare the modules loaded in a process with their files on disk, and report the modules whose content in memory does not match the file, a sign of process hollowing.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `pid` (positional, optional): Specific process ID to scan (default: all processes)

**Response Event:** MODULE_MEM_DISK_MISMATCH. Each process with a mismatch is reported in a `MODULE_MEM_DISK_MISMATCH` of its own, which describes the process and lists the modules concerned in `MODULES`. Every scan, with or without a finding, also ends with one more `MODULE_MEM_DISK_MISMATCH` that holds only `ERROR` and an `ERROR_MESSAGE` of `done`. A D&R rule on `MODULE_MEM_DISK_MISMATCH` should test `MODULES`, or it fires at the end of every scan.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'hollowed_module_scan 1234'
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
limacharlie task send --sid <SID> --task 'log_get --file "C:\\Windows\\System32\\winevt\\Logs\\Security.evtx"'
```

For continuous collection of Windows Event Logs (`wel://<Channel>:<filter>`) or macOS Unified Logs
(`mul://<predicate>`), use Artifact Collection rules instead. See
[Ingesting Windows Event Logs](../2-sensors-deployment/tutorials/windows-event-logs.md),
[macOS Unified Logs](../2-sensors-deployment/tutorials/macos-unified-logs.md) and the
[Artifact extension](../5-integrations/extensions/limacharlie/artifact.md).

---

### logoff

Log every user off the host. Programs the users have open are closed, so unsaved work can be lost. The sensor does it by running a script on the host, the way [run](#run) does.

**Platforms:** macOS | Windows

**Parameters:**

- `--is-confirmed` (required): Must be specified as a confirmation that you want to log the users off

**Response Event:** [RECEIPT](edr-events.md#receipt), as for `run`.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'logoff --is-confirmed'
```

---

### mem_find_string

Search process memory for specific string patterns.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-p, --pid` (required): Process ID to scan
- `-s, --string` (required): String to search for, repeatable

A search string is matched, case sensitive, against each whole string found in memory: `password` only finds a string that is exactly `password`. Use wildcards to match part of a string, as in `*password*`. Only strings of 5 to 128 characters are searched, so a shorter or longer string in memory is never matched, even with wildcards.

**Response Event:** MEM_FIND_STRING_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'mem_find_string --pid 1234 --string "*password*"'
```

---

### mem_find_handle

Find handles (file, registry, process) held by a process on Windows.

**Platforms:** Windows

**Parameters:**

- `handle` (positional, required): Substring of the handle names to search for

Every process is searched. To list the handles of one process, use `mem_handles --pid <PID>`.

**Response Event:** MEM_FIND_HANDLE_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'mem_find_handle "malware.exe"'
```

---

### mem_handles

List the open handles (files, registry keys, processes and other objects) of one process, or of every process, on Windows. To search for a handle by name instead, use [mem_find_handle](#mem_find_handle).

**Platforms:** Windows

**Parameters:**

- `-p, --pid` (optional): Process ID to list the handles of. Without it, or with `0`, the handles of every process are listed
- `-a, --processatom` (optional): Atom of the process to list the handles of, used instead of `--pid`

**Response Event:** [MEM_HANDLES_REP](edr-events.md#mem_handles_rep). `HANDLES` has one entry per handle, with its `HANDLE_NAME`, `HANDLE_TYPE`, `HANDLE_VALUE` and `PROCESS_ID`.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'mem_handles --pid 1234'
```

---

### mem_map

Get memory map of a process showing loaded modules and memory regions.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-p, --pid` (required unless `--processatom` is given): Process ID to map
- `-a, --processatom` (optional): Atom of the process to map, in place of `--pid`

**Response Event:** MEM_MAP_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'mem_map --pid 1234'
```

---

### mem_read

Read raw memory from a process at a specific address.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-p, --pid` (required unless `--processatom` is given): Process ID
- `-a, --processatom` (optional): Atom of the process to read from, in place of `--pid`
- `base_address` (positional, required): Memory address to read from (hex format)
- `size` (positional, required): Number of bytes to read, also in hex format (`400` is 1024 bytes)
- `-f, --local-file` (optional): Write the memory to this file on the host instead of returning it. A read of more than 10 MB is refused without it

**Response Event:** MEM_READ_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'mem_read --pid 1234 0x00400000 400'
```

---

### mem_strings

Extract the readable strings of 5 to 128 characters from a process's memory. Shorter and longer strings are not reported.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-p, --pid` (required unless `--processatom` is given): Process ID to scan
- `-a, --processatom` (optional): Atom of the process to scan, in place of `--pid`

**Response Event:** MEM_STRINGS_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'mem_strings --pid 1234'
```

---

### netstat

Get current network connections on the endpoint (similar to netstat command).

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** [NETSTAT_REP](edr-events.md#netstat_rep)

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'netstat'
```

**Sample Response:**

```json
{
  "event": {
    "NETWORK_ACTIVITY": [
      {
        "PROTOCOL": "tcp4",
        "SOURCE": {
          "IP_ADDRESS": "192.168.1.100",
          "PORT": 50234
        },
        "DESTINATION": {
          "IP_ADDRESS": "93.184.216.34",
          "PORT": 443
        },
        "STATE": 5,
        "PROCESS_ID": 1234
      }
    ]
  }
}
```

---

### os_kill_process

Terminate a running process.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-p, --pid` (required unless `--processatom` is given): Process ID to terminate
- `-a, --processatom` (optional): Atom of the process to terminate, in place of `--pid`

**Response Event:** OS_KILL_PROCESS_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_kill_process --pid 1234'
```

---

### os_packages

List installed software packages on the endpoint. On Chrome and Edge, list the extensions and apps installed in the browser.

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Response Event:** [OS_PACKAGES_REP](edr-events.md#os_packages_rep)

A package entry names where it was found in `OS_PACKAGE_SOURCE`: `msi` and `hotfix` on Windows, `dpkg`, `rpm`, `flatpak` and `snap` on Linux, `app` and `homebrew` on macOS. Sensors from version 5.6.0 also report `appx` packages on Windows and, on every platform, software found on disk that no package manager knows about: `pypi`, `npm`, `maven`, `jar` and `app-catalogue`.

Package entries may include `OS_PACKAGE_PUBLISHER`, `OS_PACKAGE_UNINSTALL_STRING`, and `OS_PACKAGE_INSTALL_LOCATION`. These fields are optional and omitted when the sensor has no value for them, and `OS_PACKAGE_UNINSTALL_STRING` is sent on Windows only; see the response event reference for field descriptions and RPCM tags.

Sensors from version 5.6.0 add two fields to the top level of the reply: `OS_PACKAGE_SCAN_MS`, the time the search for software on disk took, in milliseconds, and `OS_PACKAGE_SCAN_INCOMPLETE` when a limit cut a source short. It lists those sources, separated by commas. A package of such a source that is missing from the reply was not seen, which does not mean it is not installed.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_packages'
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

**Parameters:**

- `-p, --pid` (optional): Only report the process with this ID
- `--is-no-modules` (optional): Do not report the modules loaded in each process

**Response Event:** [OS_PROCESSES_REP](edr-events.md#os_processes_rep) (one event, with every process in its `PROCESSES` list)

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_processes'
```

**Sample Response:**

```json
{
  "event": {
    "PROCESSES": [
      {
        "PROCESS_ID": 1234,
        "PARENT_PROCESS_ID": 5678,
        "COMMAND_LINE": "C:\\Windows\\System32\\notepad.exe",
        "FILE_PATH": "C:\\Windows\\System32\\notepad.exe",
        "USER_NAME": "DOMAIN\\user"
      }
    ]
  }
}
```

---

### os_resume

Resume a suspended process.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-p, --pid` (required unless `--processatom` is given): Process ID to resume
- `-a, --processatom` (optional): Atom of the process to resume, in place of `--pid`

**Response Event:** OS_RESUME_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_resume --pid 1234'
```

---

### os_services

List all services/daemons running on the endpoint.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** OS_SERVICES_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_services'
```

---

### os_suspend

Suspend (pause) a running process.

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `-p, --pid` (required unless `--processatom` is given): Process ID to suspend
- `-a, --processatom` (optional): Atom of the process to suspend, in place of `--pid`

**Response Event:** OS_SUSPEND_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_suspend --pid 1234'
```

---

### os_autoruns

List programs configured to run automatically at system startup.

**Platforms:** macOS | Windows

**Parameters:** None

**Response Event:** OS_AUTORUNS_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_autoruns'
```

---

### os_drivers

List all loaded kernel drivers/modules.

**Platforms:** Windows | Linux

**Parameters:** None

**Response Event:** OS_DRIVERS_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_drivers'
```

---

### os_users

List the user accounts Windows reports for the host. On a member of a domain, these are the host's local accounts.

**Platforms:** Windows (64-bit)

**Parameters:** None

**Response Event:** [OS_USERS_REP](edr-events.md#os_users_rep). `USERS` has one entry per account, with its `USER_NAME` and what Windows records about it, such as `SECURITY_ID` (the account's SID), `FULL_NAME`, `HOME_DIR`, `PASSWORD_AGE` (in seconds) and `LAST_LOGON`.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_users'
```

---

### os_version

Get detailed operating system version information.

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** OS_VERSION_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'os_version'
```

**Sample Response:**

```json
{
  "event": {
    "VERSION_MAJOR": 11,
    "VERSION_MINOR": 0,
    "BUILD_NUMBER": 22631,
    "FRIENDLY": {
      "EDITION": "Professional",
      "RELEASE": "23H2"
    }
  }
}
```

The sample is from Windows 11. The fields differ by platform: on Linux, `VERSION_MAJOR` and `VERSION_MINOR` are the kernel's release and version as text, beside `DISTRIBUTION`. From sensor version 5.6.0, a Windows reply can also hold `DOTNET_FRAMEWORK` (the .NET Framework's patch level) and `DEFENDER` (Microsoft Defender's engine, platform and signature versions).

---

### put

Copy a [payload](../2-sensors-deployment/endpoint-agent/payloads.md) to the host without running it. Use it to place a tool or a configuration file that another command, or the user, will use later. To run a payload, use [run](#run) with `--payload-name`. To place a file and check later that it is still there, see the [file placement commands](#file-placement-commands-file_place-file_verify-file_remove).

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--payload-name` (required): Name of the payload to copy
- `--payload-path` (optional): Full path to write the file to, including its name. A file already there is replaced. Without it, the file stays in the sensor's temporary directory under a generated name
- `--is-ignore-cert` (optional): Ignore SSL certificate mismatches when downloading the payload

On macOS and Linux, `--payload-path` must be on the same file system as the sensor's temporary directory. If it isn't, the `RECEIPT` says in `ERROR_MESSAGE` that the payload was downloaded but could not be moved.

The file is not removed afterwards. Delete it with [file_del](#file_del) when you no longer need it.

**Response Event:** [RECEIPT](edr-events.md#receipt). `ERROR` is `200` on success, not `0`, and `FILE_PATH` is where the file is on the host.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'put --payload-name my-tool.exe --payload-path "C:\\Windows\\Temp\\my-tool.exe"'
```

---

### reboot

Reboot the host immediately. The sensor runs the operating system's own command (`shutdown /r /t 0` on Windows, `shutdown -r now` on macOS), the way [run](#run) does.

**Platforms:** macOS | Windows

**Parameters:**

- `--is-confirmed` (required): Must be specified as a confirmation that you want to reboot the host

**Response Event:** [RECEIPT](edr-events.md#receipt), as for `run`. No reply is guaranteed: the host may go down before the sensor sends it.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'reboot --is-confirmed'
```

---

### rejoin_network

Re-enable network connectivity for a sensor that was previously isolated.

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:** None

**Response Event:** [RECEIPT](edr-events.md#receipt). The isolation is lifted only when its `ERROR` is `0`. On the endpoint agent (macOS, Windows, Linux), `ERROR` `50` means the sensor's kernel component could not lift the isolation, and `110` that the kernel component is not available.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'rejoin_network'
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
limacharlie task send --sid <SID> --task 'repair_core_config --dry-run'
limacharlie task send --sid <SID> --task 'repair_core_config'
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

### restart

Tell the sensor process to stop, so that its service manager starts it again. Use [restart_core](#restart_core) instead on sensor version 5.3.10 and later: it first checks that the sensor will come back and that the host is not isolated, and it says why when it refuses. `restart` checks neither, and is mostly useful on older sensors.

- Don't use it on a sensor that runs in the foreground (started with `-d`) or in any other way without a service manager: nothing starts it again.
- Don't use it on a host that is isolated from the network. See the note under [restart_core](#restart_core).

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** None. To confirm the restart, check that the sensor reconnects. If the sensor is offline, the command fails with `sensor not online`.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'restart'
```

---

### restart_core

Restart the sensor process. The sensor shuts down exactly as it would for an administrative stop, and its service manager (systemd, launchd, or the Windows Service Control Manager) starts it again. Unlike [restart](#restart), it refuses when the restart is not safe, and says why.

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

**Platforms:** macOS | Windows | Linux

**Permissions:** `payload.use` in addition to `sensor.task`, even when only `--shell-command` is used.

**Parameters:**

- `--shell-command` (required unless `--payload-name` is given): Shell command to execute
- `--payload-name` (optional): Name of the payload to run, in place of `--shell-command`
- `--arguments` (optional): Arguments to run the payload with
- `--interpreter` (optional): Interpreter to run the payload with
- `--user` (optional): Run the command as this user instead of as the sensor
- `--timeout` (optional): Number of seconds to wait for the command to end (default: 30)
- `--is-ignore-cert` (optional): Ignore SSL certificate mismatches when downloading the payload

**Response Event:** [RECEIPT](edr-events.md#receipt). Its `ERROR` is the exit status of the command, `FILE_PATH` is the command line that was run, and `STDOUT` and `STDERR` hold its output.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'run --shell-command "ps aux | grep chrome"'
```

---

### seal

Seal or unseal the sensor. A sealed sensor cannot be stopped, replaced or uninstalled locally, even by an administrator.

**Platforms:** Windows, macOS, Linux (macOS and Linux need sensor version 5.5.0 or later)

**Parameters:**

- `--enable`: seal the sensor
- `--disable`: remove the seal

**Response Event:** [RECEIPT](edr-events.md#receipt), with `ERROR` `0` on success

The sensor keeps its seal across restarts. The cloud, however, applies your organization's recorded setting every time the sensor connects, so a seal sent directly with this command can be undone at the next connection. To keep a sensor sealed, seal it from the web app, the CLI (`limacharlie endpoint-policy seal`) or the [`seal` response action](response-actions.md#seal). See [Tamper Resistance](../2-sensors-deployment/endpoint-agent/tamper-resistance.md).

---

### segregate_network

Isolate a sensor from the network (except LimaCharlie cloud connectivity).

**Platforms:** macOS | Windows | Linux | Chrome | Edge

**Parameters:** None

**Response Event:** [RECEIPT](edr-events.md#receipt). The sensor is isolated only when its `ERROR` is `0`.

On the endpoint agent (macOS, Windows, Linux), the `ERROR` says what happened:

| `ERROR` | Meaning |
| --- | --- |
| `0` | The host is isolated |
| `50` | The sensor's kernel component could not apply the isolation |
| `110` | The sensor's kernel component is not available. The sensor waits up to 60 seconds for it before it answers |
| `170` | A sensor restart or another isolation request is in progress; send the command again (sensor version 5.6.0 and later) |

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'segregate_network'
```

---

### set_performance_mode

Turn performance mode on or off. In performance mode, the sensor stops collecting file and named pipe events, which lowers its cost on servers with heavy disk activity. What is built from file events stops too: [NEW_DOCUMENT](edr-events.md#new_document), [FILE_TYPE_ACCESSED](edr-events.md#file_type_accessed) and the file hits of [File Integrity Monitoring](edr-events.md#fim_hit).

The mode is held in memory. It lasts until you send the command again without `--is-enabled`, or until the sensor restarts. On macOS and Linux, some file events from that time can still arrive when the mode ends. For a lasting change on Windows sensors, use the Performance Rules of the [Exfil extension](../5-integrations/extensions/limacharlie/exfil.md).

**Platforms:** macOS | Windows | Linux

**Parameters:**

- `--is-enabled` (optional): Turn performance mode on. Without it, the command turns performance mode off

**Response Event:** two [RECEIPT](edr-events.md#receipt) events. One, with `ERROR` `0`, confirms that file event collection was turned off or back on. The other is the answer of the Windows kernel driver, which also stops or resumes its own file monitoring:

| `ERROR` | Meaning |
| --- | --- |
| `0` | The driver changed mode |
| `50` | The driver did not change mode: it was already in the mode you asked for, or it has to keep monitoring files for Endpoint Control or a mitigation. This is also the normal answer on macOS and Linux |
| `110` | The sensor's kernel component is not available |

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'set_performance_mode --is-enabled'
```

---

### shutdown

Shut the host down immediately. The sensor runs the operating system's own command (`shutdown /s /t 0` on Windows, `shutdown -h now` on macOS), the way [run](#run) does. The host stays off, and out of reach of LimaCharlie, until someone turns it back on. To restart it instead, use [reboot](#reboot).

**Platforms:** macOS | Windows

**Parameters:**

- `--is-confirmed` (required): Must be specified as a confirmation that you want to shut the host down

**Response Event:** [RECEIPT](edr-events.md#receipt), as for `run`. No reply is guaranteed: the host may go down before the sensor sends it.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'shutdown --is-confirmed'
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

**Response Event:** SERVICE_UNINSTALL_REP with `--native`: a refusal or a failure is always reported, and on success the sensor may be gone before its reply is sent. Without `--native`, no reply is guaranteed (sensor uninstalls and disconnects).

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'uninstall --is-confirmed'
limacharlie task send --sid <SID> --task 'uninstall --is-confirmed --native'
```

---

### usb_list_devices

List every USB device currently attached to the host, whatever its class,
except USB hubs, which are left out. This is the general form of
[usb_list_keys](#usb_list_keys), which reports only mass-storage keys. The
command takes no arguments.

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

This is what a Linux or macOS sensor sends. `USB_USB_VERSION` is the USB
revision in hundredths, so `300` is USB 3.0. A Windows sensor always reports
`USB_USB_VERSION` `0` and never sends `USB_MANUFACTURER_STRING`. The fields are
described under [USB_DEVICE_LIST_REP](edr-events.md#usb_device_list_rep).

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

### usb_list_keys

List the USB mass-storage devices currently attached to the host, with the serial number of each. The serial numbers are what a [USB Data Loss Prevention](../5-integrations/extensions/limacharlie/dlp.md) allowlist is built from. To list the USB devices of every class, use [usb_list_devices](#usb_list_devices).

**Platforms:** macOS | Windows | Linux

**Parameters:** None

**Response Event:** USB_KEY_LIST_REP, with one entry per device in `USB_KEYS`. A host with none attached is not an error: the reply has `ERROR` `0` and no device. The fields are described under [Finding USB serial numbers](../5-integrations/extensions/limacharlie/dlp.md#finding-usb-serial-numbers).

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'usb_list_keys'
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

**Response Event:** SERVICE_UPGRADE_REP. A refusal or a failure is always reported; on success the sensor may restart before its reply is sent.

| `ERROR` | Meaning |
| --- | --- |
| `0` | The upgrade was started. Without `--force`, it is also the answer when the sensor already runs the requested release and nothing was installed |
| `5` | A sealed sensor refused a release that does not enforce the seal (see [Tamper Resistance](../2-sensors-deployment/endpoint-agent/tamper-resistance.md)) |
| `170` | The sensor is busy, for example with another lifecycle command (`uninstall --native`, `restart_core`, `repair_core_config`); try again |
| Any other value | The upgrade did not start, for example because the release could not be downloaded or verified |

Since `0` does not always mean a new release was installed, confirm an upgrade by the version the sensor reports once it reconnects.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'upgrade_core --beta'
limacharlie task send --sid <SID> --task 'upgrade_core --beta --version 5.3.3'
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

A target is not required: a scan sent with none scans process memory across the whole host.

**Other options:**

- `--is-no-validation` (optional): skip the backend check that the rules compile before the task is sent
- `--is-memory-only` (optional, default `true`): a process scan reads the memory of the process only. With `--is-memory-only=false` it also scans the file of each module the process has loaded

**Response Event:** [YARA_DETECTION](edr-events.md#yara_detection) for each match. Every scan, with or without a match, also ends with one more `YARA_DETECTION` that holds only `ERROR` and an `ERROR_MESSAGE` of `done`. A D&R rule on `YARA_DETECTION` should test `RULE_NAME`, or it fires at the end of every scan.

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

### yara_update

Give the sensor a set of YARA rules to scan with continuously. The sensor then scans the memory of the running processes, one at a time, and the programs and modules it sees being loaded. To scan one target once, use [yara_scan](#yara_scan).

Each `yara_update` replaces the whole set, so pass every rule you want in one command. The set is held in memory and is lost when the sensor restarts. To put it back, send the command again, for example from a D&R rule on the [CONNECTED](edr-events.md#connected) event. To run one-time scans across many sensors, use the [YARA extension](../5-integrations/extensions/third-party/yara.md).

**Platforms:** macOS | Windows | Linux

**Syntax:** `yara_update <rule> [<rule> ...]`

**Parameters:**

- `rule` (positional, at least one): A rule, in any of the forms [yara_scan](#yara_scan) accepts: `hive://yara/<name>`, an `https://` URL, an [Authenticated Resource Locator](authentication-resource-locator.md), or the rule text, literal or in base64
- `--is-no-validation` (optional): Skip the backend check that the rules compile before the task is sent. If the sensor cannot compile them, it keeps the set it had

**Response Event:** None. Matches arrive as [YARA_DETECTION](edr-events.md#yara_detection) events.

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'yara_update hive://yara/malware-rule hive://yara/yara-webshells'
```

---

### pcap_ifaces

List available network interfaces for packet capture.

**Platforms:** Linux

**Parameters:** None

**Response Event:** [PCAP_LIST_INTERFACES_REP](edr-events.md#pcap_list_interfaces_rep)

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'pcap_ifaces'
```

---

### reg_list

List Windows registry keys and values.

**Platforms:** Windows

**Parameters:**

- `reg` (required, positional): Registry path to list. Must start with one of `hkcr`, `hkcc`, `hkcu`, `hklm`, `hku` (e.g., `hklm\software`). Backslashes must be escaped.
- `-d, --depth` (optional): Also list the subkeys and values this many levels below the key (max: 32). By default only the key's own values and subkey names are listed

**Response Event:** REGISTRY_LIST_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'reg_list "hklm\\software\\microsoft\\windows\\currentversion\\run"'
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
limacharlie task send --sid <SID> --task 'reg_get "hklm\\software\\microsoft\\windows\\currentversion\\run" "OneDrive"'
```

---

### epp_status

Get the state of the antivirus on the host:

- **Windows:** the status of Microsoft Defender. When it cannot be read, the reply lists the antivirus products registered with Windows Security Center instead. Windows Server has no Security Center, so only client editions of Windows give that list.
- **macOS:** the version of XProtect, and whether it is running.

See [Endpoint Protection](../5-integrations/extensions/limacharlie/epp.md) for how to manage Defender across an organization.

**Platforms:** macOS | Windows

**Parameters:** None

**Response Event:** EPP_STATUS_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'epp_status'
```

---

### epp_scan

Trigger an Endpoint Protection (EPP) scan on a file or directory.

**Platforms:** Windows

**Parameters:**

- `path` (positional, required): File or directory to scan

**Response Event:** EPP_SCAN_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'epp_scan "C:\\Users\\Public"'
```

---

### epp_list_exclusions

List EPP scan exclusions currently configured on the sensor.

**Platforms:** Windows

**Parameters:** None

**Response Event:** EPP_LIST_EXCLUSIONS_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'epp_list_exclusions'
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
limacharlie task send --sid <SID> --task 'epp_add_exclusion "C:\\safe_app" --type path'
limacharlie task send --sid <SID> --task 'epp_add_exclusion "safe_app.exe" --type process'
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
limacharlie task send --sid <SID> --task 'epp_rem_exclusion "C:\\safe_app" --type path'
```

---

### epp_list_quarantine

List files currently in EPP quarantine.

**Platforms:** Windows

**Parameters:** None

**Response Event:** EPP_LIST_QUARANTINE_REP

**Usage Example:**

```bash
limacharlie task send --sid <SID> --task 'epp_list_quarantine'
```

---

## Command Usage Notes

**General Syntax:**

```bash
limacharlie task send --sid <SENSOR_ID> --task '<COMMAND_NAME> [--param value ...]'
```

`task send` does not wait for the result: the reply arrives as the response event listed for the command. The sensor must be online. To reach sensors that may be offline, use [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md). Quote the whole command string, as in the examples on this page, so your shell passes it to the sensor unchanged.

To wait for the reply and print it in your terminal, use `task request` instead. It takes the command string as `--command` rather than `--task`, and waits up to `--timeout` seconds (default: 30):

```bash
limacharlie task request --sid <SENSOR_ID> --command '<COMMAND_NAME> [--param value ...]' --timeout 60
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
- Three commands are exceptions: the `RECEIPT` of `put`, and the `LOG_GET_REP` of `artifact_get` and each file it lists, carry `200` on success, and the `ERROR` in the `RECEIPT` of `run` is the exit status of the command it ran

**Permissions:**
Some commands require elevated privileges (root/administrator) on the endpoint to execute successfully.

**Timeouts:**
The sensor has no single timeout for commands: a command runs until it is done. A command that can run for a long time has a limit of its own, given in its section, such as `--timeout` on `run` (30 seconds by default) and `--max-seconds` on `dir_find`, `file_grep`, `repo_list` and `artifact_get` (120 seconds by default). A program that waits for a reply has a timeout of its own: `limacharlie task request` waits 30 seconds unless given another `--timeout`. When that wait ends first, the command still runs on the sensor and its reply event is still sent. [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md) makes sure a command reaches a sensor that is offline; it does not change how long a command may run.
