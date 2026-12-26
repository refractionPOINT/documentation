# Host Posture: Rule Language Reference

This page is the complete reference for `lc-posture/v1`, the language of [Host Posture](host-posture.md) rules. For a walkthrough, start with [Writing rules](host-posture-writing-rules.md). For complete, tested rules to copy, see [Rule examples](host-posture-rule-examples.md).

Two programs read your rule, and this page states the behaviour of both:

- **The hive check** runs when you save the rule into the [`host_posture_rule`](../../../7-administration/config-hive/host-posture-rule.md) hive. It checks the document and runs the rule's `tests` against mocked probe results. It never touches a host.
- **The evaluator** runs on the host, inside the sensor, at each scan. It performs the reads (the probes) and evaluates your conditions against what it read.

Where the two differ, this page says so. A rule can pass its tests at save time and still behave differently on a host if it relies on one of those differences, so read the notes marked **On the host**.

## Sensor and evaluator versions

| Item | Value |
| --- | --- |
| Language | `apiVersion: lc-posture/v1`. The only version. |
| Evaluator in sensors 5.4.3 and 5.4.4 | 1.2 |
| Evaluator in sensor 5.4.5 | 1.3 |
| Evaluator in sensor 5.5.0 | 1.4 |
| Evaluator in sensor 5.5.1 | 1.5 |
| Evaluator in sensor 5.6.0 | 1.7 |
| Highest `requires.evaluator` the hive's tests can run | `"1.7"` |

Rules you write need **sensor 5.4.4 or later**:

- Sensor 5.4.2 runs only rules sealed by an earlier design and reports every rule from the hive as `unsupported`.
- Sensor 5.4.3 runs every rule, but for a rule whose `id` does not start with `lc.` it ignores `absent_is_pass` and `tolerate_unreadable`. Such a rule can report `error` or `not_applicable` where 5.4.4 reports `pass`.
- Sensors older than 5.4.2 have no posture scan.

For these reasons Host Posture does not scan a sensor older than 5.4.4. It lists the host as [needing a sensor update](host-posture.md#why-a-host-has-no-results) and never counts it as passing.

What each evaluator version adds (sensor 5.4.3 already carries evaluator 1.2, but the rules you write need 5.4.4 or later, as above):

| Evaluator | Adds | Sensors |
| --- | --- | --- |
| 1.1 | The [`registry_values`](#registry_values) probe and the `windows.av.health` catalog item. | 5.4.3 and later |
| 1.2 | The [`code_signature`](#code_signature) probe. | 5.4.3 and later |
| 1.3 | The [`yara`](#yara) probe runs (older sensors report it `unsupported`), and the [`packages`](#packages) probe reads Windows' installed-programs list (older sensors report it `unsupported` on Windows). | 5.4.5 and later |
| 1.4 | The key and signature algorithms of a [`certs`](#certs) certificate. | 5.5.0 and later |
| 1.5 | Windows policy: six more [registry roots](#registry), the `windows.account.*` and `windows.audit.*` [catalog items](#windows) and the [`user_right`](#user_right) probe. | 5.5.1 and later |
| 1.6 | The [`user_registry`](#user_registry) probe: one registry value in the `HKCU` hive of every logged-on user. | 5.6.0 and later |
| 1.7 | [Linux](#linux) root volume encryption and inbound firewall state. | 5.6.0 and later, on Linux |

Set `requires.evaluator` in every rule, to the version of the newest feature it uses:

- `"1.1"` for most rules. The hive refuses `registry_values` and `state: windows.av.health` without it.
- `"1.2"` for a rule with a `code_signature` probe. The hive refuses the probe without it.
- `"1.3"` for a rule with a `yara` probe, or a `packages` probe on Windows. The hive does not require it, but it makes an older sensor report the rule `unsupported` with the reason `evaluator_version`, which names the cause. Without it, the same sensor reports `unsupported` with `probe_unsupported`. Neither ever reports `pass`.
- `"1.4"` for a rule that reads the key or signature algorithm fields of a `certs` certificate.
- `"1.5"` for a rule that reads a registry key under one of the [roots 1.5 added](#registry), a `windows.account.*` or `windows.audit.*` catalog item, or a `user_right` probe. The hive refuses a rule that uses any of these with a lower `requires.evaluator`.
- `"1.6"` for a rule with a `user_registry` probe. The hive refuses the probe with a lower `requires.evaluator`.
- `"1.7"` for `linux.root.dm_crypt` or `linux.firewall.input_active`. The hive refuses either item with a lower `requires.evaluator`.

The hive runs tests up to evaluator `"1.7"`. Above that version, every test reports `unsupported` and the hive refuses a rule that has tests.

A sensor whose evaluator is older than a rule's `requires.evaluator` reports the rule `unsupported` with the reason `evaluator_version`, never `error`. That includes a rule that reads a registry key under a root 1.5 added: without `"1.5"`, an older sensor would refuse the key (`invalid`, `registry_root`) and report `error`.

!!! warning "Sensors in containers"
    The evaluator reads the filesystem that the sensor process sees. A sensor that runs in a container evaluates the container's files, packages and `/proc`, not the node's. On sensor 5.4.4, a sensor in a container that lacks the `DAC_READ_SEARCH` capability (the default for Docker and Kubernetes) reports every rule as `error` with the reason `evaluator_unavailable`. Grant the capability (`--cap-add DAC_READ_SEARCH`, or `securityContext.capabilities.add: ["DAC_READ_SEARCH"]`). Sensor 5.4.5 and later run without it, and report only the rules whose files they cannot read, as `unreadable:<probe>:no_cap_dac_read_search`. YARA process scans need a further capability, `CAP_SYS_PTRACE` (see [Limits of process scans](#limits-of-process-scans)).

The evaluator does not run on 32-bit x86 Linux (i386) sensors: it refuses to start without its confinement, which that platform does not support. Host Posture rules do not run there, and report `error`, never `pass`.

## The document

A rule is one YAML document (JSON in the API). Top-level fields not listed here are refused at save, so a misspelled top-level field cannot be silently ignored. Keys inside most probes are not checked: see [Probes](#probes).

| Field | Required | Rules |
| --- | --- | --- |
| `apiVersion` | Yes | `lc-posture/v1`. |
| `kind` | Yes | `Signature`. |
| `id` | Yes | Matches `^[a-z0-9][a-z0-9_-]*(\.[a-z0-9][a-z0-9_-]*)+$`: lowercase, at least two dot-separated parts, at most 256 bytes. Must equal the hive record name. Any prefix is allowed. Use your own, such as `acme.`, and keep `lc.` for LimaCharlie's default pack. |
| `version` | Yes | An integer, 1 or more. Raise it whenever probes or conditions change. |
| `title` | Yes | One line, at most 256 bytes. Shown in results and findings. |
| `severity` | Yes | `critical`, `high`, `medium`, `low` or `info`. |
| `platforms` | Yes | A non-empty list of `linux`, `windows`, `macos`. The rule is sent only to sensors of these platforms. |
| `probes` | Yes | A map of probe name to [probe](#probes). At most 16. |
| `violation` | Yes | A [condition](#conditions). A `bool`, or a `list(string)` of [instances](#instances). |
| `applies_when` | No | A condition returning `bool`. When false, the result is `not_applicable`. Defaults to true. |
| `evidence` | No | A map of label to condition. Evaluated only on `fail`. See [Evidence](#evidence). |
| `absent_is_pass` | No | A list of probe names. See [Absence](#absence). |
| `tolerate_unreadable` | No | A list of probe names. See [Unreadable probes](#unreadable-probes). |
| `requires` | No | `evaluator: "<major>.<minor>"`. Set `"1.1"` to `"1.7"`, as [Sensor and evaluator versions](#sensor-and-evaluator-versions) says. |
| `description` | No | What is wrong and why it matters. Shown in findings. |
| `remediation` | No | `text` (the manual fix, shown in findings), and optionally `action` and `args` naming a remediation. |
| `limitations` | No | What the rule cannot see. |
| `standards` | No | A map of framework to control references, such as `cis: ["ubuntu-22.04:5.2.6"]`. A reference should name its benchmark: see [Standards](#standards). Findings turn `cce`, `cis`, `stig`, `nist` and `pcidss` into references, and Host Posture reports results per control in its [Standards view](host-posture.md#standards). At most 16 frameworks, framework keys lowercase slugs of up to 32 characters, at most 32 references per framework, 128 bytes each: see [Limits](#limits-on-the-standards-field). |
| `threat_refs` | No | `cves` (list), `kev` (bool), `links` (list). |
| `tags` | No | Labels for the rule itself, such as `baseline:sshd`. These are not sensor tags: to target sensors, use the record's [scope](../../../7-administration/config-hive/host-posture-rule.md#scope). |
| `tests` | No | Test cases, run at save. See [Tests](#tests). |

Only the fields that evaluation needs travel to the sensor: `apiVersion`, `kind`, `id`, `version`, `platforms`, `requires`, `probes`, `applies_when`, `violation`, `evidence`, `tolerate_unreadable` and `absent_is_pass`. The rest stays in the cloud.

A `config_finding` event carries `title`, `description`, `severity`, `remediation.text`, `standards` and the references made from them. `threat_refs`, `tags`, `limitations` and `remediation.action` are kept with the rule but are not copied into events.

### Standards

`standards` maps a framework to the controls the rule checks. Host Posture groups results by control in its [Standards view](host-posture.md#standards), so a rule only shows up there if it declares them.

```yaml
standards:
  cis: ["ubuntu-22.04:5.2.6", "rhel-9:5.1.12"]
  stig: ["rhel-9:RHEL-09-255045"]
  nist: ["CM-6"]
```

A reference is either **qualified**, `"<benchmark>:<control>"`, or a bare control id.

- `<benchmark>` is a lowercase slug of the product and version, matching `^[a-z0-9][a-z0-9._-]{0,63}$`, without the framework name: `rhel-9`, `ubuntu-22.04`, `windows-server-2022`, `docker`, `kubernetes`, `nginx`.
- LimaCharlie splits a reference at the **first** `:`, and only when the text before it looks like a benchmark slug. Anything else is a bare control id, so a control id that itself contains a colon still works unqualified, as long as the text before its first colon is not a valid benchmark slug. Qualify such an id to be safe: `rhel-9:ab:12` is benchmark `rhel-9`, control `ab:12`.
- A bare id gets the framework's default benchmark. Only two frameworks have one: `nist` is `800-53r5` and `pcidss` is `4.0`. For every other framework the benchmark stays unspecified, and the Standards view lists the control under "Unspecified benchmark".
- Control ids are trimmed. PCI DSS ids are shown as plain numbers: `Req-2.2.4` becomes `2.2.4`.

**Qualify `cis` and `stig` references.** Control numbers repeat across benchmarks: `5.2.1` is a different control in the CIS Linux benchmarks and in the CIS Kubernetes benchmark. Without a benchmark, the Standards view cannot tell them apart and merges unrelated rules under one control. Qualify each reference with the benchmark whose numbering you took it from. If one rule implements the same check in several benchmarks, list one reference per benchmark.

`cce` is a cross-reference registry of configuration identifiers, not a standard. It stays on findings and in events, but the Standards view does not list it.

Any other valid framework key is listed. A rule with `acme-baseline: ["ACME-12"]` gives the Standards view a control `acme-baseline//ACME-12`, shown with its framework as written. LimaCharlie has no catalog for it, so it has no benchmark name, title, link or size, and every host that runs a mapped rule is counted. See [Your own frameworks](host-posture.md#your-own-frameworks).

### Limits on the `standards` field

- Framework keys must be lowercase slugs matching `^[a-z0-9][a-z0-9_-]{0,31}$`: up to 32 characters, no dots and no spaces (`cis`, `stig`, `nist`, `pcidss`, or your own such as `acme-baseline`).
- At most 16 frameworks per rule.
- At most 32 references per framework. A reference, including the benchmark and colon of a qualified one, is at most 128 bytes, so a control id is at most 128 bytes.

The hive refuses a rule that breaks these limits when you save it. A rule that is already enabled with such a key keeps being evaluated, but the Standards view ignores the invalid key.

### Probe names

A probe name is the variable your conditions use.

- It must match `^[a-z_][a-z0-9_]*$`. The hive also accepts uppercase letters, but sensors report a rule with an uppercase probe name `unsupported` on every host.
- It cannot be a CEL reserved word (`in`, `if`, `true`, `null`, `package` and the rest), nor `now`, `instance`, `size`, `string`, or the name of a [helper](#helpers).

## Probes

A probe is one read on the host. A probe spec is a map with exactly one probe type key, plus optional `optional: true`. The hive checks that key, but **not the keys inside it**, except in `code_signature`, `user_registry` and `yara` probes, whose keys it checks in full:

```yaml
probes:
  ps:   { state: linux.sysctl.kernel.yama.ptrace_scope }
  sshd: { file: { path: /etc/ssh/sshd_config } }
```

| Type | Platforms | Reads |
| --- | --- | --- |
| [`state`](#state) | all | A catalog item. |
| [`sysctl`](#sysctl) | Linux | One sysctl. |
| [`registry`](#registry) | Windows | One registry value. |
| [`registry_values`](#registry_values) | Windows | Every value of one registry key. |
| [`file`](#file) | all | File metadata. |
| [`config`](#config) | all | Selected keys of configuration files. |
| [`modules`](#modules) | Linux | Kernel modules and modprobe rules. |
| [`packages`](#packages) | all | Installed packages. On Windows, from sensor 5.4.5. |
| [`certs`](#certs) | all | Certificates in the trust stores. |
| [`code_signature`](#code_signature) | Windows, macOS | Whether files are validly signed, and by whom. Needs `requires.evaluator: "1.2"`. |
| [`user_right`](#user_right) | Windows | The accounts that hold a user right or privilege. Needs `requires.evaluator: "1.5"`. |
| [`user_registry`](#user_registry) | Windows | One registry value in the `HKCU` hive of every logged-on user. Needs `requires.evaluator: "1.6"`. |
| [`yara`](#yara) | all | YARA rules over files, a directory tree or process memory. From sensor 5.4.5. |

!!! warning "Misspelled keys inside a probe"
    A misspelled key inside a probe other than `code_signature`, `user_registry` and `yara` saves without complaint. On the host it is ignored: a `config` probe written with `path:` instead of `paths:`, or `selector:` instead of `selectors:`, reads no file at all, and the rule can **pass** on a host that has the problem. An unknown `format`, or a `discover` entry without `dir` or `file_regex`, saves and then reports `unsupported` on every host. Copy probe specs from this page or from the [examples](host-posture-rule-examples.md), and give every rule a test with a file entry `status: ok` and a found match.

Off its platform, `registry`, `registry_values`, `user_registry`, `user_right`, `code_signature` on Linux and a catalog item of another platform read as `unsupported`, which makes the rule `unsupported`. So do `packages` on Windows and `yara` everywhere on sensors older than 5.4.5. But `sysctl`, `modules` and the `linux.sysctl.*` catalog items read as `unreadable` with `reason: mount_missing` on Windows and macOS, which makes the rule `error`. List each rule's real platforms in `platforms`, so that it is only sent where it can run.

### Status

Every probe result, and every file entry inside a `config` result, has a `status`:

| `status` | Meaning | Value fields |
| --- | --- | --- |
| `ok` | It was read. | Present. |
| `absent` | It does not exist: no such sysctl, file, registry value or key. | None. |
| `unreadable` | It exists, or should, but could not be read: permissions, I/O error, a missing mount, the time budget. | None. Some results add a `reason`. |
| `invalid` | It was read but is not what it must be: a file that does not parse, a refused path, a bad key. | None. Some results add a `reason`, `refusal` or `parse_status`. |
| `unsupported` | The evaluator cannot run this probe on this host. | None. |

Value fields exist only when the status is `ok`. Reading `p.value` on an `absent` probe is an error, and an error never becomes `pass`. Test the status first with the [status helpers](#helpers): `!absent(p) && p.value == "0"`.

Everything read from host content is a **string**: sysctl and registry values, config values, package versions, file modes. Compare numbers with `num(p.value) >= 2`, never `p.value >= 2` or `p.value == 2`.

### `optional`

`optional: true` marks a probe used only by `evidence`. When it cannot run, the rule is still evaluated. `applies_when` and `violation` may not read an optional probe; the hive refuses that.

### `state`

```yaml
lock: { state: linux.lsm.lockdown }
```

Reads one [catalog item](#catalog). Result: `{status, value, source}` when `ok`, and `reason` when an item is `unreadable` and the sensor knows why. `value` is a string. `source` says where it was read (a file path, a registry path or an API name such as `NetUserModalsGet` or `AuditQuerySystemPolicy`). An item the evaluator does not know reads as `unsupported`. The hive checks names under `linux.root.`, `linux.firewall.`, `windows.account.` and `windows.audit.` against the catalog. Check other names yourself. The hive also checks the minimum evaluator version for the two [Linux](#linux) items added in 1.7.

### `sysctl`

```yaml
fwd: { sysctl: net.ipv4.ip_forward }
```

Reads `/proc/sys/<key with dots as slashes>`. Result: `{status, value, source}`, where `value` is the text as read, trimmed.

- The key must start with `kernel.`, `fs.`, `net.`, `user.`, `vm.` or `dev.`. Any other key reads as `invalid` with `reason: prefix_not_allowed`. The hive does not check this.
- A missing key is `absent`.
- When `/proc` is not a mounted procfs, the probe is `unreadable` with `reason: mount_missing`. It is never `absent` in that case, so a container without procfs cannot make a rule pass.

### `registry`

```yaml
nla:
  registry:
    key: 'HKLM\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp'
    value: UserAuthentication
```

Reads one value. Result: `{status, value, source}`.

- `key` must start with `HKLM\` (or `HKEY_LOCAL_MACHINE\`) followed by one of the roots below, compared case-insensitively. Any other key reads as `invalid` with `reason: registry_root`. `HKCU`, `HKU`, `SAM` and `SECURITY` are never roots of `registry`: a per-user value is read with [`user_registry`](#user_registry). The hive does not check this.

| Root below `HKLM\` | Holds | Needs |
| --- | --- | --- |
| `SYSTEM\CurrentControlSet\` | Services and control settings. | 1.0 |
| `SOFTWARE\Policies\` | Group Policy. | 1.0 |
| `SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\` | Group Policy. | 1.0 |
| `SOFTWARE\Microsoft\Windows NT\CurrentVersion\` | Windows version and Winlogon settings. | 1.0 |
| `SOFTWARE\Microsoft\Windows Defender\` | Microsoft Defender settings. | 1.0 |
| `SOFTWARE\Microsoft\PolicyManager\current\device\` | MDM and Intune policy as applied. The Group Policy copy of a setting stays under `SOFTWARE\Policies\`. | 1.5 |
| `SOFTWARE\Microsoft\WcmSvc\wifinetworkmanager\config\` | Wi-Fi manager settings. | 1.5 |
| `SOFTWARE\Microsoft\Cryptography\Wintrust\Config\` and `SOFTWARE\Wow6432Node\Microsoft\Cryptography\Wintrust\Config\` | WinVerifyTrust settings. | 1.5 |
| `SOFTWARE\Microsoft\.NETFramework\` and `SOFTWARE\Wow6432Node\Microsoft\.NETFramework\` | .NET Framework settings. | 1.5 |

- A key under a root marked 1.5 needs `requires.evaluator: "1.5"` in every probe that reads a key (`registry`, `registry_values` and the `registry` source of `code_signature`). The hive refuses a lower version, and an older sensor then reports the rule `unsupported` instead of `error`.
- Encodings: a DWORD or QWORD is decimal text (`"1"`), a string is as stored and not expanded, a multi-string is its strings joined with `\n`, anything else is lowercase hex. Data over 64 KiB, or that does not fit its type, is `invalid`.
- A missing value or key is `absent`. A key that exists but cannot be opened is `unreadable`.
- Use single quotes around `key` in YAML so backslashes stay literal.

### `registry_values`

```yaml
asr:
  registry_values:
    key: 'HKLM\SOFTWARE\Policies\Microsoft\Windows Defender\Windows Defender Exploit Guard\ASR\Rules'
```

Reads every value of one key, for lists whose entries are value names (Defender exclusions, ASR rules). Needs `requires.evaluator: "1.1"` (`"1.5"` for a key under a root 1.5 added). Same key rules as `registry`.

Result: `{status, source, truncated, values: [{name, value}]}`. At most 1,024 values. A value whose data is over 64 KiB or does not fit its type has no `value` field, so test it with `has(v.value)`. More than 1,024 values, or a value over 64 KiB, sets `truncated`, so the rule cannot pass on that host. A missing key is `absent`. A key or value name that is not ASCII is `invalid` with `reason: registry_name`.

### `file`

```yaml
tab: { file: { path: /etc/crontab } }
```

Reads metadata, never content. Result when `ok`:

| Field | Type | Notes |
| --- | --- | --- |
| `type` | string | `regular`, `directory`, `symlink` or `other`. A final symlink is not followed. |
| `size` | int | Bytes. |
| `mode` | string | Four octal digits, such as `"0644"`. Not on Windows. |
| `uid`, `gid` | int | Not on Windows. |
| `mtime` | timestamp | Modification time. Use with `days_until()`. |

A missing file, or a missing parent directory, is `absent`.

Since `mode` is text, test permission bits with a regular expression on its digits. `tab.mode.matches("[2367].$|[2367]$")` is true when the group or others digit has the write bit.

### `config`

```yaml
sshd:
  config:
    format: sshd
    paths: [/etc/ssh/sshd_config]
    discover:
      - { dir: /etc/ssh/sshd_config.d, file_regex: '\.conf$', max: 16 }
    vars:
      ver: ["8.2", "8.3"]
    selectors: [PermitRootLogin]
```

Parses configuration files and returns only the keys you select.

| Field | Rules |
| --- | --- |
| `format` | `sshd`, `ini`, `json`, `yaml`, `nginx` or `raw`. |
| `paths` | Absolute paths. `*` and `?` match within one path segment, case-sensitively. No `**`, braces or character classes. `${name}` expands from `vars`. |
| `discover` | Up to 8 entries `{dir, file_regex, depth, max}`. `dir` and `file_regex` are required. `file_regex` matches the path relative to `dir`. `depth` is 1 to 3 (default 1). `max` is 1 to 256 (default 32). Each entry visits at most 64 directories. More matching files than `max`, or more than 64 directories, marks the probe `truncated`, so set `max` above the number of files a real host has. |
| `vars` | A map of name to list of strings, expanded as a cross product in `paths`. |
| `selectors` | The keys to report. Their syntax depends on the format, below. |

**On the host, a `config` probe reads at most 32 files** (literal paths, glob matches and discovered files together, in that order). Further files are dropped and the probe is marked `truncated`, which turns a would-be `pass` into an `error`. The hive accepts up to 256 expanded paths and `max` up to 256, but only 32 files are read.

Selectors by format:

| Format | Selector | Match context |
| --- | --- | --- |
| `sshd` | A keyword, matched case-insensitively. Every occurrence is reported. | `context`: the enclosing `Match` line as written, such as `"Match User backup"`. No `context` field outside a `Match` block. |
| `ini` | A key name, matched case-sensitively. Lines starting with `;` or `#` are comments. A comment after a value is part of the value (`On ; note` reads as `"On ; note"`). Values are trimmed, and double quotes around them removed. | `context`: the section header, such as `"[PHP]"`. No `context` for keys before any section. |
| `json`, `yaml` | A dotted path with `[n]` indexes, such as `authentication.anonymous.enabled` or `spec.containers[0].command`. `*` is allowed in a non-final segment. A path that ends at a list of scalars gives one match per element, each with its resolved `key` (`hosts[1]`). YAML scalars are kept as written: `yes` reads as `"yes"`, `null` as `"null"`. | For YAML, no `context` in the first document of a stream, then `context: "document 1"` for the second, `"document 2"` for the third, and so on. |
| `nginx` | A dotted directive path (`http.server.listen`), or a bare directive name (`autoindex`) that matches at any depth. | `blocks`: the enclosing blocks, outermost first, each `{name, args}`. For a `server` block, `args` is its `server_name`. A file named `nginx.conf`, in any directory, is read at the top level, and so are files directly in `/etc/nginx/modules-enabled` and `/usr/share/nginx/modules`. Files directly in `/etc/nginx/conf.d`, `sites-enabled`, `sites-available`, `http.d` and `vhosts.d` (and the Homebrew and `/usr/local` equivalents) are placed inside `http`, as nginx includes them, and files in `/etc/nginx/default.d` inside `http` and `server "_"`. A file anywhere else (`/etc/nginx/snippets/`, a subdirectory of `conf.d`) has `context: "unplaced"` and `blocks` relative to the file. |
| `raw` | `content`: the whole file as one match, value cut at 4 KB. A file over 4 KB is therefore `truncated`, and a `raw` rule cannot pass over it. | None. |

`include` and `Include` lines are reported as ordinary keys and never followed. Use `discover` or globs to read included files.

Result:

```yaml
status: ok
truncated: false
discovered:                      # one entry per discover entry; globs add none
  - { dir: /etc/ssh/sshd_config.d, status: ok, count: 1 }
files:
  - path: /etc/ssh/sshd_config
    status: ok
    parse_status: ok
    matches:
      - { selector: MaxAuthTries, found: false, line: 0 }
  - path: /etc/ssh/sshd_config.d/50-hardening.conf
    status: ok
    parse_status: ok
    matches:
      - { selector: MaxAuthTries, found: true, key: MaxAuthTries, value: "3", kind: scalar, line: 1, value_truncated: false }
```

- **Probe status.** `ok` when every path was tried and every discovery directory listed, whatever each file's own status. A host without the software gives `ok` with every file `absent`. A discovery directory or glob directory that exists but cannot be listed makes the whole probe `unreadable`.
- **`discovered`.** `status` is `ok`, `absent` (the directory does not exist, which contributes no files) or `unreadable`. `count` is the number of files selected.
- **File entries.** `absent`: the file or a parent directory does not exist. `unreadable`: permission or I/O error, or `reason: mount_missing`. `invalid` with a `refusal` (`symlink`, `directory`, `not_regular`, `too_large`, `path_not_canonical`, `prefix_not_allowed`) or a `parse_status` (`syntax_error`, `too_deep`, `binary`, `invalid_encoding`). An entry that is not `ok` has no `matches` field, so reading it is an error.
- **Matches.** One per selector occurrence. A selector with no occurrence gives one match with `found: false` and `line: 0`, and no other fields. A found match has `key`, `kind` (`scalar`, `mapping`, `sequence` or `alias`), `line`, `value_truncated`, `value` (only for a scalar; JSON `true` reads as `"true"`), and `context` or `blocks` where the table above says so.
- **Symlinks.** A symlinked file is read when its target stays inside the first two components of the declared path (for `/etc/nginx/sites-enabled/x`, inside `/etc/nginx`). Otherwise the entry is `invalid` with `refusal: symlink`. Directory symlinks are not walked by `discover` or by globs. A `discover` `dir` that is itself a symlink is followed.
- **Caps.** Files up to 10 MB (else `refusal: too_large`). Values cut at 4 KB with `value_truncated: true`. At most 1,024 matches per file. JSON and YAML at most 64 levels deep and 65,536 nodes per selector step. A cut value or a full match budget marks the probe `truncated`.
- **Order.** Files follow `paths` in the order written (the matches of a glob sorted by name), then the files of each `discover` entry, sorted. A file found twice is read once. Do not rely on order to decide which file wins: compare `f.path`.

### `modules`

```yaml
mods: { modules: {} }
```

Linux only. Result when `ok`:

| Field | Type | Contents |
| --- | --- | --- |
| `loaded` | list(string) | Modules in `/proc/modules`. |
| `available` | list(string) | Modules installed for the running kernel (from `modules.dep`), with `-` normalized to `_`. |
| `builtin` | list(string) | Modules compiled into the kernel (from `modules.builtin`). |
| `rules` | list | The modprobe rules of every modprobe.d directory, in the order modprobe reads them: `{module, kind: "blacklist" or "install", source, line}`, plus `command` on `install` rules. |
| `truncated` | bool | A cap was hit. |

Read the lists with the helpers `loaded()`, `blacklisted()` and `blocked()` rather than by hand. They treat `-` and `_` alike and handle built-in modules. A missing `modules.dep` or `modules.builtin` (a kernel whose package was removed) makes the probe `unreadable` with `reason: modules_dep`. Caps: 4,096 loaded modules and 1,024 rules.

**On the host, a modprobe.d file the sensor cannot read is skipped**, and the probe stays `ok`. A rule that passes only when it finds a blocking `install` line can therefore fail a host whose block is in an unreadable file. Say so in the rule's `limitations`.

### `packages`

```yaml
pkg: { packages: { name_regex: '^google-chrome-(stable|beta)$' } }
```

Lists installed packages whose name matches `name_regex`. Result: `{status, truncated, packages: [{name, version, scheme, source}]}`.

- **Linux:** dpkg and RPM (`scheme` `dpkg` or `rpm`), and snap (`scheme: generic`). `source` is `dpkg`, `rpm` or `snap`. RPM is read by running `rpm -qa` from the sensor. A database that exists but cannot be read makes the probe `unreadable`, with a reason such as `dpkg`, `snap` or `rpm_timeout`. A host with Flatpak applications installed reads as `unreadable` with `reason: flatpak_reader_not_implemented`.
- **macOS:** applications and Homebrew (`source` `app` or `homebrew`), with `scheme: generic`.
- **Windows** (sensor 5.4.5 and later): the installed-programs list that Windows' "Installed apps" shows, with `source: uninstall` and `scheme: generic`. Details below. On sensors older than 5.4.5 the probe reads as `unsupported` with `reason: no_provider`, so a Windows rule with a required `packages` probe is `unsupported` there.
- A host with none of the known package managers (Alpine, Arch) reads as `unsupported`, never as an empty list.
- `ok` with `packages: []` means every package database was read and nothing matched. That is evidence, not absence.
- At most 4,096 matching packages.

Distributions backport security fixes without changing the upstream version number. Compare versions only for packages whose version follows upstream (a vendor's own repository), and leave distribution packages to vulnerability management.

#### Windows programs

On Windows, a package is a program registered under `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall` or, for 32-bit programs on 64-bit Windows, under `HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall`:

- A subkey is listed when it has a `DisplayName` string and its `SystemComponent` value is not the DWORD 1. Programs that Windows hides from "Installed apps" are not listed.
- `name` is `DisplayName` and `version` is `DisplayVersion`, both trimmed. `version` is `""` when the program registers none, or registers it as something other than a string.
- A program registered with the same name and version in both views is listed once.
- MSI and winget installs register in these keys and are listed. **Not listed:** programs installed for one user only (such as Chrome installed without administrator rights into a user's profile), Microsoft Store apps, and Windows updates (KBs).
- A key or subkey that cannot be read makes the probe `unreadable` with `reason: uninstall`. A program uninstalled while the list is read is skipped.
- More than 16,384 subkeys in one key marks the probe `truncated`.

```yaml
status: ok
truncated: false
packages:
  - { name: Google Chrome, version: "131.0.6778.86", scheme: generic, source: uninstall }
```

Windows versions follow no common scheme. Compare them with `generic`, and only after checking that the version is dotted numbers: `version_cmp` is an error on an empty version, or on one with a space such as `"1.2 (x64)"`, and that error makes the rule `error` on the host. Guard each comparison with the version's shape, and decide what an unparsable version means for your rule:

```yaml
violation: >
  pkg.packages.filter(p, !p.version.matches("^[0-9]+(\\.[0-9]+)*$") ||
    version_cmp(p.version, "131.0.6778.85", "generic") < 0).map(p, p.name)
```

This reports a program whose version cannot be compared, rather than letting it pass. [A minimum program version on Windows](host-posture-rule-examples.md#a-minimum-program-version-on-windows) is the complete rule.

### `certs`

```yaml
roots: { certs: {} }               # every store
ca:    { certs: { store: ROOT } }  # stores whose name contains "ROOT", case-insensitive
```

Result: `{status, truncated, certificates: [...]}`, each certificate:

| Field | Type | Notes |
| --- | --- | --- |
| `store` | string | A file path on Linux, such as `/etc/ssl/certs/ca-certificates.crt`. `LocalMachine\ROOT`, `LocalMachine\Disallowed` and others on Windows. `SystemRoots`, `TrustSettings.Admin` and others on macOS. |
| `sha256`, `sha1` | string | Lowercase hex of the stored bytes. Always present. |
| `trusted` | bool | Computed by the evaluator: in a trust store and in no distrust store. Use this rather than testing store names. |
| `parse_error` | bool | The bytes did not parse. All fields below are then missing. |
| `subject`, `issuer` | string | Such as `"C=US, O=Example, CN=Example Root"`. Match certificates by `sha256`, not by subject text. |
| `serial` | string | Lowercase hex. |
| `not_before`, `not_after` | timestamp | Use with `days_until()`. |
| `is_ca`, `is_self_signed` | bool | `is_self_signed` means the subject equals the issuer; the signature is not checked. |
| `key_algorithm`, `signature_algorithm`, `crypto_algorithm`, `pq_status` | string | Evaluator 1.4. Always present on a certificate that parsed. `key_algorithm` is `RSA`, `ECDSA`, `DSA`, `Ed25519`, `ML-DSA` and so on (the dotted OID when unknown). `signature_algorithm` is such as `SHA256-RSA`. `crypto_algorithm` is the key's normalized name, such as `RSA-2048`, `ECDSA-P256` or `unknown`. `pq_status` is `legacy`, `classical`, `hybrid`, `pq` or `unknown`; a self-signed certificate is judged by its key alone. |
| `key_size`, `key_curve` | int, string | Evaluator 1.4. `key_size` is in bits and `key_curve` is for EC keys only (`P-256`). Each is missing where the key has none, so test them with `has()`. |

A store that cannot be read makes the probe `unreadable` (`reason: store_unreadable`). A certificate with `parse_error: true` makes the probe unreadable for the [decision](#how-a-result-is-decided), so a rule never passes over a certificate it could not parse. A host with no known store reads as `unsupported`. At most 4,096 certificates and 16 MB.

### `user_right`

```yaml
net:   { user_right: SeNetworkLogonRight }   # "Access this computer from the network"
debug: { user_right: SeDebugPrivilege }
```

Windows only, and needs `requires.evaluator: "1.5"`. Reads the accounts that hold a user right or privilege, from the local Local Security Authority (LSA) policy. On a domain member that includes what Group Policy assigned. The argument is the name of a right or privilege constant, matching `^Se[A-Za-z]+(Privilege|Right)$`. The hive refuses anything else.

Result: `{status, source, accounts, truncated}`.

| Field | Type | Notes |
| --- | --- | --- |
| `accounts` | list(string) | The holders as SID strings (`S-1-5-32-544`), sorted as text in byte order, without duplicates. No account name is looked up: a lookup against a domain can hang, and benchmarks name accounts by SID. |
| `truncated` | bool | At most 1,024 accounts are listed. More sets `truncated: true`, which can prove that an account holds the right but never that none does. |
| `source` | string | `LSA:<right>`. |

Well-known SIDs benchmarks use: `S-1-5-32-544` Administrators, `S-1-5-32-555` Remote Desktop Users, `S-1-5-32-546` Guests, `S-1-1-0` Everyone, `S-1-5-113` Local account.

| Case | Result |
| --- | --- |
| Some accounts hold the right. | `ok`, `accounts` lists them. |
| No account holds it. | `ok` with `accounts: []`. An empty list from a complete read is evidence, not absence. |
| LSA does not know the name. | `invalid`, `reason: unknown_right`. |
| The policy cannot be read. | `unreadable`, with a `reason`. |
| Not Windows. | `unsupported`. |

The probe is never `absent`, so it needs no [`absent_is_pass`](#absence). A test mock lists SIDs only, sorted and distinct, at most 1,024.

```yaml
# only Administrators and Remote Desktop Users may log on over the network
violation: '!net.accounts.all(s, s in ["S-1-5-32-544", "S-1-5-32-555"])'
evidence:
  others: 'net.accounts.filter(s, !(s in ["S-1-5-32-544", "S-1-5-32-555"]))'
```

### `user_registry`

```yaml
ss: { user_registry: { key: 'HKCU\Software\Policies\Microsoft\Windows\Control Panel\Desktop', value: ScreenSaverIsSecure } }
```

Windows only, and needs `requires.evaluator: "1.6"`. Reads one registry value in the `HKCU` hive of every user whose profile is loaded on the host, for the "User Configuration" settings of benchmarks (screen saver lock, attachment zone information, lock-screen notifications, and the like), which `registry` cannot reach because `HKLM` is the only hive it reads.

**Which users.** A user's hive is loaded while the user is logged on, and also while a process or a service runs as that user. The probe reads those users, local, domain and Microsoft Entra ID accounts alike. It does not read a user who is logged off: it never loads or parses the profile file of a user who is not loaded, so a user's settings are checked only while that user is on the host. A roaming or FSLogix profile is read only while it is loaded. The built-in service accounts (`SYSTEM`, `LOCAL SERVICE`, `NETWORK SERVICE`) and the default profile are not users and are never read.

**Key and value.** `key` must start with `HKCU\` (`HKEY_CURRENT_USER\` also works), matched without case, followed by one of these roots, also matched without case:

| Root below `HKCU\` | Holds |
| --- | --- |
| `Software\Policies\` | Group Policy, user configuration. |
| `Software\Microsoft\Windows\CurrentVersion\Policies\` | Group Policy, user configuration. |

Any other key is `invalid`, with `reason: registry_root` on the host, and the hive refuses it when you save the rule. `value` follows the [`registry`](#registry) rules, and so do the encodings (a DWORD is decimal text, a string is as stored, a multi-string is joined with `\n`, anything else is lowercase hex). Use single quotes around `key` so backslashes stay literal.

**Result:** `{status, source, users, truncated}`.

| Field | Type | Notes |
| --- | --- | --- |
| `status` | string | `ok` when at least one user's hive is loaded. `absent` when none is. `unreadable` when the list of loaded users cannot be read. `unsupported` off Windows. |
| `source` | string | `HKU\*\<key>\<value>`. |
| `users` | list | One entry per loaded user, sorted by `sid` in byte order, without duplicates. Present when `status` is `ok`. |
| `truncated` | bool | At most 1,024 users are listed, the first 1,024 in `sid` order. More sets `truncated: true`, which can prove that a user violates the rule but never that none does. |

Each entry of `users` has:

| Field | Type | Notes |
| --- | --- | --- |
| `sid` | string | The user's SID (`S-1-5-21-...`, or `S-1-12-1-...` for an Entra ID account). No name is looked up. |
| `status` | string | `ok`, `absent` (the value or its key does not exist for this user) or `unreadable` (any other failure). An entry is never `invalid`. |
| `value` | string | Only when `status` is `ok`. |
| `source` | string | `HKU\<sid>\<key>\<value>`. |
| `reason` | string | Why the entry is `unreadable`, when the sensor knows: `invalid_data`, `too_large`, `access_denied` or `win32_<code>`. |

A user who logs off between the list and the read is skipped, not reported.

Two cases that [`registry`](#registry) reports as `invalid` are `unreadable` here, because an entry is only ever `ok`, `absent` or `unreadable`: a value whose data does not fit its registry type (`reason: invalid_data`) and a value over 64 KiB (`reason: too_large`). Like any other unreadable entry, either one can support a violation on another user but never a `pass`.

**A host where nobody is logged on.** With no loaded user hive the probe is `absent`: there is no user to check, which is "unknown", not "compliant". Write `applies_when: '!absent(ss)'`, so that such a host is `not_applicable` by [absence](#absence). That closes no finding: a finding opened while a user was on the host stays open until a later scan proves it gone, and an empty server does not close it. Do not list the probe in `absent_is_pass`. A rule without `applies_when` reads `ss.users` on an `absent` probe, which is an error, so the host reports `error`.

**Readable.** The probe counts as readable for the [decision](#how-a-result-is-decided) only when its status is `ok` or `absent` **and every user entry is `ok` or `absent`**. A user whose value could not be read can therefore prove a violation on another user, since a hit is a hit, but never a `pass`.

```yaml
# CIS: password protect the screen saver, for every logged-on user
requires: { evaluator: "1.6" }
probes:
  ss: { user_registry: { key: 'HKCU\Software\Policies\Microsoft\Windows\Control Panel\Desktop', value: ScreenSaverIsSecure } }
applies_when: '!absent(ss)'
violation: 'ss.users.filter(u, absent(u) || (ok(u) && u.value != "1")).map(u, u.sid)'
```

The rule lists the SID of every user without the policy set to `"1"`, as its [instances](#instances). A user whose value is `unreadable` is not listed, and makes a `pass` an `error`. Test it with mocks: users sorted by `sid` and without duplicates, at most 1,024, an entry `status` of `ok`, `absent` or `unreadable`, an `ok` entry with a string `value`, and an `absent` probe without `users`.

Values whose name contains `Password`, `Secret`, `Credential` or `Key` under both roots are on the [deny list](#the-deny-list).

### `code_signature`

```yaml
dlls:  { code_signature: { registry: { key: 'HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Windows', value: AppInit_DLLs, format: list } } }
agent: { code_signature: { path: /Library/Acme/agent/acmed } }
```

Checks whether files are validly signed, and by whom. Windows and macOS only: on Linux the probe reads as `unsupported`. Needs `requires.evaluator: "1.2"`. The probe takes exactly one of:

- **`path`**: one file. An empty path is refused at save.
- **`registry: {key, value, format}`** (Windows): reads one registry value, under the same key rules and [deny list](#the-deny-list) as the [`registry`](#registry) probe, and checks every file it names. That lets a rule judge whatever a load point points at today. `format` says how the value names its files:

| `format` | The value is | Such as |
| --- | --- | --- |
| `path` (default) | One path. | A service's `ServiceDll`. |
| `list` | Paths separated by commas or white space. | `AppInit_DLLs`, Winlogon's `Userinit`. |
| `multi_sz` | One path per string of a multi-string. | LSA `Notification Packages`. |
| `command` | A command line, whose program is the file. The program is found the way Windows finds it, quoted or not. | A service's `ImagePath`, Winlogon's `Shell`. |

The hive refuses a probe with both or neither of `path` and `registry`, an unknown key, an unknown `format`, or a `key` outside the [allowed roots](#registry). A `key` under a root 1.5 added needs `requires.evaluator: "1.5"` instead of `"1.2"`. Each entry is unquoted and trimmed, and empty entries are dropped. On Windows, an entry may be a bare file name, looked up in `System32` and then the Windows directory (with `.dll` added to a `path`, `list` or `multi_sz` entry without an extension, and `.exe` to a `command`). It may use `%SystemRoot%`, `%windir%`, `%SystemDrive%`, `%ProgramData%`, `%ProgramFiles%`, `%ProgramFiles(x86)%`, `%ProgramW6432%`, `%CommonProgramFiles%` and `%CommonProgramFiles(x86)%`. Any other variable makes the entry `unresolved`. A network (UNC) path is never opened.

Result: `{status, source, targets: [...]}`, plus `truncated: true` and `deny_listed: true` when they apply. A `registry` probe whose value does not exist is `absent`, and a value that cannot be read is `unreadable` or `invalid` as for `registry`. A `path` probe is never `absent` as a whole: its one target is. Every target has **every one** of these fields:

| Field | Type | Notes |
| --- | --- | --- |
| `status` | string | `ok` (a signature was looked for), `absent` (no such file) or `unreadable` (no answer). |
| `entry` | string | The entry as the value spelled it, after unquoting. |
| `path` | string | The file checked, with variables expanded. `""` for an `unresolved` entry. |
| `state` | string | See below. |
| `reason` | string | Why there is no answer. `""` for every other state. |
| `subject`, `issuer` | string | The signing certificate's names. `""` unless a signature is present. On macOS, `subject` is the signing Team ID when there is one. |
| `chain` | list(string) | The SHA-256 of each certificate of the chain the platform validated, lowercase hex, signing certificate first. `[]` unless a signature is present, and always `[]` on macOS. |
| `platform_binary` | bool | macOS: signed by Apple as part of the operating system. `false` otherwise. |

| `state` | `status` | Meaning |
| --- | --- | --- |
| `valid` | `ok` | A signature is present, matches the file and chains to a trusted authority. |
| `invalid` | `ok` | A signature is present and does not match the file. |
| `untrusted` | `ok` | A signature is present and matches, but chains to no trusted authority. On macOS also: a signature Apple did not issue. |
| `expired` | `ok` | A signature is present and its certificate has expired. |
| `unsigned` | `ok` | There is no signature. |
| `missing` | `absent` | No such file. |
| `unresolved` | `unreadable` | The entry cannot be turned into a local file. `reason`: `unknown_variable`, `remote_path`, `command_line` (a quote left in a path: the value is a command line, so use `format: command`), `relative_path` or `alternate_stream`. |
| `unknown` | `unreadable` | The check could not be made. `reason`: `verification_failed` (including a file that cannot be parsed) or `budget_exceeded`. |

- **Readable** means every target is `ok` or `absent`. A target with no answer makes the whole probe unreadable for the [decision](#how-a-result-is-decided): the rule cannot `pass` over it.
- **Absent items** are a missing file and an absent registry value. A rule that passes because of one declares the probe in [`absent_is_pass`](#absence).
- **On Windows, `subject` is not an identity.** Windows' own files carry many different signing certificates, and a catalog-signed file reports the catalog's signer. To require "signed by a given vendor", pin the issuing authority's certificate in `chain`: `t.chain.exists(c, c in ["<sha256 of the issuing CA>"])`. On macOS, compare `subject` with the vendor's Team ID.
- Verification never uses the network.
- At most 32 entries per probe: more marks the probe `truncated`. At most 128 files are checked per scan, and checking stops 120 seconds after the scan began. A file past either limit is `unknown` with `reason: budget_exceeded`.

A rule that judges the files of a load point:

```yaml
violation: '!absent(dlls) && dlls.targets.exists(t, t.state in ["unsigned", "invalid", "untrusted", "expired"])'
absent_is_pass: [dlls]   # no value: nothing is loaded
```

### `yara`

```yaml
bin:
  yara:
    targets:                     # exactly one of paths, crawl or processes
      paths: [/usr/sbin/nginx, /usr/local/nginx/sbin/nginx]
    version_string:              # optional: rules generated from version ranges
      - rule: nginx_below_minimum
        prefix: "nginx/"
        vulnerable_below: { "1.26": "1.26.3", "1.27": "1.27.4" }
    rules: |                     # optional: YARA source
      rule nginx_present { strings: $v = "nginx/" condition: $v }
```

Runs YARA rules over files, a directory tree or the memory of processes, to find what no package manager knows about: the version of a binary built from source, a web shell, any byte pattern. Sensor 5.4.5 and later run it. Older sensors read the probe as `unsupported`, which makes the rule `unsupported`. Set `requires.evaluator: "1.3"` so that those sensors give the reason `evaluator_version`.

The hive checks every key of a `yara` probe, and checks that its rules compile (below).

#### Targets

| Target | Fields | Scans |
| --- | --- | --- |
| `paths` | A list of 1 to 8 file paths. | Each file. |
| `crawl` | `dir` (required), `file_pattern` (required), `depth` (0 to 16, default 12), `max_files` (1 to 5,000, default 1,000). | Every regular file under `dir`, down to `depth` levels of subdirectories, whose name matches `file_pattern`. A subdirectory below `depth`, or more matching files than `max_files`, makes the crawl `truncated`, so set both above what a real host has. |
| `processes` | `path_pattern` (required). | The memory of every running process whose executable path matches `path_pattern`. |

- `file_pattern` matches the file's name only, and `path_pattern` the whole executable path. Both are globs with `?`, `*`, `[...]` and `[!...]`. In `path_pattern`, `*` also matches path separators, so `*/nginx` matches any executable named `nginx`.
- A `crawl` `dir` must be under `/var/www`, `/srv/www`, `/usr/share/nginx`, `/opt`, `/srv`, `/tmp` or `/var/tmp`, or on Windows under `C:\inetpub`. The hive refuses any other directory, checked for every platform the rule names. One crawl per rule.
- A process scan never reads the sensor's own memory. A process without an executable path (kernel and minimal system processes on Windows and macOS) cannot match. A process that exits during the scan is left out.

#### Limits of process scans

- **Linux needs `CAP_SYS_PTRACE`.** Reading another process's memory is a ptrace access. A sensor in a default Docker container or Kubernetes pod does not hold the capability, so it cannot read other processes: every matched process lands in `failed`, and a rule that needs a clean scan reports `error`. Grant it with `--cap-add SYS_PTRACE`, or `securityContext.capabilities.add: ["SYS_PTRACE"]`.
- **Windows protected processes** cannot be read. They land in `failed`, so a process scan that matches them, such as one of the System32 processes, reports `unreadable:<probe>`.
- **macOS hardened-runtime and platform processes** cannot be read either, and are reported the same way.
- **macOS skips the dyld shared cache**, the system libraries every process maps, except the pages the process modified. A pattern found only in an unmodified Apple system library does not match.
- **Scope `path_pattern` narrowly.** A scan of every process on a busy host can use up the evaluator's 60 s CPU limit, and the rules it did not reach report `error` with the reason `evaluator_timeout`.

#### Rules

`rules` is YARA source, and `version_string` generates more rules from version ranges. Together, at most 32 rules and 64 KB of source per probe. Each probe compiles on its own, so rule names need only be unique within the probe. The sensor compiles them with libyara 4.2.3, with:

- `include` disabled.
- `import` limited to the `pe`, `elf`, `math` and `hash` modules.
- `global` and `private` rules refused.
- These externals defined, set for each scanned file: `filename`, `filepath`, `extension` (with its leading dot), `owner` (the owning user on Linux and macOS, empty on Windows), and `filetype` and `md5`, which are always empty. A rule may not be named after an external.

The hive refuses a probe whose rules would not compile on the sensor, with the line and the reason: a syntax error, an undefined string or identifier, an `include`, a module outside the four, a `global` or `private` rule, a regular expression past libyara's limits, or a string over 8,190 bytes. On a host, a probe that does not compile anyway makes every evaluation of the rule `error` with the reason `yara_compile`.

#### `version_string`

A YARA match only says which rule fired. `version_string` turns a version range into a rule, so that a match means "a vulnerable version is embedded here". Each entry:

| Field | Rules |
| --- | --- |
| `rule` | The generated rule's name, for `yara_hit` and `yara_paths`. |
| `prefix` | The text just before the version in the binary, such as `nginx/`. |
| `vulnerable_below` | A map of release branch to the first fixed version on it, such as `{"1.26": "1.26.3", "1.27": "1.27.4"}`. At most 32 branches. |
| `unsupported_below` | Optional. A floor: versions below it are not matched at all, for products whose older lines predate the bug. It must not exceed the oldest branch. |

The generated rule matches `prefix` followed by a version that is:

- on a branch that is a key, and below that branch's fixed version;
- older than the oldest key (a branch that never received the fix);
- between two keys (a branch with no fixed release in the map).

A version newer than the newest key is not matched. This is the same rule as [`fixed_in_branch`](#helpers). The version must be followed by a non-digit, so `1.30.5` is not matched inside `1.30.50`. Branch keys are compared as numbers component by component, so `1.3` and `1.30` are different branches. A version has at most 8 components. A product that replaces the prefix (OpenResty writes `openresty/` where nginx writes `nginx/`) needs an entry of its own for each prefix.

#### Result

```yaml
# paths
status: ok
truncated: false
targets:
  - { path: /usr/sbin/nginx, status: absent }
  - { path: /usr/local/nginx/sbin/nginx, status: ok }
matches:
  - { rule: nginx_below_minimum, path: /usr/local/nginx/sbin/nginx }
---
# crawl
status: ok
truncated: false
root: { status: ok }
scanned: 412
failed: []
skipped: []
refused: []
matches:
  - { rule: php_eval_request, path: /var/www/html/uploads/thumb.php }
---
# processes
status: ok
truncated: false
scanned: 3
failed: []
matches:
  - { rule: miner_config, path: /tmp/.x/kworker, pid: 4182 }   # path is the process's executable
```

- **`paths` targets.** One per declared path, `ok` when it was scanned. A missing file is `absent`. A target is `unreadable` when it is not a regular file (`reason: not_regular`), is over 64 MB (`too_large`), is a symlink to nothing (`dangling_symlink`), its scan timed out after 60 seconds (`timeout`), its scan failed (`scan_error`) or the scan's time ran out (`budget`), and with no `reason` when it cannot be opened. A symlink that leaves the root is `invalid` with `refusal: symlink`. A path the sensor never scans is `invalid` with `refusal: path`, whether it is written that way or reached through links: a process's `root`, `cwd` or `fd` entry under `/proc`, and on Windows a `\\?\`, `\\.\` or UNC path, an alternate data stream or an 8.3 short name such as `C:\PROGRA~1\x.exe`.
- **`crawl`.** `root.status` is `ok`, `absent` (no such directory), `unreadable`, or `invalid` with a `refusal`: `crawl_root` when `dir`, once its symbolic links are resolved, is not under one of the allowed directories (a `/var/www` that is a link to `/data/www`), `not_directory`, `symlink` when it is a link that leaves the filesystem the sensor reads, or `file_pattern` when the pattern is not a valid glob. A crawl whose root is `invalid` scans nothing. `scanned` counts the files scanned. A subdirectory that cannot be listed, or a file that cannot be scanned (10 seconds at most per file), is listed in `failed`. A symlink whose target is outside `dir` is listed in `skipped`: a web server would follow it, so the crawl cannot vouch for it. A file that turned into a link or a special file between listing and opening is listed in `refused`. Links inside `dir` are followed, and each file and directory is visited once.
- **`processes`.** A process that could not be read is listed in `failed` as `{pid, path}`. On Linux, a process whose executable path the sensor cannot read is listed there too, with an empty `path`, whether or not it would have matched `path_pattern`. "No process matched" and "every matched process was clean" both give an empty `matches`, so use another probe, such as `packages` or `file`, in `applies_when` to tell whether the software is there.
- **Truncation.** A crawl that stops early is `truncated`, with `cap` naming why: `max_files` (more matching files than `max_files`), `depth` (a directory below `depth`), `budget` (out of time) or `directory_entries` (a directory of more than 20,000 entries). A crawl may use at most half of the scan's remaining time, and so may a process scan, which allows 60 seconds per process.
- **Readable** means every `paths` target is `ok` or `absent`, the crawl root is `ok` or `absent`, and `failed`, `skipped` and `refused` are empty. Anything else makes the probe unreadable for the [decision](#how-a-result-is-decided): a negative over it is `error`, never `pass`, while a match found elsewhere is still a `fail`.
- **Absent items** are a `paths` target that does not exist and a crawl root that does not exist. A rule that passes because of one declares the probe in [`absent_is_pass`](#absence).
- **What leaves the host:** rule names, paths and process ids. Never the matched bytes.

Read a result with the [helpers](#helpers) `yara_hit(probe, "rule")` and `yara_paths(probe, "rule")`. The rule name must be a string literal naming a rule of a `yara` probe of the rule, declared in its `rules` or `version_string`. The hive refuses any other name.

### Catalog

Items for the `state` probe. Values are strings.

#### Linux

| Item | Value |
| --- | --- |
| `linux.sysctl.kernel.unprivileged_userns_clone`, `linux.sysctl.user.max_user_namespaces`, `linux.sysctl.kernel.yama.ptrace_scope`, `linux.sysctl.kernel.unprivileged_bpf_disabled`, `linux.sysctl.kernel.io_uring_disabled`, `linux.sysctl.fs.protected_hardlinks`, `linux.sysctl.fs.protected_symlinks`, `linux.sysctl.kernel.kptr_restrict`, `linux.sysctl.kernel.dmesg_restrict`, `linux.sysctl.kernel.modules_disabled`, `linux.sysctl.kernel.kexec_load_disabled`, `linux.sysctl.kernel.perf_event_paranoid`, `linux.sysctl.kernel.randomize_va_space` | The sysctl as read. The `sysctl` probe reads the same keys and any other allowed one. |
| `linux.kernel.cmdline`, `linux.kernel.release` | The text of `/proc/cmdline` and the kernel release. |
| `linux.lsm.list`, `linux.lsm.lockdown` | The active LSMs, and the lockdown file, where the active mode is in brackets: `"none [integrity] confidentiality"`. |
| `linux.selinux.enforce`, `linux.apparmor.enabled` | `"1"` or `"0"`, `"Y"` or `"N"` as the kernel writes them. |
| `linux.apparmor.profiles_enforce`, `linux.apparmor.profiles_complain` | Decimal counts. |
| `linux.efi.present` | `"1"` on UEFI, `"0"` on BIOS. |
| `linux.efi.secure_boot`, `linux.efi.setup_mode`, `linux.efi.mok_sb_state` | The EFI variable's data byte, `"1"` for on. `absent` on a BIOS host. |
| `linux.kvm.dev_mode`, `linux.kvm.dev_owner` | `/dev/kvm` mode (four octal digits) and `uid:gid`. |
| `linux.modules.count` | Number of loaded modules. |
| `linux.root.dm_crypt` | `"1"` when every data path backing `/` passes through dm-crypt, including LVM on LUKS. `"0"` when a path lacks dm-crypt. Requires evaluator 1.7. |
| `linux.firewall.input_active` | `"ipv4"`, `"ipv6"`, `"both"` or `"none"` identifies which IP families have inbound filtering on the host. Requires evaluator 1.7. |

The [default firewall rule](host-posture.md#linux-root-encryption-and-firewall) accepts filtering on either IP family. If you require `"both"` in a custom rule, scope it to dual-stack hosts. A host filtering IPv4 with IPv6 disabled also returns `"ipv4"`.

Both items require a view of the host. For example, a sensor that can only see a container's network namespace cannot determine the host firewall state. A sensor in a Docker or Podman container with a PID namespace of its own (the default) reports both items `unsupported`, with `reason: no_host_fs`, which makes the rule `unsupported` (`probe_unsupported`). Otherwise, a probe that cannot read the host state reports [`unreadable`](#unreadable-probes) with a `reason`, which gives the default rule an `error`: `namespace` when the sensor is outside the host's PID or network namespace (a container of another runtime, a sandboxed service), and for `linux.root.dm_crypt`, `not_block_device` when the root filesystem is not on a block device (ZFS, overlay, tmpfs, NFS), among others. A sensor that lacks the probe also reports `unsupported`. None of these outcomes counts as a pass.

#### Windows

| Item | Value |
| --- | --- |
| `windows.secureboot.enabled`, `windows.secureboot.uefica2023status`, `windows.secureboot.uefica2023error`, `windows.secureboot.available_updates` | Secure Boot registry values. |
| `windows.deviceguard.enable_vbs`, `windows.deviceguard.require_platform_security_features`, `windows.deviceguard.hvci_enabled`, `windows.deviceguard.credential_guard_enabled` | Configured Device Guard settings (registry). |
| `windows.vbs.running`, `windows.vbs.hvci_running`, `windows.vbs.credential_guard_running` | Running state, `"1"` or `"0"`. |
| `windows.ci.enabled`, `windows.ci.testsigning`, `windows.ci.debugmode`, `windows.ci.flightsigning` | Code integrity running state, `"1"` or `"0"`. |
| `windows.ci.um_policy_enforcement_status` | `"0"` none, `"1"` audit, `"2"` enforced. |
| `windows.ci.vulnerable_driver_blocklist`, `windows.ci.smart_app_control` | Registry values. |
| `windows.lsa.runasppl`, `windows.lsa.lsacfgflags`, `windows.wdigest.uselogoncredential` | Registry values. |
| `windows.lsa.runasppl_boot` | Whether LSASS runs protected now, `"1"` or `"0"`. |
| `windows.smb1.server`, `windows.smb1.client_start` | Registry values. |
| `windows.smb1.feature` | `"1"` when the SMBv1 server driver is installed. |
| `windows.av.health` | `good`, `not_monitored`, `poor` or `snooze`. `absent` without Security Center (Windows Server). Needs `requires.evaluator: "1.1"`. |
| `windows.bitlocker.volumes` | Encryptable volumes as lowercase drive letters, comma-separated. |
| `windows.bitlocker.os_protection_status` | `"0"` off, `"1"` on, `"2"` unknown, for the OS volume. |
| `windows.bitlocker.<letter>.protection_status`, `windows.bitlocker.<letter>.volume_type` | Per volume, as WMI reports them. |
| `windows.account.*` | Account policy, evaluator 1.5. Table below. |
| `windows.audit.<name>` | Advanced audit policy, evaluator 1.5. Table below. |

**Account policy (evaluator 1.5).** Read from the local account database (`NetUserModalsGet`), so on a domain controller it is the domain's policy, and on a domain member it is the policy of the local accounts. `source` names the API. An item the host cannot answer is `unreadable` with a [reason](#windows-policy-reasons), never `absent` for a policy that exists.

| Item | Value |
| --- | --- |
| `windows.account.min_password_length`, `windows.account.password_history_length` | Decimal. |
| `windows.account.max_password_age_days` | Decimal days. `"-1"` means never expires. |
| `windows.account.min_password_age_days` | Decimal days. |
| `windows.account.password_complexity`, `windows.account.reversible_encryption` | `"1"` or `"0"`. |
| `windows.account.lockout_threshold` | Decimal. `"0"` means the account never locks. |
| `windows.account.lockout_duration_minutes` | Decimal. `"-1"` means locked until an administrator unlocks it. |
| `windows.account.lockout_window_minutes` | Decimal: the minutes after which the failed-attempt counter resets. |
| `windows.account.admin_enabled`, `windows.account.guest_enabled` | `"1"` or `"0"`, for the built-in accounts with RID 500 and 501. |
| `windows.account.admin_name`, `windows.account.guest_name` | The current name of those accounts, so a renamed account is found. |

**Advanced audit policy (evaluator 1.5).** `windows.audit.<name>` is the audit setting of one subcategory, as `auditpol /get /category:*` shows it: `none`, `success`, `failure` or `success_and_failure`. `<name>` is the snake case of the English `auditpol` subcategory name, one of these 60:

| Category | `<name>` |
| --- | --- |
| System | `security_state_change`, `security_system_extension`, `system_integrity`, `ipsec_driver`, `other_system_events` |
| Logon/Logoff | `logon`, `logoff`, `account_lockout`, `ipsec_main_mode`, `ipsec_quick_mode`, `ipsec_extended_mode`, `special_logon`, `other_logon_logoff_events`, `network_policy_server`, `user_device_claims`, `group_membership`, `access_rights` (Windows Server 2016 and later) |
| Object Access | `file_system`, `registry`, `kernel_object`, `sam`, `certification_services`, `application_generated`, `handle_manipulation`, `file_share`, `filtering_platform_packet_drop`, `filtering_platform_connection`, `other_object_access_events`, `detailed_file_share`, `removable_storage`, `central_policy_staging` |
| Privilege Use | `sensitive_privilege_use`, `non_sensitive_privilege_use`, `other_privilege_use_events` |
| Detailed Tracking | `process_creation`, `process_termination`, `dpapi_activity`, `rpc_events`, `plug_and_play_events`, `token_right_adjusted_events` |
| Policy Change | `audit_policy_change`, `authentication_policy_change`, `authorization_policy_change`, `mpssvc_rule_level_policy_change`, `filtering_platform_policy_change`, `other_policy_change_events` |
| Account Management | `user_account_management`, `computer_account_management`, `security_group_management`, `distribution_group_management`, `application_group_management`, `other_account_management_events` |
| DS Access | `directory_service_access`, `directory_service_changes`, `directory_service_replication`, `detailed_directory_service_replication` |
| Account Logon | `credential_validation`, `kerberos_service_ticket_operations`, `other_account_logon_events`, `kerberos_authentication_service` |

<a id="windows-policy-reasons"></a>
**Why a Windows 1.5 item has no value.** An account or audit item that cannot be read is `unreadable` and carries a `reason` naming the Windows error: `access_denied` (error 5), `privilege_not_held` (error 1314), or `win32_<code>` for any other error. An account item that cannot be trusted because the built-in account was renamed while it was read is `unreadable` with `reason: renamed`. When the audit policy as a whole cannot be read, every `windows.audit.*` item has the same reason. An audit subcategory that the Windows version does not have is `absent`, with no reason: `windows.audit.access_rights` is `absent` on a Windows that lacks it (it is reported by Windows Server 2016 and later). Test both with mocks, `{ status: unreadable, reason: access_denied }` and `{ status: absent }`, and see [Absence](#absence) and [Unreadable probes](#unreadable-probes) for what a rule should do about each.

The hive holds a test mock's `value` to each item's encoding, and refuses a `windows.account.` or `windows.audit.` name that is not listed here.

#### macOS

| Item | Value |
| --- | --- |
| `macos.sip.enabled` | `"1"`, or `"0"` when SIP is off or any relaxing flag is set. |
| `macos.sip.config` | The raw flags as `0x%08x`. |
| `macos.gatekeeper.prefs_enabled`, `macos.gatekeeper.managed_enable_assessment` | As stored: `"yes"` or `"no"`, `"true"` or `"false"`. |
| `macos.firewall.globalstate` | `"0"` off, `"1"` on, `"2"` block all. |
| `macos.firewall.managed_enable` | `"true"` or `"false"`. |
| `macos.filevault.enabled`, `macos.mdm.enrolled` | `"1"` or `"0"`. |
| `macos.mdm.dep_activation_record` | `"1"` or `"0"`, or `absent`. |
| `macos.mdm.profiles_installed` | `"1"`, or `absent` when none is installed. |

The BitLocker, FileVault, firewall global state and MDM enrollment items are read by the sensor through a fixed system command or WMI query, only when a rule of the scan names them. A failure there reads as `unreadable` with a reason.

## Conditions

`applies_when`, `violation` and each `evidence` entry are [CEL](https://github.com/google/cel-spec) expressions over a fixed subset of the language. Each probe is a variable named after it. Write multi-line expressions with YAML's `>` block style.

### What the language provides

- Literals: integers (decimal and `0x` hex), strings in single, double or triple quotes, `true`, `false`, `null`, lists `[...]` and maps `{"key": value}`.
- Operators: `!`, `-`, `*`, `/`, `%`, `+`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `&&`, `||` and `? :`. Field access `a.b` and indexing `a[0]`, `a["key"]`.
- Functions: `size(x)`, `string(x)`, `has(a.b)`.
- Methods on strings: `contains`, `startsWith`, `endsWith`, `matches`, `lowerAscii`, `upperAscii`, `split`, `trim`, `size`.
- Macros on lists: `exists`, `all`, `exists_one`, `filter` and `map`, in their two-argument form (`list.filter(x, cond)`).
- The [helpers](#helpers) and the variable `now`.

Anything else is refused at save, including `int()`, `double`, `uint` and bytes literals, `timestamp()`, `duration()`, `type()`, `dyn`, optional syntax (`?.`) and three-argument `map`.

Rules for the operators:

- `+` adds two ints, or concatenates two strings or two lists. Nothing else.
- `<`, `<=`, `>`, `>=` compare two ints, two strings (by byte order) or two timestamps.
- `==` between different types is `false`, not an error. So `p.value == 1` is always false: write `p.value == "1"` or `num(p.value) == 1`.
- Relations do not chain: write `0 < n && n < 5`.
- Integer overflow is an error.

Rules for literals and patterns:

- The pattern of `matches` must be a string literal, in RE2 syntax. A backslash inside a CEL string is written twice, as CEL escapes require: `'p.value.matches("^\\d+$")'`. A raw string avoids that: `'p.value.matches(r"^\d+$")'`. On the host `\d` and `\w` also match non-ASCII digits and letters; in tests they match ASCII only. Write `[0-9]` when it matters.
- `split()` needs a non-empty string literal. The hive refuses only `split("")`: a separator computed from an expression saves, and the rule is `unsupported` on every host.
- A probe may be indexed only with a literal (`p.files[0]`), never with an expression.
- A macro variable may not be named like a probe, a helper, `now`, `instance`, `size` or `string`.
- At most 4 KB of source, 32 levels of brackets and 3 nested macros per expression.

### No type checking

Probes are untyped at save. A misspelled field, such as `p.valeu`, is not caught when you save the rule. On a host it is the error `no such key: valeu`, and the rule reports `error` everywhere the probe is readable. Your tests are the only place such a mistake shows up before the rule runs, so give every field your conditions read a test where it is present.

**On the host, a field that is not in the result is an error.** The hive's test runner fills in some missing fields, so a test can pass where the host fails:

- In mocks, a missing `truncated`, `found`, `value_truncated`, `parse_error`, `trusted`, `is_ca` or `is_self_signed` reads as `false`, and a missing `files`, `discovered`, `matches`, `certificates`, `values`, `packages`, `loaded`, `builtin`, `rules`, `targets`, `failed`, `skipped`, `refused`, `accounts` (`user_right`) or `users` (`user_registry`) reads as `[]`.
- On the host, `truncated` is missing from `state`, `sysctl` and `file` results and appears on a `registry` result only when true, `value_truncated` is missing from a match with `found: false`, `value` is missing from a match that is not a scalar, `context` and `blocks` are missing at the top level of a file, `args` is missing from an nginx block without arguments, `command` is missing from `blacklist` rules, `key_size` and `key_curve` are missing from a certificate whose key has none, and `mode`, `uid` and `gid` are missing on Windows.

Never read `truncated` or `value_truncated` in a condition. The evaluator already turns truncation into `error` where it matters. For a field that is sometimes missing, test it with `has()` first: `has(m.context)`, `has(v.value)`. `has()` on `null` is an error on the host, so guard a helper that can return `null`: `innermost(m) != null && has(innermost(m).args)`.

### Errors

An error in an expression propagates, with these exceptions:

- `false && <error>` is `false`, and `true || <error>` is `true`, in either order.
- `exists` is true when any element is true, even if another element errors. `all` is false when any element is false.
- `exists_one`, `filter` and `map` need every element, so an error in any element makes the whole expression an error.
- Field access on `null` is an error.

An error in `applies_when` or `violation` makes the result `error`. An error in an `evidence` entry drops that entry.

### Helpers

| Helper | Returns | Notes |
| --- | --- | --- |
| `ok(x)`, `absent(x)`, `unreadable(x)`, `invalid(x)` | bool | The status of a probe result or of anything with a `status`: a config file entry, a discovered directory. On anything without a `status` (`ok(p.value)`, `ok(first(f, "x"))`), the host raises an error, while tests return false. |
| `num(s)` | int | The integer in a string, trimmed: `^-?[0-9]+$` or `^0x[0-9a-fA-F]+$`. Anything else is an error. |
| `loaded(mods, name)` | bool | The module is loaded or built in. `-` and `_` are the same. |
| `blacklisted(mods, name)` | bool | A `blacklist` rule exists. That stops automatic loading only, not `modprobe`. False for a built-in module. |
| `blocked(mods, name)` | bool | The first `install` rule for the module runs `/bin/false`, `/bin/true`, `/usr/bin/false` or `/usr/bin/true`, so the module cannot load. False for a built-in module. Write the command alone (`install usb-storage /bin/false`): with extra arguments, the host counts it as blocking but tests do not. |
| `found(f, "sel")` | bool | A config file entry has a found match for the selector. `f` must be one file entry (`p.files[...]`, or a macro variable over `p.files`), and `ok`. |
| `first(f, "sel")`, `last(f, "sel")` | match or `null` | The first or last found match in file order. Use `last` where the last value wins (php.ini, apt). |
| `global_first(f, "sel")` | match or `null` | The first found match with no `context` and no `blocks`: sshd's "first value wins" outside `Match` blocks. On the host a match after `Match all` also counts as global; in tests it does not, so do not rely on it. nginx matches in an `unplaced` file are skipped. |
| `innermost(m)` | `{name, args}` or `null` | The innermost nginx block of a match. `null` at the top level. `args` is missing for a block without arguments. |
| `version_cmp(a, b, scheme)` | int | `-1`, `0` or `1`. Schemes: `dpkg`, `rpm`, `semver`, `generic`. An unparsable version is an error, and so is an empty one: guard Windows program versions as in [Windows programs](#windows-programs). |
| `fixed_in_branch(v, {"1.30": "1.30.6", "1.31": "1.31.7"}, scheme)` | bool | For software that ships fixes per release branch. True when `v` is at or above the fixed version of its branch, or newer than every branch. False when it is older than every branch or between branches. For `dpkg` and `rpm` the epoch and the revision are stripped first; `semver` keeps a pre-release (`1.30.6-rc1` is below `1.30.6`). An error when `v` does not start with a digit, or has fewer components than the keys. |
| `days_until(ts)` | int | Whole days from `now` to `ts`, rounded down. Negative when `ts` is past: `days_until(f.mtime) < -7` means "not modified for over a week". |
| `yara_hit(p, "rule")` | bool | A [`yara`](#yara) probe matched the rule somewhere. `p` must be an `ok` probe: on any other status, the helper is an error. A `false` proves nothing by itself: whether the probe was complete decides `pass` or `error`. |
| `yara_paths(p, "rule")` | list(string) | The paths where a `yara` probe matched the rule: files for `paths` and `crawl`, process executables for `processes`. Use it as a list `violation` for one instance per file. Same rules as `yara_hit`. |
| `now` | timestamp | The evaluation time. In tests, the test's `now`. |

The selector argument of `found`, `first`, `last` and `global_first` must be a string literal listed in some `config` probe's `selectors`, and the rule argument of `yara_hit` and `yara_paths` a string literal naming a rule the `yara` probe declares. The hive refuses anything else, so a typo cannot become a silent `false`.

`generic` versions split at `.`, `-`, `_`, `+`, `~`, `:` and at each digit/letter boundary. Numbers compare as integers and sort before letters, and a longer version sorts after its prefix, so `1.0-rc1` is newer than `1.0` under `generic`. Use the package's own `scheme` (`version_cmp(p.version, "1.2.3", p.scheme)`) when you compare distribution packages.

## How a result is decided

Every rule on every host ends in one result:

| Result | Meaning |
| --- | --- |
| `pass` | Everything the deciding conditions read was readable and complete, and `violation` is false or an empty list. |
| `fail` | `violation` is true or a non-empty list. |
| `not_applicable` | `applies_when` is false, and everything it read was readable and complete. |
| `error` | The rule could not be decided. Carries a [reason](#error-reasons). |
| `unsupported` | The host cannot run the rule. Carries a reason. |

The evaluator applies these steps in order:

1. If the host's platform is not in `platforms`: `unsupported` (`platform`). If `requires.evaluator` is above the evaluator's version: `unsupported` (`evaluator_version`). If a required probe reads as `unsupported`: `unsupported` (`probe_unsupported`).
2. Evaluate `applies_when`. An error gives `error`. If it is false and every probe it read is readable and not truncated, the result is `not_applicable`. Otherwise `error`.
3. Evaluate `violation`. An error gives `error`. True, or a non-empty list, gives `fail`, even when some other input was unreadable: a hit is a hit.
4. `violation` is false or empty. If every probe that `applies_when` and `violation` read is readable and not truncated, the result is `pass`. Otherwise `error`.

A probe is **readable** when its status is `ok` or `absent`, and also, for `config`, every file entry is `ok` or `absent` and no discovered directory is `unreadable`, for `certs`, no certificate has `parse_error`, for `code_signature`, every target is `ok` or `absent`, for `user_registry`, every user entry is `ok` or `absent`, and for `yara`, every `paths` target is `ok` or `absent`, the crawl root is `ok` or `absent`, and `failed`, `skipped` and `refused` are empty. "The probes an expression reads" is decided by reading the expression, not by what ran, so how you write a guard does not change the outcome: `ok(p) && p.value == "0"` on an unreadable `p` is still an `error`, never a `pass`.

This is the most important property of the language: **a `pass` has to be proven.** An unreadable or truncated input never produces `pass` or `not_applicable`.

### `ok(f)` or `!absent(f)`

When you iterate over the files of a `config` probe, the guard decides what an unreadable file does:

- To **find violations** (a list of instances, or "some file sets X"), select files with `ok(f)`. An unreadable file is skipped, so it cannot turn a real hit elsewhere into an `error`.
- To **prove a fix** ("no file sets the safe value", written as `!p.files.exists(...)`), select with `!absent(f)`. An unreadable file then makes the expression an error, so the rule reports `error` instead of claiming a violation it could not see.

[Writing rules](host-posture-writing-rules.md#4-find-the-bugs-the-tests-catch-them) shows this mistake and its fix.

### Absence

`absent` usually does not mean "safe". A missing configuration file may mean the software is not installed, or that it runs on a default that is the problem. So the evaluator does not let an absent item close a finding unless you say it may.

After deciding `pass` or `not_applicable`, the evaluator checks whether an absent item decided it: it re-evaluates with every absent item replaced by a value on which any access is an error. If the result changes, the absence was decisive, and the result is reported as **`not_applicable` by absence**. It closes no finding. Open failures move to "subject not found" and keep their history, until a later scan proves the problem gone.

Absent items are: a whole `state`, `sysctl`, `registry`, `registry_values` or `file` probe, a `config` file entry, a `discover` directory, a `code_signature` probe whose registry value does not exist, a whole `user_registry` probe when no user's hive is loaded, a `code_signature` target whose file does not exist, a `yara` `paths` target that does not exist, and a `yara` crawl root that does not exist.

List a probe in `absent_is_pass` to claim that its absence really means "not exposed", for example "no `sshd_config` means sshd is not installed". Its absences then count as evidence, and the `pass` or `not_applicable` they decide closes findings. Make the claim deliberately. Deleting a configuration file must not close a finding about a setting whose default is unsafe. The pack's kubelet rule leaves its config file undeclared for that reason: with no config file, the kubelet allows anonymous access.

An empty `packages` list or `certs` list from a complete read is evidence, not absence, and needs no declaration. The same is true of a glob that matches no file, a crawl of an existing directory that holds no matching file, and a process scan that found no matching process.

### Unreadable probes

List a probe in `tolerate_unreadable` when the rule is decided correctly even if that probe cannot be read. The probe then counts as readable for the decision, so the rule can `pass`. A truncated probe still cannot prove a `pass`. A `fail` that read a tolerated, unreadable probe still lists it in `incomplete`: open instances are not closed by that evaluation, and the rule's error finding opens for that host.

### Instances

When `violation` returns a list of strings, each distinct string is one **instance**, and each instance is its own finding on the host: one per file, per listener, per certificate. A `true` violation has the single instance `""`.

- At most 64 instances. A longer list is cut and nothing closes on that evaluation.
- Each at most 512 bytes. A longer one is cut to 480 bytes plus `…#` and 16 hex digits of its SHA-256, so its identity stays stable.
- An instance that disappears from the list closes only when every probe the conditions read was readable and complete. A shorter list from an incomplete read closes nothing.
- An instance that starts with `/` is also reported as the finding's `config_path`.

Choose instance strings that stay the same across scans (a path, a store and hash) and do not include values that change.

### Evidence

`evidence` maps a label to an expression, evaluated only when the result is `fail`. Evidence, instance strings and expression error messages are the only host content that leaves the host. Use it for what the person fixing the host needs: the value found, the file it is in.

- An expression that references `instance` is evaluated once per instance, and its value is a map from instance to value.
- An expression that errors is dropped.
- Keep evidence small. A rule result is sent as one line of at most 64 KiB, and a result over that is rejected together with every other result of the same scan (`evaluator_protocol`). Do not put whole lists of files or certificates into evidence.

### The deny list

Some paths and registry values hold secrets. A rule may read them to decide, but nothing read from them leaves the host:

- Evidence that reads a probe marked `deny_listed` becomes `"withheld: read from a deny-listed path"`.
- When `applies_when` or `violation` reads such a probe, the instances become `["withheld"]`, evidence that uses `instance` is withheld, and an expression error message becomes `withheld`.
- The marking is per probe: one deny-listed file in a multi-file `config` probe withholds evidence for the whole probe. Only `config` file entries and `registry`, `registry_values`, `user_registry` and `code_signature` results are marked. A `code_signature` probe is marked when its registry value, or one of the files it checks, is on the list.
- A `yara` probe scans deny-listed files like any other and names them in `matches`: what it reports is only rule names, paths and process ids, never file content.

The list covers, among others: `/etc/shadow`, `/etc/gshadow`, SSH host keys, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `/root/**`, users' `.ssh`, `.gnupg`, `.aws`, `.azure`, `.kube/config`, `.docker/config.json`, `.env`, `.netrc`, `.pgpass`, `.my.cnf`, `wp-config.php`, `/etc/redis/redis.conf`, `/etc/kubernetes/pki/**`, `/var/lib/docker/**`, `/proc/**` (except sysctls), Windows `System32\config`, `NTDS`, DPAPI keys and browser credential stores, and registry values under `Winlogon` named `DefaultUserName` or containing `Password`, and values whose name contains `Password`, `Secret`, `Credential` or `Key` under `HKLM\SYSTEM\CurrentControlSet\Services`, `HKLM\SOFTWARE\Policies`, `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies` and, from evaluator 1.5, `HKLM\SOFTWARE\Microsoft\PolicyManager\current\device`. From evaluator 1.6 it also covers values with those names under the two `user_registry` roots, `HKCU\Software\Policies` and `HKCU\Software\Microsoft\Windows\CurrentVersion\Policies`. The list also covers every value under the SNMP `ValidCommunities` keys (service and Group Policy copies) and `HKLM\SYSTEM\CurrentControlSet\Control\Lsa\Secrets`. The other roots evaluator 1.5 added (Wi-Fi manager, WinVerifyTrust and .NET settings) hold no credentials.

`file` metadata is never withheld, so a rule can report the mode of `/etc/shadow`. The result itself (`pass` or `fail`) is still reported, so a rule over a secret file tells its readers one bit about the file. Write such rules with that in mind.

### Error reasons

An `error` result carries one reason:

| Reason | Meaning |
| --- | --- |
| `unreadable:<probe>` | The probe could not be read, or one of its file entries is `unreadable` or `invalid`, a discovered directory is `unreadable`, a certificate did not parse, a `code_signature` or `yara` target got no answer, a `user_registry` user entry is `unreadable`, or a crawl or process scan has entries in `failed`, `skipped` or `refused`. |
| `unreadable:<probe>:<cause>` | With a cause: `mount_missing`, `no_module_support`, `modules_dep`, `not_collected`, `store_unreadable`, `dpkg`, `snap`, `flatpak_reader_not_implemented`, `rpm_*`, `uninstall` (the Windows installed-programs list), `no_cap_dac_read_search` (sensor 5.4.5 and later, in a container without `DAC_READ_SEARCH`), or a reason of a sensor-read item such as `timeout` or `wmi_error`. |
| `invalid:<probe>` | The probe as a whole is `invalid`: a sysctl outside the allowed prefixes, a registry key outside the allowed roots, a bad `name_regex`. A file that does not parse gives `unreadable:<probe>` or an expression error instead. |
| `truncated:<probe>` | The probe hit a cap, so a negative could not be proven. A `yara` crawl adds the cap that stopped it: `truncated:<probe>:max_files`, `:depth`, `:budget` or `:directory_entries`. |
| `yara_compile` | A `yara` probe's rules do not compile on the sensor. Every evaluation of the rule gives this, whatever its expressions read. The hive refuses rules that do not compile when they are saved. |
| `expression:<stage>:<message>` | `applies_when` or `violation` failed. When the probe is `ok` but the expression touched a file entry that is not, the message says so: `probe is unreadable` or `probe is invalid` (from a helper such as `global_first`), or `no such key: matches` (from reading `f.matches` directly). Otherwise it is the expression's own error, such as `no such key: valeu` for a misspelled field or `no such overload: string < int`. `<stage>:type` means it returned the wrong type. |
| `evaluator_timeout` | The scan used up its time or CPU budget before this rule. |
| `evaluator_crashed`, `evaluator_protocol`, `evaluator_unverified`, `evaluator_unavailable` | The evaluator process failed, produced output the sensor rejected, could not be verified, or could not start. |
| `reply_truncated` | The scan's reply reached its 1 MB cap before this result. |
| `over_capacity` | Set by the extension: the rule is past the organization's cap of 2,000 enabled rules, or a host's rules need more than 16 requests. |

An `unsupported` result carries `platform`, `evaluator_version`, `probe_unsupported` or `language_version <version>`. A rule the sensor cannot parse at all (a misspelled `format`, a `discover` entry without `file_regex`, a non-literal `split()`) is reported `unsupported` with the parse message.

## Tests

`tests` is a list. The hive runs every test when you save the rule and refuses the rule if any fails.

```yaml
tests:
  - name: set to 10
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files:
          - path: /etc/ssh/sshd_config
            status: ok
            parse_status: ok
            matches: [{ selector: MaxAuthTries, found: true, key: MaxAuthTries, value: "10", kind: scalar, line: 40 }]
    expect: fail
    evidence: { set_to: ["/etc/ssh/sshd_config: 10"] }
```

| Field | Required | Checked |
| --- | --- | --- |
| `name` | Yes | Names the test in error messages. |
| `probes` | Yes | Mocked results, keyed by probe name, in the shapes of [Probes](#probes). |
| `expect` | Yes | `pass`, `fail`, `error`, `not_applicable` or `unsupported`. |
| `instances` | No | The exact set of instances. |
| `evidence` | No | Only the labels listed, compared exactly (`"1"` is not `1`). |
| `by_absence` | No | `true` states that the result is `not_applicable` by absence, and goes with `expect: not_applicable`. `false` is checked too. |
| `incomplete` | No | The probes a `fail` lists as unreadable or truncated. Give probe names (`incomplete: [sshd]`): the full reason strings differ between tests and hosts. |
| `error_finding` | No | Avoid it. The test runner does not count tolerated probes here, but in Host Posture the error finding opens whenever `incomplete` is not empty. |
| `now` | No | The evaluation time, RFC 3339. Defaults to `2026-01-01T00:00:00Z`. Set it in every test of a rule that uses `now` or `days_until`. |

Mock rules:

- A probe left out of a test reads as `unsupported`, which makes the rule `unsupported` (an `optional` probe excepted). Mock every probe in every test.
- Values, keys, paths, names and versions must be strings. Quote them: `value: "1"`, `value: "yes"`, `version: "1.30.0-1"`. `line` must be an integer.
- Timestamps (`mtime`, `not_before`, `not_after`) are RFC 3339 strings.
- An `ok` `config` mock must have a file entry for every literal path in `paths` (paths with `${...}` or globs excepted), and a `discovered` entry for every `discover` directory. Glob matches and discovered files are yours to list.
- A file entry that is not `ok` must not have `matches`.
- A `code_signature` mock must be a result the sensor can produce: every target has all nine fields, a `state` that goes with its `status`, a `reason` only for `unresolved` and `unknown` (`""` otherwise), no `subject`, `issuer` or `chain` for a file without a signature, `chain` in lowercase hex, `path` empty exactly when the state is `unresolved`, at most 32 targets, and for a `path` probe exactly one target whose `entry` is that path.
- An `ok` `yara` `paths` mock must have a target for every declared path.
- A test whose `pass` or `not_applicable` was decided by an absent item not listed in `absent_is_pass` is refused, unless it says `by_absence: true`.

The hive does not require tests, and it does not check that they cover every case. Write at least one `fail`, one `pass` and one `error` test, a `not_applicable` test when there is an `applies_when`, and a test that checks `instances` when `violation` returns a list. The `error` test, with a probe `unreadable`, is the one that catches a rule that would wrongly fail or pass on a host it could not read.

## Limits

| Limit | At save | On the host |
| --- | --- | --- |
| Rule document | 128 KiB as compact JSON, 32 levels deep, 50,000 values | |
| `id`, `title` | 256 bytes each | |
| `platforms` | at most 5 entries | |
| `standards` | 16 frameworks, framework keys lowercase slugs of up to 32 characters (`^[a-z0-9][a-z0-9_-]{0,31}$`), 32 references per framework, 128 bytes each (a qualified reference counts the benchmark and the colon) | See [Limits on the `standards` field](#limits-on-the-standards-field) |
| Probes per rule | 16 | |
| `config` files per probe | 256 expanded paths; `max` up to 256 | **32 files read**; more marks the probe `truncated` |
| `discover` | 8 entries, `depth` up to 3 | 64 directories visited |
| Config file | | 10 MB; values cut at 4 KB; 1,024 matches per file |
| Expression | 4 KB, 32 bracket levels, 3 nested macros, 10,000 cost units per evaluation in tests | |
| Tests | all tests of a rule within 200,000 work units | |
| `certs` | | 4,096 certificates, 16 MB |
| `packages` | | 4,096 matching packages; on Windows, 16,384 subkeys per Uninstall key |
| `registry_values` | | 1,024 values, 64 KiB per value |
| `user_right` | | 1,024 accounts; more marks the probe `truncated` |
| `user_registry` | | 1,024 users; more marks the probe `truncated` |
| `code_signature` | | 32 entries per probe; 128 files checked and 120 s per scan |
| `yara` rules | 32 rules and 64 KB of source per probe, 8,190 bytes per string; must compile | |
| `yara` targets | 8 `paths`; one crawl per rule, `depth` up to 16, `max_files` up to 5,000 | Files up to 64 MB; 60 s per file (10 s in a crawl) and per process; a crawl or process scan uses at most half the scan's remaining time; 20,000 entries read per directory |
| `yara` process scans | | Linux: `CAP_SYS_PTRACE` required. Windows protected processes and macOS hardened-runtime and platform processes are unreadable. macOS skips the dyld shared cache except pages the process modified. See [Limits of process scans](#limits-of-process-scans) |
| Instances | | 64 per rule per host, 512 bytes each |
| One result | | 64 KiB, evidence included |
| One scan's reply | | 1 MB; later results become `error`, `reply_truncated` |
| One scan | | 300 s of wall clock, 60 s of CPU, 256 MB of memory (Linux and Windows), one scan at a time, at most 4 scans per hour |
| Rules per organization | | 2,000 enabled rules run, in record-name order, applied by the extension when it builds a scan |
| Requests per host | | 16 requests of at most 256 rules and 512 KB |

A rule past the organization's cap of 2,000 enabled rules, or that a host's 16 requests cannot hold, is reported as `error` with the reason `over_capacity` on every host affected. The extension splits a host's rules into requests of at most 256 rules and 512 KB, and sends each one at least 15 minutes after the previous one was answered.

## See Also

- [Writing rules](host-posture-writing-rules.md)
- [Rule examples](host-posture-rule-examples.md)
- [Host Posture](host-posture.md)
- [Host Posture rules (Config Hive)](../../../7-administration/config-hive/host-posture-rule.md)
