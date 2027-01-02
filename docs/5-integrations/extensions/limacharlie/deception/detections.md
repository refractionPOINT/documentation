# Deception: Detections, Cases and Response

## The `deception_hit` event

Every confirmed hit is one normalized event of type `deception_hit`, sent through the organization's `ext-deception` webhook adapter. Only a candidate that the extension matched against its registry of planted decoys becomes a hit. Anything else is dropped.

```json
{
  "event_type": "deception_hit",
  "hit_id": "…",
  "decoy_id": "…",
  "kind": "file",
  "template": "kubeconfig-backup",
  "policy": "linux-servers",
  "layer": "use",
  "sid": "…",
  "hostname": "",
  "reporting_sid": "",
  "on_host": false,
  "classification": "automated",
  "classification_basis": {"rule": "user_agent"},
  "read_to_use_seconds": 4,
  "lure": {"depth": 2, "via": "aws_secret_value", "via_kind": "aws"},
  "mode": "live",
  "platform": "linux",
  "reader_key": "",
  "synthetic": false,
  "case_group_key": "<sid>:<incident id>",
  "source_ip": "198.51.100.7",
  "user_agent": "kubectl/…",
  "process": {},
  "details": {"source": "collector", "service": "k8s", "matched_by": "…",
              "source_ip_evidence": {"status": "not_available"}},
  "time": "…"
}
```

| Field | Meaning |
| --- | --- |
| `decoy_id`, `kind`, `template`, `policy` | Which decoy was hit. |
| `layer` | `read`, `modify`, `delete` or `use`. |
| `sid` | The endpoint the decoy was **planted on**, even when the evidence came from elsewhere. |
| `hostname` | The hostname of that endpoint: the sensor's current name when the extension can look it up, otherwise the hostname recorded when the decoy was placed. A collector hit therefore carries it too. It is empty only for a decoy placed before the extension recorded hostnames. |
| `reporting_sid` | The sensor that reported it, when different from `sid`. |
| `on_host` | True only when the evidence is an event the decoy's own sensor reported (a file read, a modification, a command-line match or, for a `hostname` decoy, a DNS lookup of a decoy name, on the host the decoy was planted on); `details.on_host_basis` is then `sensor_event`. **It is always `false` for a collector hit and for a sign-in**, whatever the source address, by design: see [Respond to a hit](#respond-to-a-hit). |
| `classification` | A label, see below. |
| `classification_basis` | Why the hit has its label: `rule`, and `program` when a process's name or command line decided it. See [Why a hit has its label](#why-a-hit-has-its-label). Absent on `unknown` hits and on hits recorded before it existed. |
| `read_to_use_seconds` | On a use: the seconds between the decoy's most recent read and the use. See [How fast a credential was used](#how-fast-a-credential-was-used-machine-speed). Absent when there is no such read. |
| `lure` | On a use of a credential that one of the collector's answers handed out, not one planted on the host: `depth` (2 or 3), `via` (the answer that handed it out) and `via_kind` (the kind of credential whose answer it was). The hit's `decoy_id`, `sid`, `hostname`, `policy` and `template` are those of the planted decoy it descends from. See [Decoys that lead to more decoys](decoys.md#decoys-that-lead-to-more-decoys-lures). Absent on every other hit. |
| `mode` | `observe` for an on-host read or modification of a decoy whose policy is in [observe mode](configuration.md#observe-mode), `live` for everything else, uses included. |
| `platform` | The decoy sensor's platform, when known. |
| `reader_key` | A stable key of the reader's identity (platform, image path, and signer or SHA-256), the same one `list_readers` groups by. Empty when the event names no process. |
| `synthetic` | True only for the extension's own test hits. It is set on the server side. Nothing in an incoming request can set it. |
| `case_group_key` | `<sid>:<incident id>`. Hits on the same sensor within an incident window (30 minutes by default) share an incident. |
| `source_ip`, `user_agent` | For collector hits. |
| `process` | The acting process (the reader), when the event carried it: `pid`, `image_path`, `command_line`, `user`, `user_id`, `signer`, `parent`, `ancestry`. |
| `details` | Kind-specific, from an allowlist of fields. Secret values are scrubbed from every string, and headers that carry credentials are never copied. For collector hits it includes the service, method, path and request details such as an MCP tool name. For sensor events: the event type, the observed path (`observed_path`) and the decoy path (`decoy_path`). For hits that carry a source address, it also holds [address evidence](#address-evidence-is-enrichment-only). |
| `test_decoy` | True on every hit of a test decoy. Without `synthetic`, it is someone who found the test decoy: a real hit. |
| `host_sid` | Only on the [host copy](#the-host-copy-deception_host_hit): the sensor the copy was put on. |

The envelope is common to every kind, so the default rules match on it and a new kind raises detections with no rule change. Token hits use the same envelope under their own event type, `deception_drop_hit` (see [What a token hit looks like](drops.md#what-a-hit-looks-like)), so rules written for `deception_hit` do not match them. An approved reader's read is not a hit: it is a [`deception_read_allowed`](configuration.md#every-approved-read-is-recorded) event.

A command-line match and the file read of the same access are collapsed into one hit (see [One access, one hit](decoys.md#one-access-one-hit)). The extension's own placement and verification reads never raise a hit.

You can read the hits the extension recorded with the `list_hits` request, or in the **Hits** tab of the web app. They are kept for 90 days. `list_hits` also lists the context hits of a [use-only policy](configuration.md#alert-on-use-only) (`mode: context`), which are recorded but never sent as events. See [Requests](requests.md#list_hits).

### The host copy: `deception_host_hit`

A `deception_hit` arrives on the extension's adapter, so its `routing.sid` is the adapter's, not the host's. A hit judged on its host's own evidence (`on_host` is `true`, `details.on_host_basis` is `sensor_event`) is therefore also sent as a `deception_host_hit`: the same fields, plus `host_sid`. The platform copies that event onto the host's own sensor, where:

- `routing.sid`, `routing.hostname`, `routing.plat` and `routing.tags` are the host's, so a response action in your rule (`isolate network`, `add tag`, a task, `start ai agent`) acts on the host;
- `routing.src_sid` is the adapter's sensor id. Only the copy on the host has it: the original `deception_host_hit` also stays on the adapter, without `routing.src_sid`, so a rule that matches `routing/src_sid` with `exists` runs on the host's copy only;
- the event shows on the host's timeline next to the read that caused it.

The copy is sent in the same request as the hit, whatever its mode, layer or class: your rule reads those fields and decides. It is never sent for a hit from the collector or a sign-in (no address is evidence of a host), a token hit, a test hit or a coverage warning. No shipped rule matches `deception_host_hit`, so the copy raises no second alert.

### Address evidence is enrichment only

A collector hit or a sign-in hit carries a source address. Where the extension can look up the decoy's sensor, the hit also records whether that address is one of the addresses the sensor last reported, as `details.source_ip_matches_sensor`, with `details.source_ip_evidence`:

| Field | Meaning |
| --- | --- |
| `status` | `match`, `no_match`, or `not_available` (the sensor's addresses could not be looked up, as for hits from the collector). |
| `address_kind` | `external` or `internal`, on a match. |
| `sensor_last_seen` | When the sensor last reported, when known. |
| `uniqueness` | Always `not_established`: the address is not compared with your other sensors, so a shared egress would match many hosts. |

This is information for the analyst. It never changes `on_host` or the classification, and never gives a hit a [host copy](#the-host-copy-deception_host_hit), so no rule acts on a machine because of an address.

### Delivery

Each confirmed hit is delivered once. In rare failure cases it is delivered again as an identical event (same `hit_id`, same `case_group_key`), and the shipped rules report it twice. The [example response rule](#respond-to-a-hit) tags the host before isolating it, so a duplicate does not isolate it again. If you need exactly-once handling, deduplicate on `hit_id`.

### Classification

A label only ever sits on top of a confirmed hit and never decides whether a hit exists. In order of precedence:

| Label | Set when |
| --- | --- |
| `unknown` | A synthetic hit, or nothing below applies. |
| `copied-decoy` | The decoy's file or secret showed up on a sensor it was not planted on. The hit names the source host. |
| `sanctioned-agent-touched-decoy` | Reserved. Never set. |
| `scanner-likely` | A collector hit with no on-host evidence, from a known scanner User-Agent (TruffleHog, gitleaks, nuclei, Shodan and similar) or a known scanner network. |
| `system-likely` | An operating-system file indexer that the operating system itself started read the decoy on its own: Spotlight on macOS, Windows Search, or a Linux desktop indexer (Tracker, LocalSearch, Baloo). Or a [security product's scanner](#security-scanners) on macOS did. It comes before the decoy counts below, since an indexer or a scanner reads every decoy planted at once; a read named only by macOS `xpcproxy` comes after them (see the System file indexers section). See [System file indexers](#system-file-indexers). |
| `ai-agent-likely` | An MCP tool call, a User-Agent naming a known AI client or agent framework, a reader (or its parent or ancestor) that is an AI coding agent such as `claude`, `codex`, `aider` or `gemini`, or a process that touched 5 or more decoys within a minute. |
| `automated` | A scripting or CLI User-Agent (curl, wget, Python, Go, kubectl, aws-cli, git and similar), a reader that is a scripting runtime or command-line tool (`curl`, `python`, `node`, `aws`, `kubectl` and similar), or a process that touched 3 or more decoys within a minute. |
| `automated` | A read started by a non-interactive command: the reader, or its parent, is a shell running a command string (`sh -c`, `bash -c`, `zsh -c`, `cmd.exe /c` and similar) or `sudo -n`. See [Non-interactive commands](#non-interactive-commands). |
| `automated` | Machine speed: a use within 20 seconds of a read of its decoy, or the third different decoy credential used from one address within a minute. See [How fast a credential was used](#how-fast-a-credential-was-used-machine-speed). |
| `human-likely` | A browser User-Agent on the collector, or a read from a graphical file manager. |
| `link-preview-likely` | Tokens only: a link unfurler, a link checker or an entry of your preview list. See [Link previews](drops.md#link-previews-and-mail-scanners). |

`automated` appears three times: the User-Agent, tool and decoy-count signals rank above the non-interactive command signal, which ranks above machine speed. `system-likely` ranks above both, except a read named only by macOS `xpcproxy`, which ranks between them (after the decoy counts, before the non-interactive command signal). `classification_basis.rule` says which one applied.

Shells and pagers (`cat`, `less`, `bash`) used interactively stay `unknown`: people and agents use them alike. The `process` of an on-host hit names the reader as far as the sensor's event does, including `recent_decoys`, the number of distinct decoys that process touched within a minute.

The label is recorded with the hit when it happens. A change to these rules does not relabel hits recorded before it. The label never changes whether a hit alerts: every shipped rule except the sanctioned-agent and token rules ignores it, so a `system-likely` hit raises the same detection as any other read. To quiet a reader you trust, approve it in the [reader allowlist](configuration.md#reader-allowlist).

#### System file indexers

A hit is `system-likely` only when the reader's program name, its folder and the process that started it all match:

| Platform | Programs | Folder | Started by |
| --- | --- | --- | --- |
| macOS | `mds`, `mds_stores`, `mdworker`, `mdworker_shared`, `mdimport`, `mdsync`, and `xpcproxy` while it starts a Spotlight job (`com.apple.mdworker…` or `com.apple.metadata.…`) | The sealed system volume | `launchd` (process 1), or another program of this list |
| Windows | `SearchIndexer.exe`, `SearchProtocolHost.exe`, `SearchFilterHost.exe` | `%SystemRoot%\System32` | `services.exe`, `svchost.exe` or `SearchIndexer.exe` |
| Linux | `tracker-miner-fs`, `tracker-miner-fs-3`, `tracker-extract`, `tracker-extract-3`, `localsearch-…`, `baloo_file`, `baloo_file_extractor` | A root-owned system folder | `systemd` (system or user instance) |

On macOS, `mdimport` also has to run as root, since it is a command-line tool. `launchd` starts every job through `xpcproxy`, and a user's own LaunchAgent may carry a Spotlight-like label, so a read named by `xpcproxy` counts as `system-likely` only after the decoy counts: a job that reads 3 or more decoys within a minute stays `automated` or `ai-agent-likely`. The sensor names a read by the program that was running when it happened, so the reads a job makes once its own program has started carry that program, not `xpcproxy`.

On Linux, the sensor's file-read events name the reader's parent process id but not its program, so today a Linux indexer is recognised only on events that name the parent's program (a process start or a file-integrity hit); its file reads stay `unknown`.

The same program started by anything else (a shell, `sudo`, a user's tool) is not `system-likely`: `sudo -n mdimport <decoy>` is a person or a script asking for the file to be indexed, and is labelled by the rules below it. Nor is an indexer whose own command line names the decoy, a program in a container, or a copy of one of these programs in another folder. When the sensor's event gives only the parent's process id, not its program, a parent process id of 1 (`launchd`) qualifies on macOS (not for `mdimport`); on Linux and Windows the parent's program must be named.

`system-likely` describes the reader; it is not proof that the read was harmless. A user who starts an indexer program themselves can still produce it, so never suppress hits on it. To quiet a reader you trust, approve it in the [reader allowlist](configuration.md#reader-allowlist).

#### Security scanners

On macOS, a hit is also `system-likely` when the reader is the Sophos Endpoint scanner as macOS runs it: its system extension under `/Library/SystemExtensions`, running as root, started by `launchd`, and not naming the decoy on its command line. A scanner opens every new file, so without this its reads of freshly planted decoys looked like an agent's. The label does not stop the alert: to quiet the scanner, [approve it](configuration.md#macos-security-scanners).

#### Non-interactive commands

A read is `automated` when the reader's own command line, or its parent's, is:

- a shell running a command string: `sh`, `bash`, `zsh`, `dash`, `ksh`, `mksh`, `ash`, `fish` or `busybox sh` with `-c` (also combined, such as `-lc`), or `cmd.exe` with `/c`;
- `sudo` with `-n` or `--non-interactive`: it never asks for a password, so no person typed one.

A login or interactive shell (`-zsh`, `zsh -l`, `bash -i`, a terminal's shell) and `cmd.exe /k` are not this signal: a read from them stays `unknown`. PowerShell already counts as a command-line tool.

When the sensor's event names only the parent's process id, the extension reads the parent from the hits it already recorded on the same host in the minute before: a script that reads a decoy usually names it in each command of its chain, so the parent often has a hit of its own. This read never calls the platform, never holds a hit back, and when it finds nothing the label is what it would have been without it. A parent found this way is shown in `process.parent`.

#### How fast a credential was used (machine speed)

Every use of a decoy credential says how long after its decoy was read it came: `read_to_use_seconds`, the seconds between the decoy's most recent read in the 24 hours before the use and the use itself. Reads labelled `system-likely` (the operating system's file indexer, a security product's scanner) are not counted. The field is absent when there is no such read.

A credential used within a few seconds of its read can reach LimaCharlie before the host reports the read. A read the sensor reports up to 5 minutes after a credential's use still counts: the stored hit (`list_hits` and the console) is updated with `read_to_use_seconds` and, when it applies, the machine-speed label. The event your rules already received keeps the value known when it was sent.

When a decoy credential (an API key, access key or token from a decoy file) is sent to an API, the use is labelled `automated` with `classification_basis.rule: machine_speed` when it came **within 20 seconds** of its decoy file being read, or when **three or more different decoy credentials** of the organization were used from the same source address **within one minute**. A person who finds a credential reads it, copies it and pastes it into another program, which takes longer; an AI agent or a script acts within seconds. The window and the count are fixed; there is nothing to configure.

The label applies to keys and tokens sent to an API only. A decoy document's beacon (fetched by Word or a browser when the document is opened), a password typed into a decoy login page (a key or token typed into the page's sign-in form too), a decoy link opened, a lookup of a decoy hostname and a sign-in to a decoy account are never labelled machine speed: there, the program that opened the file acts on its own a moment later. They still show `read_to_use_seconds`.

The label never replaces a more specific one: a use already identified as an AI agent, a known command-line tool or SDK (by its User-Agent, for example `aws` or `kubectl` reading its own credentials file and using it in the same command), a secret scanner, or a copied decoy keeps that label and still shows `read_to_use_seconds`. It is a description only: it does not change the alert, its priority or any response. Hits recorded before this version have neither the field nor the label.

A [lure](decoys.md#decoys-that-lead-to-more-decoys-lures)'s use counts as a use of the planted decoy it descends from: its `read_to_use_seconds` is measured from that decoy's read, and lures of one decoy count as one decoy toward the three.

#### Why a hit has its label

`classification_basis.rule` names the rule that decided the label. `classification_basis.program` is the file name (lower-case, no folder, no `.exe`) of the process whose name or command line decided it, when one did: the reader, its parent or an ancestor.

| `rule` | Label | `program` |
| --- | --- | --- |
| `copied_decoy` | `copied-decoy` | none |
| `sanctioned_agent` | `sanctioned-agent-touched-decoy` | the reader |
| `scanner_user_agent` | `scanner-likely` | none |
| `scanner_network` | `scanner-likely` | none |
| `mcp_tool` | `ai-agent-likely` | none |
| `user_agent` | `ai-agent-likely` (an AI client), `automated` (a script or CLI tool, or a scanner on a hit that is not `scanner-likely`), `human-likely` (a browser) | none |
| `recent_decoys` | `ai-agent-likely` (5 or more decoys), `automated` (3 or more) | none |
| `agent_program` | `ai-agent-likely` | the AI agent |
| `agent_command` | `ai-agent-likely` | the reader or parent whose command line runs the agent |
| `tool_program` | `automated` | the reader |
| `os_indexer` | `system-likely` | the reader |
| `security_scanner` | `system-likely` | the scanner |
| `command_string` | `automated` | the shell |
| `noninteractive_sudo` | `automated` | `sudo` |
| `machine_speed` | `automated` | the program whose read the use followed, when the read named one (none for the three-decoy rule) |
| `file_manager` | `human-likely` | the file manager |
| `preview_list` | `link-preview-likely` | none |
| `link_previewer` | `link-preview-likely` | none |
| `image_proxy` | `link-preview-likely` (a link), `human-likely` (a document's image) | none |
| `no_navigation` | `link-preview-likely` | none |

## Default detection rules

On subscribe the extension installs eight rules in your `dr-general` hive, named `deception-*`. They are ordinary D&R rules. You own them: edit, disable or replace them. The extension installs a shipped rule that is missing (on subscribe, on every `deploy` and configuration update, and in the daily run), but it never overwrites one that exists, whether you edited it or it is an older shipped version. When a newer shipped version differs, `plan` shows it as `modified` with the shipped copy, and `deploy` applies it only when you pass `apply_pack` or `apply_all_pack`; applying a rule restores the shipped rule as a whole, including its tags and expiry, and enables it (an IaC pipeline that keeps a shipped rule off must not name it). See [Upgrading](operations.md#upgrading). `coverage` checks the stored rules against the shipped ones (see [Rule integrity](decoys.md#rule-integrity)). On unsubscribe or uninstall, only rules still equal to the shipped version are removed. A rule you edited stays.

| Rule | Matches | Does |
| --- | --- | --- |
| `deception-alert` | A real (not synthetic) hit, layer not `delete`, mode not `observe`, and not a sanctioned-agent read | Report, category `deception.<kind>.<layer>`, **priority 10**, with the case grouping key |
| `deception-alert-observe` | A real hit, layer not `delete`, mode `observe` | Report, priority 2 |
| `deception-alert-sanctioned-agent` | A real hit classified as a sanctioned agent, layer not `use`, mode not `observe` | Report, priority 6 (never matches) |
| `deception-alert-decoy-deleted` | A real hit with layer `delete` | Report, priority 5 |
| `deception-test` | A synthetic hit | Report under the reserved category `__deception-test` |
| `deception-coverage-warning` | A `deception_coverage_warning` event | Report `deception.coverage`, priority 3 |
| `deception-drop-alert` | A real `deception_drop_hit`, live, not `link-preview-likely` or `scanner-likely` | Report, priority 10, filed with no sensor (see [Tokens](drops.md#cases-and-response)) |
| `deception-drop-preview` | A real `deception_drop_hit` that is `link-preview-likely`, `scanner-likely` or in observe mode | Report, priority 3 |

The shipped rules only report: none isolates, tags or starts anything. Responding is up to your own rules (see [Respond to a hit](#respond-to-a-hit)).

The detection metadata carries `case_group_key`, `case_sid` and `case_hostname` (the hit's own endpoint, so a case is filed under the host the decoy was planted on, not under the extension's adapter), and a `deception` object (`hit_id`, `decoy_id`, `kind`, `template`, `layer`, `classification`) so your own rules and cases can use them. The detection also carries the whole `deception_hit` as `detect`, so a rule on the detection reads every field of the event (with the adapter as its `routing`: act on a host from the [host copy](#the-host-copy-deception_host_hit)).

The shipped alert rule looks like this:

```yaml
detect:
  target: edr
  event: deception_hit
  op: and
  rules:
    - op: is
      path: event/synthetic
      value: false
    - op: is
      path: event/layer
      value: delete
      not: true
    - op: is
      path: event/mode
      value: observe
      not: true
    - op: or
      rules:
        - op: is
          path: event/classification
          value: sanctioned-agent-touched-decoy
          not: true
        - op: is
          path: event/layer
          value: use
respond:
  - action: report
    name: "deception.{{ .event.kind }}.{{ .event.layer }}"
    priority: 10
    metadata:
      case_group_key: "{{ .detect.event.case_group_key }}"
      deception:
        hit_id: "{{ .detect.event.hit_id }}"
        kind: "{{ .detect.event.kind }}"
        layer: "{{ .detect.event.layer }}"
```

(Shortened. The installed rule carries the full metadata.) The rules contain no generated value (no token, planted username or per-host path), so they stay the same size whatever your fleet does.

Do not put `isolate network` (or another response that acts on a sensor) in a rule that matches `deception_hit` or its detection: the event arrives through the extension's adapter, so the action would act on the adapter instead of the endpoint. Match the [host copy](#the-host-copy-deception_host_hit) instead.

The `deception-test` rule raises only the test hits. While it is missing or disabled, no test runs (`not_run: test_rule_off`), and the [board](board.md#statuses) reads **Needs attention**, like any shipped rule you disabled. It never marks a path `broken`, because real alerts do not go through it. Deleting or disabling `deception-alert` or `deception-alert-decoy-deleted` marks the paths they serve `broken` in `coverage` (see [Rule integrity](decoys.md#rule-integrity)). An edit to a shipped rule reads `unverified (rule edited: <rule>)`: the extension does not evaluate your rule.

## Hits are detections first

Cases are optional. Deception does not need `ext-cases` for anything. Every confirmed hit becomes a `deception_hit` event on the `ext-deception` adapter, and the [default rules](#default-detection-rules) turn it into an ordinary detection (a `deception.*` category: priority 10 for a real hit that is not a deletion, 5 for a deletion, 2 for a hit in observe mode, and 3 for a token hit that looks like a link preview or a scanner). That detection is the same kind as one from any other rule:

- it appears in the organization's **Detections** list and stream, with the hit's evidence;
- it goes to every [output](../../../outputs/index.md) you have set up for detections (syslog, a webhook, a SIEM, a bucket and so on), and your own D&R rules can react to the `deception_hit` event or to the detection;
- the **Hits** tab of the Deception page reads the extension's own store, so it lists every hit whether or not anything else is subscribed.

`ext-cases` only reads those detections. If it is subscribed and ingesting detections, it opens a case for each one as described below; if it is not, nothing about the detection, its priority, an output or your response rules changes, and no case exists. Subscribe it when you want hits grouped into cases and worked as incidents.

## Cases

If the `ext-cases` extension is subscribed and ingesting your detections, a `deception.*` detection at priority 10 opens a critical case (priorities 8 to 10 map to critical). With the default rules this is the case for real hits that are not deletions. Deletion hits are priority 5, observe-mode hits priority 2, token hits that look like a preview or a scanner priority 3, and synthetic (test) hits never open a case. If you edit the rules, the priorities and cases follow your edits. The case grouping key keeps hits from different machines in different cases, even though they all arrive through the same adapter. Hits on one machine within an incident window group together. A hit that came through the collector (a secret used over the network) is filed under the host the decoy was planted on, with that host's hostname, not under the extension's adapter.

**Observe mode.** An observe-mode hit (priority 2) opens a low-severity case. A critical hit on the same host joins that case and raises it.

**Tokens.** A token hit opens one case per token and incident, filed with no sensor, with the token's label where the host name usually is. Priority 10 is critical and priority 3 (a link preview, a scanner or an observe-mode token) is medium. See [Tokens](drops.md#cases-and-response).

**In the web app**, a case that holds Deception detections shows a **Deception** section: up to five hits with what happened (layer and class), when, the endpoint (or "No endpoint (token)"), the policy or the token's label, the process, user and signer, whether the hit was in observe mode, and links to the hit and the decoy or token in the Deception page.

Test hits are reported under `__deception-test`. `ext-cases` ignores categories that start with `__`, so tests never open a case.

## Respond to a hit

The extension detects and reports. It never isolates a host, tags a sensor or starts anything on its own. How to respond is your decision, written as your own D&R rule: explicit, in your infrastructure as code, and yours to change. Deploy it like any other rule (for example with `limacharlie dr set` or Git Sync), to every tenant that should respond the same way. Give it a name that does not start with `deception-`, the prefix of the extension's own rules (the example uses `isolate-on-deception-hit`).

Write a response rule on the [host copy](#the-host-copy-deception_host_hit), `deception_host_hit`: it is on the host's own sensor, so an action acts on the host. The example below isolates a host on a live hit seen on that host, and leaves out what should not take a machine off the network:

```yaml
detect:
  target: edr
  event: deception_host_hit
  op: and
  rules:
    # The copy on the host, not the original on the extension's adapter.
    - op: exists
      path: routing/src_sid
    # Live only: an observe-mode policy is still being tuned.
    - op: is
      path: event/mode
      value: live
    - op: is
      path: event/synthetic
      value: false
    - op: is
      path: event/on_host
      value: true
    # A deletion is more often a cleanup than an attack.
    - op: is
      not: true
      path: event/layer
      value: delete
    - op: is
      not: true
      path: event/classification
      value: scanner-likely
    - op: is
      not: true
      path: event/classification
      value: sanctioned-agent-touched-decoy
    # Once per host: the response below tags it.
    - op: is tagged
      not: true
      tag: deception-isolated
respond:
  - action: report
    name: isolate-on-deception-hit
  # At most 5 hosts an hour across the organization: the tag and the
  # isolation stop together at the cap.
  - action: add tag
    tag: deception-isolated
    ttl: 604800
    suppression:
      is_global: true
      max_count: 5
      period: 1h
      keys:
        - isolate-on-deception-hit-tag
  - action: isolate network
    suppression:
      is_global: true
      max_count: 5
      period: 1h
      keys:
        - isolate-on-deception-hit
```

How it reads:

- **Only what the host itself saw.** A host copy exists only for a hit on the decoy's own sensor's evidence. A decoy credential used against the collector, a sign-in with a decoy account, and a token hit have no host copy, so this rule never isolates a machine because of a network address (NAT, DHCP, VPNs and cloud egress put one address on many machines). Those hits still raise their priority 10 detection.
- **Not test traffic.** A test hit is `synthetic` and has no host copy; the `synthetic` condition is a second guard.
- **Live hits.** `mode: observe` is the tuning period of a policy (see [Observe mode](configuration.md#observe-mode)); leave it out until the policy is live. A token hit and a context hit (an on-host touch under a policy's [`alert_on: use_only`](configuration.md#alert-on-use-only)) never reach this rule.
- **A cap per period.** The same `suppression` on `add tag` and `isolate network` lets at most 5 hosts be tagged and isolated per hour in the organization (`is_global: true`). Past it the `isolate-on-deception-hit` detection is still reported, but the host is neither tagged nor isolated, so the next hit on it after the hour isolates it. Check the sensor's isolation state (or the tag) to see whether a reported host was isolated. See [Suppression](../../../../8-reference/response-actions.md#suppression).
- **Once per host.** The tag `deception-isolated` (7 days), put on only together with the isolation, keeps a burst of reads, or a [duplicate delivery](#delivery), from isolating the host again: a repeat no longer matches the rule, so it does not count toward the organization-wide cap either. Remove the tag when you release the host.

Adapt it: add `- op: is tagged` with your own `vip` or `server` tag to scope it, change the cap, respond to `classification` `ai-agent-likely` or `human-likely` only, or replace the isolation with `start ai agent` for an AI triage or with a ticket or a notification. The fields you can match on are those of [`deception_hit`](#the-deception_hit-event), plus `host_sid`. Generate and check your own rules with the CLI:

```bash
limacharlie ai generate-response --description "isolate the sensor, at most 5 per hour across the organization" --oid "$OID" --output yaml
limacharlie dr validate --detect detect.yaml --respond respond.yaml --oid "$OID"
limacharlie dr test --input-file rule.yaml --events events.json --oid "$OID" --output yaml
```

Before isolating on your own production tenants, run the rule with only the `report` action for a while to see what it would have isolated.

## Test-fire

Test-fire checks that each read, modify and use alert path works, on demand with `test_fire` (the console's **Run self-check**) and automatically each day, without ever hiding a real attack. The console calls it the self-check: a background check that never decides a status, so a tenant reads **Protected** or **Working** without it (see [The self-check](board.md#the-self-check)). It does not exercise deletion: a test touches a test decoy to read, modify and use it, never to delete it. The `deception-alert-decoy-deleted` rule gets only the [rule integrity](decoys.md#rule-integrity) check, which marks the delete layer `broken` if the rule is missing or disabled.

!!! warning "What test-fire does not prove"
    A test hit is synthetic, so it matches only the `deception-test` rule, which reports under `__deception-test`. Test-fire therefore checks the extension's detection path, from the decoy to a detection. It does **not** prove that the real-alert rules (`deception-alert` and the others), cases or your response rules work. A test never opens a case and has no host copy, so no response rule acts on it. To check those, review your rules and the case integration yourself (`limacharlie dr test` runs a rule against sample events).

- **Test decoys only.** Each policy gets its own test-only decoys, recorded as test instances. A real decoy is never fired, so a hit on a real decoy is always real.
- **Bound to a run the extension started.** A hit on a test decoy counts as a test only when it matches a run the extension started, within the run's 5-minute window, from the process the extension tasked on that sensor. Sign-in tests never send real failed sign-ins to your tenant.
- **Anything unmatched is real.** A hit on a test decoy that matches no run is a real `deception_hit`: it covers an attacker who found the test file. The [reader allowlist](configuration.md#reader-allowlist) still applies, as on a real decoy.
- **Tests never open cases or act.** Test hits are marked `synthetic`, reported under `__deception-test`, skipped by `ext-cases`, and never sent as a host copy.
- **An uncertain test hit is a warning.** If a hit on a test decoy during a run cannot be tied to that run for certain, the extension sends a [`deception_coverage_warning`](#the-deception_coverage_warning-event) instead of an alert, so no response rule acts on it.
- **Failed tests show up.** If a run produces no detection, `coverage` marks the path not proven on that run's host, and the board's [self-check](board.md#the-self-check) counts a problem. This never changes a status or the verdict. A token form's failed test is different: the form is broken.
- **New test decoys wait for their rules.** A read or modify test runs only once the test decoy's sensor has carried the template's [tag](decoys.md#per-host-watch-rules) for 10 minutes. The use test runs at once.
- **Tokens are tested too.** One hidden test token per form your organization uses is fired each day, and `test_fire` with `drop_id` fires one token now. See [Testing and coverage](drops.md#testing-and-coverage).

**When the result is final.** A run whose detection comes back is final at once. A run with no detection is final about an hour after it starts. Until then `list_test_runs` shows it as `pending` with the time its outcome is due (`expected_final_at`). Test detections never appear in the detection list or in outputs, so read the outcome with `list_test_runs` and `coverage`.

## The `deception_coverage_warning` event

`deception_coverage_warning` is sent in one case: a hit on a test decoy during a test run that the extension cannot tie to that run for certain. It has no host copy. The shipped `deception-coverage-warning` rule reports it as a priority 3 detection named `deception.coverage`, which opens a medium case if `ext-cases` ingests your detections. `list_hits` lists it (filter with `event_type`). It is not sent when a log source goes quiet or an alert path breaks: a broken path shows in `coverage` and on the [board](board.md#statuses).

## Alert latency

- Entra ID and Okta sign-in logs are not real time and add their own delay to phantom account hits.
- A file read that happens while the extension is placing, verifying or removing that same decoy is held while the extension rules out its own activity. That normally takes seconds. When it cannot be confirmed quickly it takes about 40 minutes, and longer under a backlog. Reads of decoys the extension is not working on are not delayed.
- A host's first decoy of a template is watched for reads and modifications once the sensor reloads its rules, up to 5 minutes later (see [Per-host watch rules](decoys.md#per-host-watch-rules)). Use alerts are not affected.
- In an extreme burst of file activity on a host, the sensor's file collector can drop records, so a decoy read can be missed. Linux sensors keep the reads of a limited number of watched files out of this; Windows and macOS sensors do not (see [Known limitations](limitations.md#sensors-and-platforms)).
