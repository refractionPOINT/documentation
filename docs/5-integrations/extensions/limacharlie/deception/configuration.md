# Deception: Configuration

Everything you can change lives in one record: the `ext-deception` record in the `extension_config` [Config Hive](../../../../7-administration/config-hive/index.md). It is a normal hive record, so you can read it, edit it, version it and sync it with Git Sync or your infrastructure-as-code like any other extension configuration. See [Using Extensions](../../using-extensions.md).

Everything that decides what alerts is in this record: policies, templates, observe mode, approved readers and declared tokens. The extension keeps no learned state that changes what alerts. Only the generated decoy instances and their secrets are kept out of the record. They live in the extension's own store, and no request returns a secret value of a decoy placed on a host.

```bash
limacharlie deception config get --output yaml --oid "$OID" > ext-deception.yaml
limacharlie deception config set --input-file ext-deception.yaml --oid "$OID"
```

`config get` prints the whole record: the configuration under `data`, its metadata and its etag. Edit `data` and give the file back to `config set`: the etag makes the save a compare-and-set, refused without overwriting anything if someone saved the record since you read it. `config set` also takes a file holding only the configuration (`schema_version`, `policies`, `templates`, ...). These commands are in the LimaCharlie CLI from version 5.15.0; with an older CLI, use `limacharlie extension config-get --name ext-deception` and `limacharlie extension config-set --name ext-deception --input-file <file>`.

You can also edit the record in the web app: the **Policies** tab edits policies (a policy's mode is in the policy editor), the **Templates** tab edits templates and copies them from the Template library, and the **Settings** tab edits the reader allowlists and link previews, and copies the whole record as YAML with the CLI lines that apply it. A save from the web app keeps every field the page does not show (`schema_version`, `key_sources`, `drops`, `custom_domains`, and any field a newer release adds). Tokens made in the **Tokens** tab are not part of the record; tokens you declare under `drops` are. The extension validates a save the same way, and a save that conflicts with a newer version is refused without overwriting it.

## Enabling the configuration record

The extension reads your configuration from the record named `ext-deception`. The platform gives an extension an empty configuration when that record is disabled.

- `limacharlie deception config set` creates a new record enabled (`--disabled` creates it disabled). With a file holding only the configuration, an existing record keeps its metadata. With a whole record (a top-level `data` key, as `config get` prints it), its `usr_mtd` replaces the stored metadata. `--enabled` and `--disabled` win over both.
- `limacharlie extension config-set`, and the generic `hive set`, create a new record disabled unless its `usr_mtd.enabled` says otherwise; an existing record keeps its metadata when the file has no `usr_mtd`.

Enable a disabled record once:

```bash
limacharlie deception config enable --oid "$OID"
# or, with any CLI version:
limacharlie hive enable --hive-name extension_config --key ext-deception --oid "$OID"
```

Or enable it in the same `config-set`, by putting the record under a top-level `data` key and `usr_mtd` beside it:

```yaml
data:
  schema_version: 1
  templates: []
  policies: []
usr_mtd:
  enabled: true
```

The CLI treats a file with a top-level `data` key as a whole hive record, `usr_mtd` included. A file without it is stored as the record's data, and a `usr_mtd` key in it fails validation like any other unknown field.

While the record is disabled:

- `plan`, `deploy`, `verify`, `rotate`, `remove`, `test_fire`, `list_test_paths`, `coverage` and the token requests (and `list` or `list_hosts` with a `policy` filter) refuse with "the ext-deception configuration is disabled" (the full list is in [Requests](requests.md)).
- Hits on decoys already planted are still judged and alerted.
- No decoy is retired. A disabled or unreadable record is never read as "you removed everything".

The extension never writes this record, so it never enables it for you. The web app shows a banner with **Enable configuration** to anyone who can read and write the record (`ext.conf.get` and `ext.conf.set`).

## Validation

The extension validates the whole record when it is saved, including each template's `spec`, and rejects it with errors that name the field (for example `templates[3].spec.file_name: required`). Unknown fields are rejected too.

If a stored policy or template cannot be used anyway (for example one written for a newer format), the extension skips it and reports the field and the reason in the `warnings` of `plan` and in `coverage`. Its decoys already in place stay as they are. The extension never removes what it does not understand, and never rewrites your record.

A record that cannot be saved is refused with the code `invalid_config` at the end of its message (see [Errors and refusal codes](requests.md#errors-and-refusal-codes)).

Limits: 100 policies, 300 templates, 20 custom domains, 200 reader allowlist entries per list (at most 8 of them Lookup references), 10,000 `drops` entries, 50 `drop_preview_match` entries. The record is capped at 1 MB by the hive. Names are lowercase letters, digits, `.`, `_` and `-`, 1 to 64 characters, starting with a letter or digit. Template tags follow the same pattern, up to 32 characters, at most 16 per template.

## Top-level fields

| Field | Meaning |
| --- | --- |
| `schema_version` | Version of the record format. Currently `1`. Required. A newer value than the extension supports makes requests fail (see [Validation](#validation)). |
| `policies` | Which templates go on which sensors, and how their hits alert. |
| `templates` | The decoys you use. |
| `reader_allowlist` | Approved readers of decoys, applied to every policy. See [Reader allowlist](#reader-allowlist). |
| `drops` | Tokens declared as code. See [Declare tokens in the configuration](drops.md#declare-tokens-in-the-configuration). |
| `drop_preview_match` | What fetches your tokens with no person behind it (a mail gateway, a chat unfurler). See [Link previews](drops.md#link-previews-and-mail-scanners). |
| `custom_domains` | Accepted and stored, but no decoy uses it: hostnames and links are always under LimaCharlie-operated decoy domains. Each entry is a subdomain you control (at least three labels, no wildcard). |
| `key_sources` | Must be empty. |

## Policies

A policy decides which sensors get which templates.

```yaml
policies:
  - schema_version: 1
    name: linux-servers
    enabled: true
    targeting:
      tags: [prod]            # all must be present
      platforms: [linux]      # any of: windows, linux, macos
      sids: []                # explicit sensors, at most 500
    templates:
      select_tags: [credentials]   # every template in this record with one of these tags
      names: [mcp-config-ops]      # plus these, by name
    setup_on_new_sensors: true
    mode: observe                         # live (default) or observe
    alert_on: read_and_use                # read_and_use (default) or use_only
    reader_allowlist: []
```

| Field | Meaning |
| --- | --- |
| `name` | Unique. Required. |
| `enabled` | A disabled policy places nothing and gives its decoys no allowlist and no mode. At the next daily run, its decoys are retired on every sensor that no other enabled policy selecting the same template targets, and handed to the first such policy in the record on the others (see [When a policy is deleted or disabled](#when-a-policy-is-deleted-or-disabled)). Until then, only use hits reach them. |
| `targeting` | `tags`, `platforms` and `sids` combine. At least one must be set: an empty targeting would match every sensor and is rejected. |
| `templates` | `select_tags` and `names`; at least one required. Only templates in this same record are selectable. The default library is outside it. |
| `setup_on_new_sensors` | Place decoys when a matching sensor first connects. |
| `mode` | `live` (default) or `observe`. See [Observe mode](#observe-mode). |
| `alert_on` | `read_and_use` (default) or `use_only`. See [Alert on use only](#alert-on-use-only). |
| `reader_allowlist` | Approved readers for this policy's decoys, in addition to the organization-wide list. |
| `dc_logon_collection` | Accepted and ignored. Leave it `false`. |

An invalid `mode` or `alert_on` value skips the policy, with a problem naming the field in `plan`.

`responses`, `isolation_cap_per_hour` and `observe_until` are no longer accepted. A save that sets one is refused with `responses_removed` or `observe_until_removed`, naming the field. A record already stored with one keeps working, with the key ignored.

A policy has no response setting: the extension takes no action on a hit. Respond with your own D&R rule, see [Respond to a hit](detections.md#respond-to-a-hit).

A policy that names a template that does not exist, or a tag no template carries, is rejected when you save the record.

Policies that target the same sensor and select the same template share one decoy. The policy that placed it owns it and supplies its settings (allowlist, mode and `alert_on`). When several policies could place it, the first one in the order of the record does. If the owning policy is disabled or removed, the decoy is handed to another policy at the next daily run, or retired (see [When a policy is deleted or disabled](#when-a-policy-is-deleted-or-disabled)). Until that run, hits on it are judged with the defaults (`live`, `read_and_use`) and the organization-wide allowlist only. A sensor that stops matching the targeting of a policy that still owns its decoys (for example it loses a targeting tag) keeps them, and they stay fully watched: remove them with `remove` and `sid` if you no longer want them there.

### When a policy is deleted or disabled

The [daily run](operations.md#the-daily-run) judges each live (planned, placed or verified) decoy by the policy that owns it and the template it carries. When that policy is deleted, renamed, disabled, or no longer selects the template:

- **No other enabled policy that selects the template targets the decoy's sensor.** The decoy is retired and removed from the host.
- **One does.** The decoy is handed over, not replaced: its owner becomes the first such policy in the order of the record, and it keeps its file, path and secrets. A sensor holds one decoy per template, so retiring it would only have the other policy plant a new one at a new path. From then on the new owner's allowlist, mode and `alert_on` judge its hits.

A hand-over is a move, not a loan. Re-enabling a disabled policy does not take back the decoys handed over while it was disabled. To give them back, [`rotate`](requests.md#verify-rotate-and-remove) the template under the policy that holds them now, and put the policy that should own them first in the record, so the replacement is planned for it.

Until the next daily run, which can be up to a day after the change, the decoys keep the old owner's name and their hits are judged as described above. [`remove`, `verify`, `list` and `list_hosts`](requests.md#verify-rotate-and-remove) accept the name of a policy that is gone during that time.

The same holds apply as for any retirement: nothing is retired or handed over while the record is disabled or a policy or template record could not be read, a decoy whose removal was already asked for is not handed over, and the daily run retires a bounded batch and finishes the rest the next day. A decoy still being placed is handed over at the daily run, or retired at the first daily run after it is placed. Test decoys are never handed over: they keep their own retirement rule.

### Which policy's settings apply to a hit

A hit follows the policy that placed its decoy, by name, and nothing else:

- That policy's `reader_allowlist` and `mode` apply, plus the organization-wide `reader_allowlist`. Another policy that also selects the template, or also targets the host, lends the hit nothing: its allowlist does not approve the read and its mode does not change it.
- A disabled policy, or one no longer in the record, contributes no allowlist and no mode (its decoys are live) until the daily run [retires or hands over](#when-a-policy-is-deleted-or-disabled) its decoys.
- So, in infrastructure as code: to approve a reader for every decoy whatever placed it, put it in the organization-wide list. To observe a rollout, set `mode: observe` on the policy that places those decoys.

## Templates

A template is one concrete decoy.

```yaml
templates:
  - schema_version: 1
    kind: file
    kind_version: 1
    name: kubeconfig-backup
    tags: [credentials, kubernetes, linux, macos]
    description: Old kubeconfig for a "prod" cluster, left next to the real one. The server is a fake Kubernetes API on the hit collector.
    enabled: true
    spec:
      platforms: [linux, macos]
      requires_packages: [kubectl, kubernetes-client, kubernetes-cli]
      requires_files: [kubectl]
      file_name: '{{vocab "kubeconfig_backup"}}'
      directories:
        default: ["~/.kube"]
        linux-server: ["/root/.kube"]
      alerts: [read, use]
      secrets:
        - {name: token, type: bearer_token, style: jwt}
      content: |
        apiVersion: v1
        kind: Config
        clusters:
        - cluster:
            server: https://{{collector "k8s_api"}}
          name: {{vocab "k8s_cluster"}}
        contexts:
        - context:
            cluster: {{vocab "k8s_cluster"}}
            user: {{vocab "k8s_user"}}
          name: {{vocab "k8s_cluster"}}-{{vocab "k8s_user"}}
        current-context: {{vocab "k8s_cluster"}}-{{vocab "k8s_user"}}
        users:
        - name: {{vocab "k8s_user"}}
          user:
            token: {{secret "token"}}
```

This is the complete `kubeconfig-backup` library template. Every name written in the file (cluster, user) is a `{{vocab "..."}}` entry, generated once per organization, so the file reads differently in every organization.

`schema_version` on a template or policy is the version of the record format. `kind_version` is the version of that kind's `spec` schema. They change independently. A newer version on a template or policy than the extension knows causes that record to be skipped with a warning, not guessed at. Run `list_kinds` for each kind's schema.

### `file` spec

| Field | Meaning |
| --- | --- |
| `platforms` | `windows`, `linux`, `macos`. At least one. |
| `requires_packages`, `requires_files` | Plant only where one of the named packages is installed or one of the named binaries is found. Empty means every host. |
| `file_name` | A generated name (`{{vocab "key"}}`) or, for Windows only, a fixed name under a generated folder. |
| `directories` | Keyed by `default`, `windows`, `linux`, `macos`, `linux-server`. `~` is the user's home. Never a tool's default path. A folder with a fixed name must already exist on the host. A folder with a generated name (taken from a vocabulary entry) is created by the extension and removed again with its last decoy; the extension never creates a tool's default folder such as `~/.aws`. See [File names and paths](decoys.md#file-names-and-paths). |
| `alerts` | `read`, `use`, or both. `use` needs at least one secret in the file. Only the alerts listed here raise a hit: a decoy whose template leaves out `use` raises nothing when its secret is used, and one that leaves out `read` raises nothing when the file is read, changed or deleted. The template's current `alerts` decide, so adding `use` to a template makes its decoys already on hosts alert on use, with no redeployment. |
| `secrets` | Up to 12. Each has a `name`, a `type` (`bearer_token`, `url_token`, `aws_access_key`, `password`, `username`) and for tokens an optional `style` (`jwt`, `hex40`, `hex32`, `b62_40`, `vault`, `npm`, `git_pat`, `anthropic` for an Anthropic API key, `openai_proj` for an OpenAI project key). Every secret must be used in `content`. |
| `content` | A restricted Go template, at most 32 KB. Functions: `secret`, `aws_secret`, `collector`, `vocab`, `home`, `user`, `hostname`, `domain`, `guid`, `uuid`, `timestamp`, `hex16`, `hex32`, the wallet values `seed_phrase`, `electrum_wallet` and `eth_address`, the helpers `b64`, `lower`, `upper`, `urlquery`, `printf` and `bytelen`, and the escapers `xml`, `json`, `csv` and `ini`. |
| `mode` | POSIX mode as four digits, default `0600`. |
| `mtime_days_min`, `mtime_days_max` | Backdate the file so it looks like a leftover. Default 30 to 400 days. |
| `max_users` | User homes per host, 1 to 3, default 1. |
| `line_endings` | `lf` (default) or `crlf`. |
| `windows_attributes` | Windows only: `folder` and `file`, each a list of `hidden` and `system`, the attributes to set. Folder attributes apply only to folders the extension created. `readonly` is refused: the extension could no longer test or remove the decoy. |

Content must not mention `limacharlie`. A template is checked by rendering it once at write time. Write your own templates the same way as the library ones: take every name you put in or on a file from `{{vocab "..."}}` rather than typing a fixed word, because a fixed word is the same in every organization that copies it.

The `hostname` kind adds `form` (`registry` or `internal`), `hosts` and `zone` (`resolved`, the default, or `unresolved`: names that answer "does not exist", used by `win-desktop-ini-folder` so that Windows stops at the lookup and never connects), and holds a `file` spec for the file that names the hosts. `hosts` lists up to 4 names of your choice (default `host`), and the file's `content` writes each one with `{{decoy_host "name"}}`, which becomes a decoy host name. That `file` spec takes no `secrets`, and its `alerts` is `[read]` or empty, because the use alert is always on. The `document` kind takes the `file` placement fields (`platforms`, `file_name`, `directories`, `alerts`, `mode`, `mtime_days_*`, `max_users`) and, instead of `content`, a `document` block: `format` (`docx` or `svg`), `title`, `lines` (1 to 20) and optionally `link_text`, `author` and `company`. A document's default `mode` is `0644`. Each of those text fields is a template limited to `vocab`, `user`, `hostname`, `guid` and `timestamp` (not `domain`, `collector` or `home`). `alerts` must include `use` (`[use]` or `[read, use]`), because a document always carries its beacon. The file name must end in the format's extension. Its `use` layer is the document being opened, or its link followed (see [Documents](drops.md#documents) for which viewers fire). The `phantom_account` kind adds `form` (`upn` or `ad`), `source` (`any`, `entra`, `okta`, UPN form only), `upn_domain`, `ad_domain` and a `file` spec; its content uses `{{account}}` (the full sign-in name), `{{account_name}}` and `{{password}}`. `upn_domain` is used when it is one of your organization's known sign-in domains, or when none is known. Otherwise a known domain is used. Copy these from the default library, or read the schema from `list_kinds`. The library is built into the extension and ships with each release. A template you copy from it is stored in your configuration and is yours to edit: a later release does not change your copy, and the library itself is never changed. In the web app, **Templates** > **Add from library** copies templates for you, and the template viewer and editor edit your own templates as a form or as JSON. Library templates are read-only in the editor: customize a copy.

The `internal` hostname form and the `ad` phantom-account form are accepted but not available: nothing is placed for them. Use the `registry` hostname form and the `upn` phantom-account form.

## Observe mode

Indexers, antivirus and backup agents open files, and some of them will open your decoys. Observe mode lets you roll a policy out, see who reads its decoys, and approve the benign readers before those reads page anyone.

```yaml
policies:
  - schema_version: 1
    name: workstations
    enabled: true
    mode: observe
    targeting: {tags: [workstation]}
    templates: {select_tags: [credentials]}
```

- **Reads and modifications.** In observe mode, an on-host read or modification of one of the policy's decoys by a reader no allowlist approves is still a `deception_hit`, with `mode: observe`, and is recorded. The shipped `deception-alert-observe` rule reports it at priority 2: `ext-cases` files it as a low-severity case, and a critical hit on the same host joins that case and raises it. The shipped `deception-alert` rule leaves observe hits out. Your own response rules see `mode: observe` on the event and its [host copy](detections.md#the-host-copy-deception_host_hit); the [example rule](detections.md#respond-to-a-hit) leaves them out. An analyst can still isolate or tag the host by hand.
- **A use is never observed.** A decoy credential, link or host name being used means someone extracted it and acted on it, which no indexer or backup agent does. A use alerts at full priority in either mode. So does a copied decoy (seen on another sensor) and a read of a test decoy that no test run claims, by a reader no allowlist approves.
- **Nothing is dropped and nothing is learned.** Observe mode only lowers the priority of reads and modifications while the policy is in it. The extension never decides on its own that a reader is benign: you approve readers in the `reader_allowlist`.
- **Going live.** A policy stays in observe until you set `mode: live` in your configuration. Nothing changes the mode by itself. `plan` lists the policies that observe.
- **The shipped rules must be current.** Observe hits are told apart by the shipped rules. If your `deception-alert`, `deception-alert-observe` or `deception-alert-sanctioned-agent` rule is missing or older than the release's, `plan` warns while a policy observes: an older `deception-alert` reports observe hits at priority 10. Install the current ones with `deploy` and `apply_pack` (see [Upgrading](operations.md#upgrading)).

Tokens have an observe mode of their own, at priority 3: see [Observe mode for tokens](drops.md#observe-mode-for-tokens).

## Alert on use only

A read of a decoy file on its own host is sometimes benign: an indexer, a backup agent, an antivirus, a person browsing a folder. A use of a decoy is not: the planted key sent to AWS, a link followed, a sign-in tried with a phantom account. A policy can alert on uses only:

```yaml
policies:
  - schema_version: 1
    name: workstations
    enabled: true
    alert_on: use_only
    targeting: {tags: [workstation]}
    templates: {select_tags: [credentials]}
```

- Under `use_only`, a read, modification or deletion of the policy's decoy on its own host is recorded as a hit with `mode: context`, and raises no detection and no case. It is there for the investigation: `list_hits` with `mode: context`, and `list_readers`.
- Every use still alerts, wherever it is seen, and so does a copy of a decoy found on another sensor. Approved readers stay approved. Observe mode changes nothing on a use-only policy.
- `coverage` marks the policy's read, modify and delete paths as context only: they are not alert paths and are not tested. `plan` names each template of the policy that has no use alert, since its decoys would alert on nothing. `list_kinds` says which templates alert on use (`library_alerts` for the library, `template_alerts` for yours).
- **Choosing.** `use_only` gives fewer alerts and later warning: an attacker who reads a decoy and never uses it raises no alert. Use it for broad workstation fleets where reads are noisy, and keep `read_and_use` for servers and admin hosts, where any read of a decoy is suspicious.

## Reader allowlist

An allowlist entry approves a reader of decoys. It is never matched by process name alone:

```yaml
reader_allowlist:
  - platform: windows
    image_path: 'C:\Windows\System32\SearchProtocolHost.exe'
    match: path
    user: 'NT AUTHORITY\SYSTEM'
    comment: Windows Search
  - platform: linux
    image_path: /usr/libexec/tracker-miner-fs-3
    match: path
    comment: GNOME desktop indexer
```

- `image_path` is a full absolute path with no wildcards. The one exception is the installation folder of a listed [macOS security scanner](#macos-security-scanners).
- A Windows entry is either `match: path`, for a program in `System32` or `SysWOW64` (see [Windows program paths](#windows-program-paths)), or the code `signer`, written the way LimaCharlie renders a certificate subject. A Windows file read names its reader by path and user, with no signer, so a `signer` entry approves no file read today, even when it holds the signer a `CODE_IDENTITY` event shows for that program. A macOS entry is a `match: path` entry: a macOS read names its reader by path only, with no signer, so a `signer` entry approves no macOS reader (see [macOS program paths](#macos-program-paths)).
- A Linux entry is either `match: path` or the image's SHA-256 in `file_hash` (Linux has no code signer). No Linux event carries the image's hash, so a `file_hash` entry approves no Linux read today: use `match: path`.
- `match: path` ([Windows program paths](#windows-program-paths) and [macOS program paths](#macos-program-paths) have their own rules, and the rest of this bullet and the next are the Linux rule) approves a program by its exact path (on Linux, case-sensitive), with no hash and no `signer`. The program must be in a root-owned system folder (`/usr/bin`, `/usr/sbin`, `/usr/libexec`, `/usr/lib`, `/usr/lib32`, `/usr/lib64`, `/bin`, `/sbin`, `/lib`, `/lib32`, `/lib64`, or inside a vendor's folder: `/opt/<vendor>/…/<program>`), written in canonical form (no `.`, `..`, `//` or trailing `/`, at most 255 characters), and it must not be a shell, an interpreter, the dynamic loader, a program runner, a browser or editor, a file or web server, or a general-purpose tool: the entry approves every run of the program, by anyone. `user` may narrow it; `package` and `ancestry` are refused. It matches only a read whose file event names the reader, never a process the sensor reports in a container, and only on hosts whose sensor release reports the reading process.
- A path entry trusts the path the sensor reports. A local user can sometimes make their own program report an approved path (with user-space mounts, or user namespaces where ordinary users may create them), and code injected into an approved program is approved with it. Approve only programs you would trust with the file. A program that reads files named on its command line, such as a backup tool, should carry a `user`. For a path under `/opt`, make sure the program and every folder above it are root-owned and not writable by group, others or the vendor's service account.
- A shared interpreter (Python, Node, a shell, PowerShell and similar) is only approved when you also set `user` and `ancestry`, the image paths of at least one required ancestor (the service that launches it). An ancestry entry may not itself be a shared interpreter.
- `package` (Linux), `user` and `ancestry` narrow the match further. Every field you set must match.
- A field missing from the observed event never matches, so unknown data fails toward alerting.

In the web app, **Settings** > **Reader allowlists** lists every entry of the organization's list or of one policy's (choose it in **Allowlist**), and adds, edits and removes them, with the checks above made before the save.

The organization-wide `reader_allowlist` applies to every decoy. A policy's `reader_allowlist` applies to the decoys that policy placed (see [Which policy's settings apply to a hit](#which-policys-settings-apply-to-a-hit)).

An approved reader's read or modification is dropped, in either mode, and never becomes a hit. A decoy **use** is never dropped by the allowlist.

**An entry can only match what the event names.** Sensor file events carry the acting process's path and user, but no signer or hash, so a reader is approved by its path (`match: path`); on Linux only when the file event names it. On Windows that covers programs in `System32` and `SysWOW64`: a program anywhere else, such as Microsoft Defender or a backup agent, needs a `signer` entry, and its file reads keep alerting until the event names the signer. Reads that carry nothing an entry can match cannot be approved by any entry: they keep alerting, and `list_readers` shows them with the reason (`not_approvable_reason`). A plain file-read event that names no process at all is never approvable.

### Windows program paths

A Windows entry with `match: path` approves a Windows program by its path, ignoring case:

```yaml
reader_allowlist:
  - platform: windows
    image_path: 'C:\Windows\System32\SearchProtocolHost.exe'
    match: path
    user: 'NT AUTHORITY\SYSTEM'
    comment: Windows Search
```

- The program must be an `.exe` directly in `C:\Windows\System32` or `C:\Windows\SysWOW64`, where writing takes administrator rights. Subfolders are refused, because users can write to some of them, and so are other drives. The file name holds only letters, digits and `. _ + -` (no space).
- **Set `user`** to the account the program runs as. Anyone can start a System32 program under their own account and control it, and without `user` those reads are approved too. Windows Search reads files as `NT AUTHORITY\SYSTEM`. The name is compared, ignoring case, with the one the sensor reports: if Windows names the account differently on your hosts, use the `user` shown on the hit.
- `signer`, `file_hash`, `package` and `ancestry` are refused with `match: path`.
- A program is refused when it is a shell or interpreter (`cmd.exe`, `rundll32.exe`), when it hosts or starts other code (`svchost.exe`, `dllhost.exe`, `mmc.exe`), or when it reads, copies, searches or sends a file a user names (`findstr.exe`, `certutil.exe`, `robocopy.exe`, `notepad.exe`). Approve only a program that reads files on its own, such as an indexer.
- Windows Search is in the [starter list](#starter-list-of-benign-readers). For a Windows reader whose event names no signer, `list_readers` offers a ready path entry only when the starter list holds that path. Otherwise it says why, and you write the entry by hand.

A Windows path entry trusts the path and user the sensor reports. It does not cover an administrator on the host.

### macOS program paths

A macOS entry sets `match: path` and approves an Apple program by its exact path, ignoring case:

```yaml
reader_allowlist:
  - platform: macos
    image_path: /System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/Metadata.framework/Versions/A/Support/mds
    match: path
    comment: Spotlight metadata server
```

- The program must be on the **sealed system volume**: under `/System/`, `/usr/` or `/sbin/`. Since macOS 11 that volume is read-only and sealed, and System Integrity Protection keeps it read-only even for root, so nobody can replace an approved program while SIP is on. On macOS 10.15 the volume is read-only but not sealed, and on 10.14 there is no separate system volume: on those, only root can place a program under an approved path.
- These folders look like part of the system volume but belong to the writable Data volume, and are refused: `/usr/local`, `/usr/libexec/cups`, `/usr/share/snmp`, `/System/Library/Caches`, `/System/Library/Assets`, `/System/Library/AssetsV2`, `/System/Library/PreinstalledAssets`, `/System/Library/PreinstalledAssetsV2`, `/System/Library/Speech`, `/System/Library/CoreServices/CoreTypes.bundle/Contents/Library`, `/System/Volumes` and `/System/Cryptexes`. `/bin` and `/usr/bin` are refused too: they hold the shells and commands people run, and Xcode's shims, which run a tool of the caller's choosing.
- The path is written in canonical form (no `.`, `..`, `//` or trailing `/`), at most 255 characters and 32 parts, with only letters, digits and `/ . _ + @ ~ -` (so no space). `user` may narrow the entry. `signer`, `file_hash`, `package` and `ancestry` are refused.
- A program is refused when it runs another program of the caller's choosing (for example `xpcproxy`, `launchd`, `cron`, `sandbox-exec`, `xcrun`, the Java command stubs), when it is a tool or app that reads, prints, copies, opens or sends a file a user names (for example `mdimport`, `mdfind`, `open`, `qlmanage`, `Finder`, `TextEdit`, `Preview`), when it is a shell or interpreter, or when it is an app extension (`.appex`) or a Quick Look service. The entry approves every run of the program, by anyone, so approve only an Apple program that reads files on its own and reads no file a user names, such as an indexer or a backup agent.
- Apple's indexer, Spotlight, is in the [starter list](#starter-list-of-benign-readers). `list_readers` offers a ready entry for a macOS reader only when the starter list holds that path (ignoring case; the paths were observed on macOS 26.6.2: another macOS version may report another path, and that row gets no ready entry), the reader is not in a container, and the path passes the rules above. Otherwise it says why, and you write the entry by hand.

A macOS path entry trusts the path the sensor reports, like a Linux one, with these limits. It does not cover a Mac with SIP turned off, root, or code an approved program loads by design. In particular a Spotlight importer plugin, whether an app's or a user's own in `~/Library/Spotlight`, runs inside `mdworker_shared` and reads as it. A user can install an importer that reads a decoy inside the approved worker and stores its text as metadata. Approve only `mds` and `mds_stores` if you want to rule that out. An approved indexer also does what it is asked to: `mdimport <file>` makes Spotlight read a file now, and `mdfind` searches its index by content.

#### macOS security scanners

A security product's scanner on macOS runs as a system extension, from a folder that macOS names with a new UUID each time the product is installed or updated. For a scanner on the [starter list](#starter-list-of-benign-readers) (today Sophos Endpoint's), the entry writes that folder as `*`, so one entry approves the scanner on every Mac and after every update:

```yaml
reader_allowlist:
  - platform: macos
    image_path: /Library/SystemExtensions/*/com.sophos.endpoint.scanextension.systemextension/Contents/MacOS/com.sophos.endpoint.scanextension
    match: path
    user: root
    comment: Sophos Endpoint scanner
```

Such a scanner opens new files as they are written, so it reads the decoys soon after they are planted. Until you approve it, those reads raise alerts like any other read, labelled [`system-likely`](detections.md#security-scanners). `list_readers` offers this entry for its reads. Any other program under `/Library/SystemExtensions` is refused, and so is `*` anywhere else in a path. The path does not prove who made the program: an administrator of the Mac can approve another developer's extension that uses the same identifier.

### Every approved read is recorded

An approved read or modification is recorded as a `deception_read_allowed` event in your own telemetry, through the extension's `ext-deception` adapter, at most once per reader, decoy and UTC day. No shipped rule matches it. Write your own rule if you want to count approved reads or alert on them.

```json
{
  "event_type": "deception_read_allowed",
  "event_id": "ra_…",
  "oid": "…", "decoy_id": "…", "kind": "file", "template": "aws-credentials-backup", "policy": "workstations",
  "layer": "read", "sid": "…", "hostname": "ws-17", "platform": "windows",
  "reader_key": "r_…",
  "process": {"image_path": "C:\\Windows\\System32\\SearchProtocolHost.exe", "user": "NT AUTHORITY\\SYSTEM"},
  "allowed_by": {"scope": "policy", "policy": "workstations", "index": 0, "comment": "Windows Search"},
  "day": "2026-11-20",
  "time": "2026-11-20T14:03:11.512Z"
}
```

`allowed_by` names the entry that approved the read: `scope` (`org` or `policy`), the policy, the entry's index and comment, and, for an entry from a Lookup, `lookup` and `record`. `test_decoy: true` is added when the decoy read is a policy's test decoy (outside any test run); the field is absent for a real decoy. The event never carries a command line or any decoy content.

### Find the readers: `list_readers`

Put a policy in observe mode, let it run, then call [`list_readers`](requests.md#list_readers). It returns one row per reader identity and policy, with its hit counts (observe and live), decoys and hosts, first and last seen, whether the current allowlist approves it and by which entry, and, when the identity has what an entry needs, an `allowlist_entry` you can paste as is. Entries that also constrain the user, package or ancestry show as `conditional`. Reads whose event named no process are one `unknown_process` group: they can never be approved.

### Share one list across organizations: Lookups

An allowlist entry, organization-wide or in a policy, can reference one of the organization's [Lookups](../../../../7-administration/config-hive/lookups.md) instead of naming a reader, so you keep one list of approved readers and reference it from every tenant's configuration:

```yaml
reader_allowlist:
  - lookup: mssp-approved-readers
    comment: shared approved readers
```

Each record of the Lookup is one allowlist entry in the same format as an inline one. The record key names it:

```yaml
# The Lookup's content
backup-agent-linux:
  platform: linux
  image_path: /opt/backup/bin/agent
  match: path
  comment: nightly backup, folder checked root-owned
windows-search:
  platform: windows
  image_path: C:\Windows\System32\SearchProtocolHost.exe
  match: path
  user: NT AUTHORITY\SYSTEM
```

- A reference sets `lookup` (letters, digits and `. _ : -`, starting with a letter or digit, up to 128 characters) and an optional `comment`, and nothing else. At most 8 references per allowlist, each Lookup once.
- Records are checked with the same rules as inline entries. An invalid record approves nothing (the read alerts), and `plan` lists it with the reason under `reader_lookups`. A Lookup written as a plain list of keys (`newline_content`) has no values, so none of its records is an entry.
- A Lookup that is missing, disabled, unreadable, over 1,000 records or 1 MiB, or that could not be read at that moment, approves nothing, and `plan` warns about it. Nothing is cut short: a Lookup over a bound is not used at all. A Lookup outage can therefore cause alerts on approved readers, never a missed one.
- An edit to a Lookup takes effect within a minute. `plan` always reads the Lookups as they are now.
- **Organizations subscribed before Lookup support need a re-key.** Reading a Lookup needs the `lookup.get` permission on the extension's API key, and an existing subscription keeps the key it was given. Until it is re-keyed, `plan` shows its Lookups as `unreadable` and they approve nothing. Re-key once:

    ```bash
    limacharlie extension rekey --name ext-deception --oid "$OID"
    ```

### Starter list of benign readers

`list_kinds` returns `benign_readers`, a starter list of well-known benign readers to copy into your `reader_allowlist`. It is never applied automatically. It holds Windows Search (`SearchIndexer.exe`, `SearchProtocolHost.exe`) as [program path entries](#windows-program-paths) for the `NT AUTHORITY\SYSTEM` account, Microsoft Defender (`MsMpEng.exe`, `MpCmdRun.exe`, whose path carries the platform version: take the exact path from `list_readers`; it needs a `signer` entry, which approves no file read today), and the Linux desktop indexers as `match: path` entries: the GNOME Tracker and LocalSearch miners (`/usr/libexec/tracker-miner-fs-3`, `/usr/libexec/localsearch-3`, `/usr/lib/localsearch-3`) and KDE Baloo (`baloo_file` and `baloo_file_extractor` at their distributions' paths). It also holds macOS Spotlight as [program path entries](#macos-program-paths), under `/System/Library/Frameworks/CoreServices.framework/Versions/A/Frameworks/Metadata.framework/Versions/A/Support/`: `mds` (the metadata server), `mds_stores` (the index store) and `mdworker_shared` (the importer worker). Spotlight reads the files of every indexed folder, the home folder included, so it reads the decoys planted there. It also holds the Sophos Endpoint scanner on macOS, for `root` (see [macOS security scanners](#macos-security-scanners)). These paths are the only path entries `list_readers` offers; an entry for any other program is written by hand. A Windows reader whose event does name a signer is offered a signer entry.

Approving `mdworker_shared` carries a risk the other two do not: importer plugins run inside it, a user-installed one included, and read as it (see [macOS program paths](#macos-program-paths)). Approve `mds` and `mds_stores` only if that matters to you.

OneDrive, Dropbox and backup agents are not in the list, because their signers or paths could not be verified: find them with `list_readers`.
