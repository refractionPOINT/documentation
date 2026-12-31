# Host Posture: Writing Rules

A [Host Posture](host-posture.md) rule is a YAML document in the `lc-posture/v1` language. It says what to read on a host (the **probes**), when the host has the problem (the **violation**), what to report (the **evidence**), and how to check the rule itself (the **tests**). The sensor runs the reads and evaluates the rule on the host. A rule only reads: it cannot name or choose a command to run, and it cannot change anything. The sensor does start processes of its own for a scan: its evaluator, `posture_eval`, as a separate process, and, where a rule needs them, fixed system tools (`rpm` for a `packages` probe on a host with an RPM database, and `fdesetup`, `socketfilterfw` and `profiles` for the macOS FileVault, firewall and MDM enrollment [catalog items](host-posture-rule-reference.md#macos)).

This page walks through writing one rule from start to finish. Two other pages go with it:

- [Rule language reference](host-posture-rule-reference.md): every field, probe, result shape, function, error reason and limit.
- [Rule examples](host-posture-rule-examples.md): seventeen complete, tested rules, one per probe type and pattern.

Every rule is equally trusted. A rule you write can do everything a rule of LimaCharlie's default pack can do, and the same safety rules apply to both: reads only, bounded in time and, on Linux and Windows, in memory, and a [deny list](host-posture-rule-reference.md#the-deny-list) that keeps secrets out of findings.

## Before you start

- **Sensors 5.4.4 or later.** Older sensors do not run rules from your hive correctly. Rules with a `yara` probe, or a `packages` probe on Windows, need sensor 5.4.5 or later, and the Windows policy checks of [CIS-style Windows policy checks](#cis-style-windows-policy-checks) need a sensor whose evaluator is 1.5 (1.6 for per-user `HKCU` checks). Linux root encryption and firewall checks need evaluator 1.7. See [Sensor and evaluator versions](host-posture-rule-reference.md#sensor-and-evaluator-versions).
- **Permissions.** Saving a rule needs `host_posture.set` and `sensor.task`. Scanning a host and reading results go through the extension and need `ext.request`.
- **CLI 5.14.0 or later** for the commands on this page (`pip install --upgrade limacharlie`). You can also write rules in the web app: on the Host Posture page, open **Rules** and choose **Create rule**. The editor takes the same YAML, and saving runs the same checks.
- **The default pack as a model.** `limacharlie host-posture install-defaults --disabled` writes LimaCharlie's rules into your hive without turning them on, and `limacharlie host-posture rules get --key <id>` shows one. Reading two or three that check something close to your question is the fastest way to learn the patterns.

## How a rule is decided

Keep these four facts in mind. Most mistakes come from forgetting one of them.

1. **Every probe has a status**: `ok`, `absent`, `unreadable`, `invalid` or `unsupported`. Values (`value`, `files`, `mode`, ...) exist only when the status is `ok`. Reading a value that is not there is an error.
2. **A pass has to be proven.** If anything the conditions read was unreadable or cut short, the result is `error`, never `pass` and never `not_applicable`. Only a violation found anyway, elsewhere, still gives `fail`. The evaluator enforces this however you write your conditions.
3. **Absence is not proof.** If a `pass` depended on something being absent (a file, a registry value), it does not close a finding unless the rule declares, in `absent_is_pass`, that the absence really means "not exposed".
4. **Everything read from a host is a string.** `"1"` is not `1`. Use `num()` to compare numbers.

Each rule ends in one of five results on each host: `pass`, `fail`, `error`, `not_applicable` or `unsupported`. [How a result is decided](host-posture-rule-reference.md#how-a-result-is-decided) gives the exact steps.

## Tutorial: flag SSH servers that allow too many authentication attempts

`MaxAuthTries` in `sshd_config` limits how many passwords or keys a client may try on one SSH connection. OpenSSH defaults to 6, and CIS benchmarks ask for 4 or less. We will write a rule that fails when a Linux host's SSH server allows more than 4.

### 1. Write down the question

Before any YAML, answer four questions in plain words. They become the rule.

| Question | Answer |
| --- | --- |
| When does the host have the problem? | No configuration file sets a global `MaxAuthTries` of 4 or less. That includes "not set at all", since the default is 6. |
| When does the rule not apply? | sshd is not installed: no configuration file exists. |
| What does absence mean? | A missing `sshd_config` means sshd is not installed, so it is safe to close old findings. A missing `MaxAuthTries` line is the problem (the default applies). |
| What does the person fixing it need? | The value found, and which file it came from. |

The third question matters most. If absence can hide the problem (a setting whose default is unsafe), the rule must not treat it as a pass.

### 2. Choose the probes

The setting lives in `/etc/ssh/sshd_config` and in drop-in files under `/etc/ssh/sshd_config.d/`. A [`config`](host-posture-rule-reference.md#config) probe with the `sshd` format reads both:

```yaml
probes:
  sshd:
    config:
      format: sshd
      paths: [/etc/ssh/sshd_config]
      discover:
        - { dir: /etc/ssh/sshd_config.d, file_regex: '\.conf$', max: 16 }
      selectors: [MaxAuthTries]
```

On a host, this probe returns one entry per file, each with its matches. For a file that sets `MaxAuthTries 10` at the top level and `MaxAuthTries 2` inside a `Match User backup` block, the evaluator reports:

```yaml
sshd:
  status: ok
  truncated: false
  discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
  files:
    - path: /etc/ssh/sshd_config
      status: ok
      parse_status: ok
      matches:
        - { selector: MaxAuthTries, found: true, key: MaxAuthTries, value: "10", kind: scalar, line: 3, value_truncated: false }
        - { selector: MaxAuthTries, found: true, key: MaxAuthTries, value: "2", kind: scalar, line: 5, value_truncated: false, context: "Match User backup" }
```

The value is the string `"10"`. A match inside a `Match` block carries a `context`, and a global one has none. The helper `global_first(f, "MaxAuthTries")` returns the first match with no context, which is the value sshd uses outside `Match` blocks.

### 3. Write the conditions

`applies_when` says when the rule is relevant: some configuration file exists.

```yaml
applies_when: '!sshd.files.all(f, absent(f))'
```

`violation` is true when the host has the problem: no file sets a global value of 4 or less.

```yaml
violation: >
  !sshd.files.exists(f, ok(f) &&
    global_first(f, "MaxAuthTries") != null &&
    num(global_first(f, "MaxAuthTries").value) <= 4)
```

`num()` turns the string into an integer. Without it, `value <= 4` compares a string with an integer, which is an error on every host.

### 4. Find the bugs: the tests catch them

Tests mock what the probes return and state the result you expect. The hive runs them when you save the rule and refuses the rule if one fails. Write one test per answer in step 1, and always one where a file cannot be read:

```yaml
tests:
  - name: not set, so the default of 6 applies
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files:
          - path: /etc/ssh/sshd_config
            status: ok
            parse_status: ok
            matches: [{ selector: MaxAuthTries, found: false, line: 0 }]
    expect: fail
  - name: sshd_config cannot be read
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files: [{ path: /etc/ssh/sshd_config, status: unreadable }]
    expect: error
```

Saving the rule with these conditions is refused. The refusal starts with `host_posture_rule: the rule is invalid:` and lists each problem, separated by semicolons. Here it includes:

```text
FAIL rule.tests[sshd_config cannot be read]: expect error, got fail
```

The test found a real bug. When `sshd_config` is unreadable, `ok(f)` skips it, no file "sets a safe value", and the rule fails the host, claiming a problem it never saw. For a condition of the form "no file proves the fix", select files with `!absent(f)` instead. An unreadable file is then read, the read is an error, and the result is `error`, which is honest:

```yaml
violation: >
  !sshd.files.exists(f, !absent(f) &&
    global_first(f, "MaxAuthTries") != null &&
    num(global_first(f, "MaxAuthTries").value) <= 4)
```

The opposite holds when `violation` collects hits (a list of failing files): select with `ok(f)`, so one unreadable file does not hide a real hit in another. See [`ok(f)` or `!absent(f)`](host-posture-rule-reference.md#okf-or-absentf).

Now add the test for a host without sshd:

```yaml
  - name: sshd is not installed
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files: [{ path: /etc/ssh/sshd_config, status: absent }]
    expect: not_applicable
```

The hive refuses it, with:

```text
ABS rule.tests[sshd is not installed]: the result rests on absent items absent_is_pass does not cover (sshd: file /etc/ssh/sshd_config, sshd: discovered /etc/ssh/sshd_config.d)
```

The result rests on a missing file, and the rule has not said that a missing file means "not exposed". Step 1 answered that question: no `sshd_config` means sshd is not installed. Say so:

```yaml
absent_is_pass: [sshd]
```

Had the answer been "a missing file can hide the problem", the right fix would be to keep the declaration out and state the result in the test with `by_absence: true`. A `not_applicable` by absence closes no finding, which is what you want when the default without the file is unsafe.

Other mistakes the tests catch, with the problem the hive lists (a mistake can produce one line per affected test):

| Mistake | Message |
| --- | --- |
| A misspelled field: `.valeu` | `FAIL rule.tests[set to 10]: expect fail, got error` |
| A string compared with an integer: `value <= 4` | `FAIL rule.tests[set to 10]: expect fail, got error` |
| A selector that is not declared: `global_first(f, "MaxAuthTrie")` | `LANG rule.violation: global_first(): selector "MaxAuthTrie" is not listed in any config probe's selectors` |

The first two are only caught by tests. The hive does not check field names or types, so a rule without a test that reaches the field saves fine and reports `error` on every host.

### 5. Add evidence and the rest

Evidence is sent only on `fail`. With the instance strings and the message of an expression error, it is the only host content that leaves the host. Report what the person fixing the host needs:

```yaml
evidence:
  set_to: >
    sshd.files.filter(f, ok(f) && global_first(f, "MaxAuthTries") != null)
      .map(f, f.path + ": " + global_first(f, "MaxAuthTries").value)
```

Then fill in `title`, `description`, `severity`, `remediation.text` and `limitations`. The finding shows the first four. `limitations` tells the next reader what the rule cannot see. Add `standards` if the check maps to a control of a benchmark you follow. Name the benchmark in each reference, `"<benchmark>:<control>"`, for example `cis: ["ubuntu-22.04:5.2.6"]`, with the control id taken from your own copy of the benchmark. CIS control numbers repeat across benchmarks, and without the benchmark the [Standards view](host-posture.md#standards) merges unrelated controls (see [Standards](host-posture-rule-reference.md#standards)). Here is the finished rule:

```yaml
apiVersion: lc-posture/v1
kind: Signature
id: acme.linux.sshd.max-auth-tries
version: 1
title: SSH allows more than 4 authentication attempts per connection
description: >
  MaxAuthTries sets how many passwords or keys a client may try on one SSH connection.
  The OpenSSH default is 6. A lower value slows down password guessing and stops a client
  from cycling through a large set of stolen keys.
severity: low
platforms: [linux]
tags: [baseline:sshd]
requires:
  evaluator: "1.1"
probes:
  sshd:
    config:
      format: sshd
      paths: [/etc/ssh/sshd_config]
      discover:
        - { dir: /etc/ssh/sshd_config.d, file_regex: '\.conf$', max: 16 }
      selectors: [MaxAuthTries]
applies_when: '!sshd.files.all(f, absent(f))'
violation: >
  !sshd.files.exists(f, !absent(f) &&
    global_first(f, "MaxAuthTries") != null &&
    num(global_first(f, "MaxAuthTries").value) <= 4)
evidence:
  set_to: >
    sshd.files.filter(f, ok(f) && global_first(f, "MaxAuthTries") != null)
      .map(f, f.path + ": " + global_first(f, "MaxAuthTries").value)
absent_is_pass: [sshd]
remediation:
  text: Add "MaxAuthTries 4" near the top of /etc/ssh/sshd_config and reload sshd.
limitations: >
  Passes when any file sets a global value of 4 or less. It does not work out which file
  sshd reads first, and it ignores values inside Match blocks.
tests:
  - name: not set, so the default of 6 applies
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files:
          - path: /etc/ssh/sshd_config
            status: ok
            parse_status: ok
            matches: [{ selector: MaxAuthTries, found: false, line: 0 }]
    expect: fail
    evidence: { set_to: [] }
  - name: set to 3 in a drop-in file
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: ok, count: 1 }]
        files:
          - path: /etc/ssh/sshd_config
            status: ok
            parse_status: ok
            matches: [{ selector: MaxAuthTries, found: false, line: 0 }]
          - path: /etc/ssh/sshd_config.d/50-hardening.conf
            status: ok
            parse_status: ok
            matches: [{ selector: MaxAuthTries, found: true, key: MaxAuthTries, value: "3", kind: scalar, line: 1 }]
    expect: pass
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
  - name: 2 only inside a Match block does not count
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files:
          - path: /etc/ssh/sshd_config
            status: ok
            parse_status: ok
            matches: [{ selector: MaxAuthTries, found: true, key: MaxAuthTries, value: "2", kind: scalar, line: 120, context: "Match User backup" }]
    expect: fail
  - name: sshd is not installed
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files: [{ path: /etc/ssh/sshd_config, status: absent }]
    expect: not_applicable
  - name: sshd_config cannot be read
    probes:
      sshd:
        status: ok
        discovered: [{ dir: /etc/ssh/sshd_config.d, status: absent, count: 0 }]
        files: [{ path: /etc/ssh/sshd_config, status: unreadable }]
    expect: error
```

A few rules about the mocks, which the hive enforces:

- Every probe in every test. A probe left out reads as `unsupported`.
- Values in quotes: `value: "3"`, never `value: 3`. `line` is an integer.
- A `config` mock lists every literal path of `paths` and has a `discovered` entry for every `discover` directory.
- A file that is not `ok` has no `matches`.

### 6. Validate and save

A hive record holds the rule under `rule:`, and optionally a `scope:` that limits it to some of your sensors by tag. Save this as `max-auth-tries.yaml`, with the finished rule indented under `rule:`:

```yaml
rule:
  apiVersion: lc-posture/v1
  kind: Signature
  id: acme.linux.sshd.max-auth-tries
  # ... the rest of the rule from step 5, indented by two spaces
scope:
  exclude_sensor_tags: [lab]
```

Check it without saving, then save it enabled:

```bash
limacharlie hive validate --hive-name host_posture_rule \
  --key acme.linux.sshd.max-auth-tries --input-file max-auth-tries.yaml

limacharlie host-posture rules set \
  --key acme.linux.sshd.max-auth-tries --input-file max-auth-tries.yaml --enabled
```

`hive validate` runs the same checks and tests as a save. It prints `Record 'acme.linux.sshd.max-auth-tries' is valid.` or the list of problems, each naming its place in the record, such as `rule.violation` or `rule.tests[set to 10]`. Only the problems of the first stage that fails are listed (required fields and their types, then the record name and scope, then everything else), so fix them and validate again. The record name (`--key`) must equal `rule.id`.

Pass `--enabled`. A new record saved with `--comment` or `--tag` but without `--enabled` is stored disabled.

### 7. Run it on a host

Scan one online Linux host and read its results:

```bash
limacharlie host-posture scan --sid <sensor id>
limacharlie host-posture results host --sid <sensor id>
```

Find `acme.linux.sshd.max-auth-tries` in the host's results. A `fail` shows the evidence you declared. An `error` shows a reason, which tells you what to fix:

| Reason | What it means | What to do |
| --- | --- | --- |
| `expression:violation:probe is unreadable` | The condition read a file entry that could not be read: for this rule, an unreadable `sshd_config`. | Check the file's permissions. For a sensor in a container, see [Sensors in containers](host-posture-rule-reference.md#sensor-and-evaluator-versions). |
| `expression:violation:probe is invalid` | The condition read a file entry that did not parse, or a path that was refused (a symlink leaving its directory, a file over 10 MB). | Check the file on the host. |
| `unreadable:sshd` | The conditions finished, but a file or directory they depend on could not be read or parsed, so a pass could not be proven. | As above. |
| `truncated:sshd` | The probe hit a cap: more drop-in files than the `discover` `max` (16 here), or more than 32 files in total. | Raise `max`, or narrow `paths` and `discover`. |
| `expression:violation:no such key: valeu` | The condition read a field that is not in the result: a misspelled field, or `matches` of a file entry that is not `ok`. | Fix the field name or the guard, and add a test that reaches it. |
| `expression:violation:no such overload: string < int` | A string compared with an integer. | Use `num()`. |
| `evaluator_timeout` | The scan ran out of time before this rule. | Look for a rule that reads too much. |
| `evaluator_protocol` | The sensor rejected what the evaluator returned, for this rule and the rules evaluated with it. A rule result over 64 KiB does this. | Look for a rule with large `evidence`, and make it smaller. |
| `reply_truncated` | The scan's reply reached its 1 MB cap before this result. | Make the evidence of the failing rules smaller. |

`unsupported` means the host cannot run the rule: a platform not in `platforms`, sensor 5.4.2, a `requires.evaluator` above the sensor's (`evaluator_version`), a probe type the platform or sensor lacks (`code_signature` on Linux, `yara` or Windows `packages` on a sensor older than 5.4.5), or a probe spec the sensor cannot parse. Sensors older than 5.4.2 send nothing and show as not assessed. On sensor 5.4.3, a rule whose `id` does not start with `lc.` can report `error` or `not_applicable` where 5.4.4 reports `pass`.

Results arrive when the sensor has finished the scan, in one reply for all the rules of a request. A scan is given at most five minutes, and the first one after a sensor is installed or upgraded may also wait for the evaluator to download. Scheduled sweeps then check every host the rule applies to on the extension's schedule, daily by default. Rule changes reach the next sweep within about a minute. If a change enables, disables or edits the `standards` of rules, the Standards view re-counts hosts as scans reply and every 30 minutes; the view says so while counts are updating. See [How fast counts converge](host-posture.md#how-fast-counts-converge).

### 8. Change it later

Raise `version` whenever you change the probes or the conditions. Open findings keep their history across versions. A finding closes only when a later scan proves the problem gone: a `pass`, or a `not_applicable` decided on evidence. Disabling or deleting the rule closes its findings as retired, on each host at its next scan.

## CIS-style Windows policy checks

Benchmarks such as the CIS Windows benchmarks ask about settings that are not all registry values under the roots rules could read before. Evaluator 1.5 covers them. Every rule below needs `requires: {evaluator: "1.5"}`, except the per-user rule at the end, which needs `"1.6"`. A sensor with an older evaluator reports such a rule `unsupported` (`evaluator_version`), never `error` and never `pass`, so you can enable these rules on a mixed fleet: the older sensors show up in the coverage report until they update.

Each check reads the policy the host **enforces**, whatever set it: Group Policy, Intune or a local change.

| Benchmark setting | Read it with |
| --- | --- |
| Minimum password length, lockout threshold, password history, Guest account status, and the other [account policy](host-posture-rule-reference.md#windows) settings | `state: windows.account.*` |
| An advanced audit policy subcategory (Audit Credential Validation, Audit Logon, ...) | `state: windows.audit.<name>` |
| A user right (Access this computer from the network, Debug programs, ...) | the [`user_right`](host-posture-rule-reference.md#user_right) probe |
| A setting that Intune applies through the Policy CSP | `registry` under `HKLM\SOFTWARE\Microsoft\PolicyManager\current\device\` |

**Password length and lockout.** Account policy items are strings, so compare numbers with `num()`:

```yaml
requires:
  evaluator: "1.5"
probes:
  len: { state: windows.account.min_password_length }
violation: 'num(len.value) < 14'
evidence:
  min_password_length: 'len.value'
```

For lockout, `windows.account.lockout_threshold` is `"0"` when accounts never lock, so a rule that wants "five or fewer, but not 0" says `threshold.value == "0" || num(threshold.value) > 5`.

**An audit subcategory.** The value is one of `none`, `success`, `failure` or `success_and_failure`:

```yaml
requires:
  evaluator: "1.5"
probes:
  cv: { state: windows.audit.credential_validation }
violation: 'cv.value != "success_and_failure"'
```

An item that cannot be read is `unreadable` with a `reason` such as `access_denied`, `privilege_not_held` or `win32_<code>`, and a subcategory the Windows version lacks is `absent` (`windows.audit.access_rights` on a host older than Windows Server 2016). The rule above then reports `error` rather than `pass`, which is right for a benchmark: it never claims a setting it could not read. Reading `cv.value` on an `absent` probe is an error, so a rule that should skip a subcategory the host lacks needs both `absent_is_pass: [cv]` and a guarded condition, `!absent(cv) && cv.value != "success_and_failure"`. Do that only when the subcategory's absence really means "nothing to audit".

**A user right.** `user_right` returns the holders as SIDs, sorted, never names. A right nobody holds is `ok` with an empty `accounts`, never `absent`:

```yaml
requires:
  evaluator: "1.5"
probes:
  net: { user_right: SeNetworkLogonRight }
violation: '!net.accounts.all(s, s in ["S-1-5-32-544", "S-1-5-32-555"])'
evidence:
  other_holders: 'net.accounts.filter(s, !(s in ["S-1-5-32-544", "S-1-5-32-555"]))'
```

A list cut at 1,024 holders makes the rule `error` rather than `pass`, since it cannot show that no other account holds the right.

**An Intune setting next to its Group Policy twin.** Many settings have two homes: Group Policy writes them under `SOFTWARE\Policies`, and Intune writes the applied policy under `PolicyManager\current\device`. A rule that should pass when either one sets the value, and fail when either allows more, reads both and declares each absence as acceptable, then fails when neither is set:

```yaml
requires:
  evaluator: "1.5"
probes:
  gpo: { registry: { key: 'HKLM\SOFTWARE\Policies\Microsoft\Windows\DataCollection', value: AllowTelemetry } }
  mdm: { registry: { key: 'HKLM\SOFTWARE\Microsoft\PolicyManager\current\device\System', value: AllowTelemetry } }
violation: >
  (absent(gpo) && absent(mdm)) ||
  (!absent(gpo) && num(gpo.value) > 1) || (!absent(mdm) && num(mdm.value) > 1)
evidence:
  group_policy: 'absent(gpo) ? "not set" : gpo.value'
  intune: 'absent(mdm) ? "not set" : mdm.value'
absent_is_pass: [gpo, mdm]   # one source not set: the other decides; neither set is the fail above
```

**A per-user setting.** Some benchmark settings ("User Configuration") live in each user's `HKCU` hive. `user_registry` reads them for the users logged on at the scan, and only for them: it does not read a user who is logged off, so a host with nobody logged on is `absent` and the rule below is `not_applicable` by absence, which closes no finding. A rule needs evaluator `"1.6"` (sensor 5.6.0 and later), and an older sensor reports it `unsupported`:

```yaml
requires:
  evaluator: "1.6"
probes:
  ss: { user_registry: { key: 'HKCU\Software\Policies\Microsoft\Windows\Control Panel\Desktop', value: ScreenSaverIsSecure } }
applies_when: '!absent(ss)'
violation: 'ss.users.filter(u, absent(u) || (ok(u) && u.value != "1")).map(u, u.sid)'
```

The instances are the SIDs of the users that fail. A user whose value could not be read is never counted as passing: the rule reports `error` if no other user fails. See [`user_registry`](host-posture-rule-reference.md#user_registry) for which users are read and the keys it accepts.

Test each of these with the mocks of [step 4](#4-find-the-bugs-the-tests-catch-them): an `ok` mock of an account or audit item carries its `value` in the item's encoding, a `user_right` mock lists SIDs sorted and without duplicates, and a `user_registry` mock lists its users sorted by `sid` and without duplicates.

## Checklist

Use this list when you write a rule, or when you ask an AI assistant to write one. It covers what the hive checks and what it cannot.

1. `apiVersion: lc-posture/v1`, `kind: Signature`, an `id` of at least two lowercase parts under your own prefix (`acme.linux.sshd.max-auth-tries`), `version`, `title`, `severity`, `platforms`, `probes` and `violation`.
2. `requires: {evaluator: "1.1"}`, or `"1.2"` with a `code_signature` probe, or `"1.3"` with a `yara` probe or a Windows `packages` probe, or `"1.4"` with a `certs` algorithm field, or `"1.5"` with a `user_right` probe, a `windows.account.*` or `windows.audit.*` item, or a registry key under a root evaluator 1.5 added, or `"1.6"` with a `user_registry` probe. Use `"1.7"` for `linux.root.dm_crypt` and `linux.firewall.input_active`. Never go above `"1.7"`.
3. Only the probe types of the [reference](host-posture-rule-reference.md#probes), with their keys spelled exactly as there (`paths`, `selectors`, `discover`, `file_regex`). The hive does not check keys inside a probe other than `code_signature`, `user_registry` and `yara`, and a misspelled one can make a rule pass without reading anything. `code_signature` runs on Windows and macOS only, and `user_right` and `user_registry` on Windows only. `yara` and Windows `packages` run on sensor 5.4.5 and later. Probe names in lowercase.
4. Sysctl keys under `kernel.`, `fs.`, `net.`, `user.`, `vm.` or `dev.`. Registry keys under the [allowed roots](host-posture-rule-reference.md#registry). Catalog names copied from the [catalog](host-posture-rule-reference.md#catalog). The hive does not check these three for `registry`, `registry_values` and `state`, but it does check the `key` roots of a `code_signature` probe, the `key` roots of a `user_registry` probe (the [`HKCU` roots](host-posture-rule-reference.md#user_registry), not the `registry` ones), the names under `linux.root.`, `linux.firewall.`, `windows.account.` and `windows.audit.`, and the minimum evaluator version for `linux.root.dm_crypt` and `linux.firewall.input_active` when you save.
5. At most 32 files per `config` probe on a host, and a `discover` `max` above the number of files a real host has.
6. A status check before every value: `!absent(p) && p.value == "1"`, or `ok(f)` / `!absent(f)` on file entries as [explained above](#4-find-the-bugs-the-tests-catch-them).
7. Strings compared with strings: `p.value == "1"`, `num(p.value) >= 2`. Never `p.value == 1`.
8. `has()` before a field that can be missing (`context`, `blocks`, `value` in `registry_values`), and a `null` check before `has()` on a helper's result (`innermost(m) != null && has(innermost(m).args)`). Never read `truncated` or `value_truncated`.
9. Literals only for `matches()` patterns, `split()` separators, selectors in `found`/`first`/`last`/`global_first`, rule names in `yara_hit`/`yara_paths`, and probe indexes.
10. Windows program versions checked with `p.version.matches("^[0-9]+(\\.[0-9]+)*$")` before `version_cmp`, which is an error on an empty version or one with a space. Letters are not an error under `generic`: a letter component sorts after any number, so `v100` compares as newer than `131.0`. On Windows, a signer is judged by an issuing authority in `chain`, not by `subject`.
11. `absent_is_pass` for each probe whose absence really means "not exposed", and nowhere else.
12. Instances that stay the same across scans (paths, hashes), at most 64.
13. Small evidence, never a secret. A rule result over 64 KiB turns that result and those of the rules evaluated with it into `error` (`evaluator_protocol`).
14. Tests: a `fail`, a `pass`, an `error` with a probe `unreadable`, a `not_applicable` when there is an `applies_when`, and an `instances` check when `violation` returns a list. Every probe mocked in every test, every value quoted.
15. `hive validate` before saving.

## Writing rules with an AI assistant

In the web app, the **Create with AI** button on the **Host Posture > Rules** page does this for you. It opens an AI session that reads these pages, asks what you want to detect, writes the rule with its tests, validates it and saves it. See [Create with AI](host-posture.md#create-a-rule-with-ai).

With your own assistant, the principle is the same: an assistant writes good rules when it has the language in front of it. Give it the [reference](host-posture-rule-reference.md), one or two [examples](host-posture-rule-examples.md) close to your question, and the four answers of [step 1](#1-write-down-the-question). Ask it to follow the [checklist](#checklist) and to include the tests. Then run `limacharlie hive validate` on what it returns and paste back any problem it reports. The problems name the field or test at fault, which is usually enough for the assistant to fix the rule.

Watch for three mistakes assistants tend to make: comparing host values with integers, guarding file entries with the wrong one of `ok(f)` and `!absent(f)`, and putting probes in `absent_is_pass` whose absence can hide the problem.

## Tips

- One question per rule. Results, severity and standards are per rule.
- Qualify every `cis` and `stig` reference with its benchmark (`rhel-9:RHEL-09-255045`).
- Do not flag a stock configuration unless the default itself is the problem, and then say so in the `description`.
- Keep platform targeting in `platforms` and sensor targeting in the record's [scope](../../../7-administration/config-hive/host-posture-rule.md#scope).
- YAML text that contains a colon followed by a space must be quoted or written as a `>` block.
- Registry keys in single quotes, so backslashes stay literal.

## See Also

- [Rule language reference](host-posture-rule-reference.md)
- [Rule examples](host-posture-rule-examples.md)
- [Host Posture](host-posture.md)
- [Host Posture rules (Config Hive)](../../../7-administration/config-hive/host-posture-rule.md)
- [Permissions](../../../8-reference/permissions.md#host-posture)
