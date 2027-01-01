# Programs

This page is about the `programs` area of a [policy](policies.md): what it covers, what the sensor can't check, and how to keep updates working.

## What is covered

The sensor judges a program when it starts. That covers program files: executables, and on Linux also script files that are started directly.

It does not cover:

- libraries that a program loads (DLLs, shared libraries);
- scripts that an allowed interpreter runs, such as PowerShell or Python scripts;
- MSI packages, HTML applications (HTA), compiled HTML help and control panel applets.

If an interpreter may run, so may every script you give it.

On Windows, `trust_os_vendor` covers the programs of Windows itself. Other software that Microsoft signs, such as Microsoft 365, needs a rule.

## When the sensor does not run

Blocking needs a running sensor. Without it, programs run:

| System | What happens |
| --- | --- |
| Windows | The sensor's driver asks the sensor about each program. When the sensor doesn't run, every program starts. The same holds for a program that the sensor can't answer for in time, or that arrives while too many others wait. If the sensor keeps answering late, the driver blocks nothing for at least five minutes. |
| macOS | The sensor's system extension goes on blocking for about two minutes after the sensor stops. Then nothing is blocked until the sensor runs again. |
| Linux | Nothing is blocked while the sensor is down. See [How it works on Linux](linux.md#how-it-works-on-linux). |

## Self-updating software and trusted installers

Software that updates itself brings new files. A `signer` rule keeps working after an update, so prefer it. Some updaters also unpack helpers that nobody signed, and so do deployment tools. For those, name the updater as a [trusted installer](rules.md#trusted-installers).

Good to know:

- Files that an updater wrote before the policy arrived aren't trusted. The sensor didn't see them being written.
- On macOS, the record of what was written is kept in memory. It is lost when the sensor's system extension restarts.
- On Windows and macOS, files over 50 MiB aren't recorded. Add a `signer` or `path` rule for those.
- A sensor that is too old for trusted installers applies the rest of the policy without them.
- With trusted installers in a `default: block` policy, the sensor hashes each program that nothing else allowed. These are programs that would be blocked anyway.

## Programs that are already running

A program that ran before the policy arrived was never judged. `on_enable` says what happens to it:

| Value | What the sensor does |
| --- | --- |
| `leave` | Nothing. |
| `report` | Reports each running program that the policy blocks, as an [`APP_CONTROL_RESIDENT`](../../../../8-reference/edr-events.md#app_control_resident) event. This is the default. |
| `terminate` | Reports and stops them, in `enforcing` only. In other modes it only reports. |

The sensor checks once for every change to the policy or its rules, and again when it restarts.

Some programs are never stopped:

- Critical Windows processes such as `csrss` and `wininit`, Apple's own programs on macOS, and the sensor itself.
- A program that is blocked only because no rule allows it, when the policy has trusted installers. An installer may have started it, and the sensor can't tell afterwards. A `run: block` rule still stops it.
- On Windows, from endpoint agent **5.6.1**: a program that is blocked only because no rule allows it, when the sensor couldn't open its file to check the signature.

!!! warning "`terminate` closes people's programs"
    With `mode: enforcing` and `on_enable: terminate`, saving the policy stops every running program it blocks as soon as sensors have it. Use `report` first, and read the `APP_CONTROL_RESIDENT` events.

## Telling people about blocks

These settings are off by default, and do nothing on Linux:

- `programs.notify_users: true` shows a desktop notification to the person whose program was blocked. Nothing is shown in `audit` and `rehearsal`, or for a service.
- `show_tray_icon: true` shows the sensor's icon, with the history of the notifications.

## Programs the sensor cannot hash

A `sha256` rule needs the hash of the program, and so does the record of what a trusted installer wrote. The sensor hashes programs of up to 50 MiB. On Linux, files from the distribution's packages and from trusted installers are hashed up to 1 GiB. A file can also be unreadable, or too slow to hash in time.

From endpoint agent **5.6.0**, the sensor then decides with everything else it knows:

| Without the hash | Result |
| --- | --- |
| Another `run: block` rule matches. | Blocked, reason `10`. |
| Something else allows the program, or the policy has `default: allow`. | Allowed. If a `sha256` block applies to the policy, the program is also reported as `APP_CONTROL_UNRESOLVED`, reason `50`: that rule couldn't be checked. |
| Nothing else allows it, and the policy blocks by default and has `sha256` allow rules or trusted installers. | Blocked, reason `13`: the hash might have allowed it. |
| Nothing else allows it, and the policy blocks by default and has neither. | Blocked, reason `11`, like any other program. |

When the sensor can't finish another check, such as the signature, it allows the program and reports it as unresolved.

What to do:

- Allow or block a large program by `path` or by signer, not by `sha256`.
- Look for reason `13` in `audit` and `rehearsal` before you enforce.

With `on_enable: terminate` and no trusted installers, a large running program that only a `sha256` rule allows can be stopped.

## Read what would be blocked

Programs are reported in these events. [Observations](observations.md) sums them up for the whole organization.

| Event | Meaning |
| --- | --- |
| `APP_CONTROL_DENIED` | The policy blocks this program. `APP_CONTROL_IS_ENFORCED` is `1` if it was blocked, and `0` if it was only reported. |
| `APP_CONTROL_DENIED_SUMMARY` | The same program again, counted over five minutes. |
| `APP_CONTROL_UNRESOLVED` | The sensor couldn't judge the program, and let it run. Sent in `rehearsal` and `enforcing`. |
| `APP_CONTROL_RESIDENT` | The program ran before the policy arrived, and the policy blocks it. |
| `APP_CONTROL_POLICY_REP` | The sensor's [status](check.md#what-the-sensor-runs). |

The fields you need most in `APP_CONTROL_DENIED`:

| Field | Meaning |
| --- | --- |
| `FILE_PATH`, `HASH` | The program. |
| `APP_CONTROL_SIGNER`, `APP_CONTROL_SIGNING_ID` | Who signed it. |
| `APP_CONTROL_ROOT_THUMBPRINT`, `APP_CONTROL_ISSUER_THUMBPRINT` | On Windows, values you can use in `signer_root`. |
| `APP_CONTROL_POLICY_LABEL`, `APP_CONTROL_MATCHED_RULE_ID` | The policy, and the rule if one matched. |
| `APP_CONTROL_REASON` | Why. |
| `USER_NAME`, `PARENT` | Who started it, and from which program. |

The [EDR events reference](../../../../8-reference/edr-events.md#app_control_denied) has all fields and reasons.

This D&R rule turns would-be blocks into detections, which you can count and group:

```yaml
detect:
  event: APP_CONTROL_DENIED
  op: is
  path: event/APP_CONTROL_IS_ENFORCED
  value: 0
respond:
  - action: report
    name: program-would-be-blocked
```

A signer that shows up on many machines is a good `signer` rule. A path seen on one machine is usually a one-off.

## Block a file by its hash

```yaml
apps:
  - sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
run: block
```

Without `policies`, the rule is for every policy. It blocks only where a policy is `enforcing`. In `audit` and `rehearsal`, sensors report the program.

The web console can write this rule for you wherever it shows a SHA-256, such as in an event or a detection. It names the rule `deny-sha256-` and the first 16 characters of the hash, so blocking the same file twice gives one rule.

## See also

- [Rules](rules.md)
- [Linux](linux.md)
- [Observations](observations.md)
