# Registry Value Setting

The `registry_set` action sets machine-wide registry values on a Windows host: `REG_DWORD` values under `HKLM`, in keys from a fixed table. Use it where the workaround for a flaw is a policy value, an ActiveX or COM kill bit, or one of a few named hardening values: turning JavaScript off in a PDF reader, for example, or SMBv1 off on the server.

It works on Windows only, on Windows 10 version 1607, Windows Server 2016 and later. An older Windows answers `unsupported` with `platform_unsupported`. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [windows]
action:
  type: registry_set
  args:
    key: HKLM\SOFTWARE\Policies\Adobe\Acrobat Reader\DC\FeatureLockDown
    value: bDisableJavaScript
    data: 1                                # REG_DWORD: 0 to 4294967295
    effect: new_processes                  # immediate, new_processes or reboot
    readers: [AcroRd32.exe, Acrobat.exe]   # with new_processes only: 1 to 8, distinct
    also:                                  # optional, at most 7 more values
      - key: HKLM\SOFTWARE\Policies\Adobe\Adobe Acrobat\DC\FeatureLockDown
        value: bDisableJavaScript
        data: 1
    allow_remote_access_loss: false        # default false
```

- `key` is a key under `HKLM`, written in full with backslashes; `HKLM\` is not case-sensitive. No other hive is accepted. It has 1 to 32 components below `HKLM`, each 1 to 255 characters with no leading or trailing space, is at most 512 bytes of printable ASCII, and must be in [the table below](#keys-a-record-may-write).
- `value` is the value's name: 1 to 255 printable ASCII characters, with no backslash.
- `data` is the number to write, a whole number from 0 to 4294967295. The action writes `REG_DWORD` and no other type.
- `effect` is required. It states when the setting takes effect: `immediate`, `new_processes` (a program reads the value when it starts) or `reboot`. It decides [how the apply is confirmed](#how-the-sensor-verifies-it).
- `readers` goes with `effect: new_processes`, where it is required, and is refused with the other two. It names the programs that read the value: 1 to 8 image file names such as `AcroRd32.exe`, with no path. A name is 1 to 64 letters, digits, `.`, `_`, `-` or spaces followed by `.exe`, and is listed once, compared without regard to case.
- `also` adds at most 7 more values, each a `key`, a `value` and a `data` under the same rules. A key and value pair may appear once in a record, compared without regard to case. Every value of a record has the record's `effect` and `readers`.
- `allow_remote_access_loss` is needed for the remote access policy keys named below.

A problem with the form of an argument is refused with `action_args_invalid`.

### Keys a record may write

A key outside this table is refused (`registry_target_not_allowed`), and so is a value name or data that the table does not allow under its key.

- **Policy keys.** Any key below `HKLM\SOFTWARE\Policies`, with any value name and data. The value lives in a key below `Policies`, not in `Policies` itself. `HKLM\SOFTWARE\WOW6432Node\Policies` is refused: on Windows it is `HKLM\SOFTWARE\Policies` under a second name, so write the key as `HKLM\SOFTWARE\Policies\...`.
- **Kill bits.** `HKLM\SOFTWARE\Microsoft\Internet Explorer\ActiveX Compatibility\{GUID}` and `HKLM\SOFTWARE\Microsoft\Office\<NN.0>\Common\COM Compatibility\{GUID}`, each also under `HKLM\SOFTWARE\WOW6432Node`. The Office key is also accepted below Click-to-Run's `HKLM\SOFTWARE\Microsoft\Office\ClickToRun\REGISTRY\MACHINE\Software`, with or without `Wow6432Node` after it. The only value accepted in a kill bit key is `Compatibility Flags` with the data 1024. The Office version is two digits and `.0`, such as `16.0`. A malformed GUID or version is `action_args_invalid`.
- **Named values.** Three values, with only the data listed, which only tightens:

| Key | Value | Data |
| --- | --- | --- |
| `HKLM\SYSTEM\CurrentControlSet\Control\Lsa\MSV1_0` | `RestrictSendingNTLMTraffic` | 1 or 2 |
| `HKLM\SYSTEM\CurrentControlSet\Control\Session Manager` | `CWDIllegalInDllSearch` | 1, 2 or 4294967295 |
| `HKLM\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters` | `SMB1` | 0 |

### Keys a record may not write

- **Protected policy keys** (`registry_target_not_allowed`). No record writes below these keys of `HKLM\SOFTWARE\Policies`: `Microsoft\Windows Defender`, `Microsoft\Windows Advanced Threat Protection`, `Microsoft\WindowsFirewall`, `Microsoft\Windows\WindowsUpdate`, `Microsoft\Windows\DeviceGuard`, `Microsoft\Windows\EventLog`, `Microsoft\Windows\Safer`, `Microsoft\Windows\SrpV2`, `Microsoft\Windows\Installer`, `Microsoft\Windows\PowerShell` and `Microsoft\Windows\CredentialsDelegation`.
- **Remote access policy keys** are accepted only with `allow_remote_access_loss: true` (otherwise `remote_access_loss_not_allowed`): `Microsoft\Windows NT\Terminal Services`, `Microsoft\Windows\WinRM` and `Microsoft\Windows NT\Rpc`, below `HKLM\SOFTWARE\Policies`. A value there can lock out the tools you manage hosts with.
- **The sensor's own keys** (`self_protected`).

## How the sensor applies it

The sensor opens every key in the 64-bit view of the registry, so a key is taken exactly as the record writes it. To reach a key that 32-bit programs read, name the `WOW6432Node` key.

Before it writes, the sensor checks the host. Each answer below writes nothing.

- **The key is not reached through a registry link.** A key on the way that is a link is `refused` with `symlink_in_path`. `HKLM\SYSTEM\CurrentControlSet`, itself a link, is the one exception. A key that cannot be read is `failed` with `host_read_failed`.
- **The product is installed.** The sensor creates only what the table lets it create. Below `HKLM\SOFTWARE\Policies` it creates the missing keys. For a kill bit it creates the `{GUID}` key, and the key above it must exist. For a named value it creates nothing. A key that must exist and does not is `not_applicable` with `target_missing`: the product the value configures is not installed in this form.
- **An existing value keeps its type.** A value that exists with a type other than `REG_DWORD` is never changed: `refused` with `registry_type_mismatch`.

An [audit](../mitigations.md#how-a-mitigation-reaches-a-host) also warns (`policy_managed`) when a policy value already holds other data: Group Policy or an MDM may manage it and write it back, which then shows as drift.

The sensor then creates the missing keys and writes each value. If a write fails, it puts back what it wrote and answers `failed` with `host_write_failed`. The values are ordinary registry data, so they hold while the sensor is stopped and through a reboot.

## How the sensor verifies it

The sensor reads each value back: it must be a `REG_DWORD` with the record's data. What follows depends on `effect`:

- `immediate`: the read-back confirms the mitigation.
- `new_processes`: the sensor also looks for running processes whose image file name is one of `readers` and that started before the apply, since they still hold the old setting. While one runs, the mitigation is applied but not confirmed, with the reason `restart_needed`. The detail counts and names them, and the reply lists up to 10 with their process IDs and start times. The sensor does not stop them. It looks again about every minute and confirms the mitigation once they have exited.
- `reboot`: the answer is `pending_reboot` with `reboot_required`. The value is written and read back, and takes effect at the next boot. The mitigation is confirmed when the sensor reads the value back after a later boot.

A value that does not read back is undone, and the answer is `failed` with `verify_failed`.

## Blocks, monitor mode and in-use

- **No blocks are reported, and no monitor mode.** The sensor sees no event for what a value changes in the programs that read it. A request for monitor mode is answered `monitor_unsupported`.
- **No in-use check.** The in-use probe is `none`.

## Drift and removal

A value that no longer holds the record's data (changed, deleted, replaced by another type, or unreadable), or a key that has become a registry link, is reported as drift. The sensor does not write the value again.

Removal first reads every value. If one of them now holds data that is neither the mitigation's nor what it had before, or cannot be read, or its key has become a registry link, the removal changes nothing and answers `drift` with `host_changed`. Otherwise it puts each value that still holds the mitigation's data back to the type and data it had, or deletes it where there was none. A value that someone already put back is left as it is. It then deletes the keys the apply created that are empty. A created key that now holds something stays. After the removal of a record with `effect: reboot`, the value is back but the host keeps the setting until it reboots, so the removal is answered `pending_reboot`.

The mitigation survives a reboot and is removed when the sensor is uninstalled, and when the sensor is deleted. It is described under `HKLM\SOFTWARE\LimaCharlie\Mitigation\<id>`, in a `Description` value that lists every value written, what it was before, and the keys created. To undo by hand, put each value back to what it was before (delete it where it was absent), delete the created keys that are empty, then delete that key.

## Limits

- `REG_DWORD` values under `HKLM` only. A per-user value, a string or a multi-string value is outside the action.
- Only the keys of the table. A hardening value elsewhere in the registry is refused, whatever it would do.
- Verification reads the registry. It does not test that the program obeys the value.
- A reader is matched by its image file name, with no path. A program that reads the value and is not in `readers` is not waited for.
- A policy value that Group Policy or an MDM also sets may be written back by it. That is reported as drift, and the sensor does not write it again.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [Windows Service Disabling](windows-service-disable.md)
- [Defender Attack Surface Reduction Rules](asr-rule-set.md)
