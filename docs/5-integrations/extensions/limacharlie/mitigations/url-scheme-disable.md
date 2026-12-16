# URL Scheme Disabling

The `url_scheme_disable` action takes away the registration of a URL scheme on a Windows host, so a link or a document that navigates to it starts nothing. It is the vendor workaround for exploits launched through a scheme, such as CVE-2022-30190 (`ms-msdt:`) and the `search-ms:` lures.

It works on Windows only. It needs sensor version 5.6.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [windows]
action:
  type: url_scheme_disable
  args:
    scheme: ms-msdt          # 2 to 63 characters: a lowercase letter, then lowercase letters, digits, +, . and -. No colon.
    also: [search-ms]        # optional, 0 to 7 more schemes
```

`also` schemes are disabled and restored together with the first, as one mitigation: all or nothing.

### Schemes a record may not name

These are refused (`unit_protected`): `http`, `https`, `file`, `ftp`, `mailto`, `about`, `javascript`, `data`, `blob`, `res`, `shell`, `ms-settings`, `ms-windows-store` and `windowsdefender`.

## What the sensor changes

A key under `HKLM\SOFTWARE\Classes\` is a URL scheme because it holds the value `URL Protocol`. The sensor deletes that one value from `HKLM\SOFTWARE\Classes\<scheme>`, after journaling its type and data, and puts it back exactly on removal. With only that value gone, the scheme is inert for the shell's launch paths (`ShellExecuteEx`, `cmd /c start`, `url.dll`, `explorer.exe <address>`): nothing starts. An interactive launch shows the Windows "how do you want to open this" chooser instead. The rest of the key is untouched, and no user's registry hive is ever written.

When the scheme is registered, the answer is `applied`. Otherwise:

- No key for any scheme in the record: `not_applicable`, with `target_missing`. Some hosts have no registration for a scheme at all (a Server 2016 host has none for `ms-msdt`).
- A key with no `URL Protocol` value for every scheme: `not_applicable`, with `target_disabled`.
- Some schemes registered and others not: the registered ones are disabled, and the others are listed as already in the wanted state.
- The registry refuses the delete: `unsupported`, `enforcement_unavailable`, naming the key. Nothing is changed.
- A scheme is held by another entry of the sensor: refused, `target_exists`. At most 32 entries per sensor.

### A user's own registration wins

A user's own registration of a scheme wins over the machine's and launches its command. The sensor does not edit user registry hives. When a loaded user hive registers the scheme (a `<SID>_Classes\<scheme>` key with `URL Protocol`, or an association under the user's `UrlAssociations`, where packaged applications register theirs), the sensor answers `unsupported` with `handler_overridden`, names the users, and changes nothing. Schemes that exist only as per-user registrations, such as `ms-appinstaller` and `ms-officecmd`, cannot be reached by a machine change.

## How the sensor verifies it

There are two reads, tied to how the shell resolves a scheme: `HKLM\SOFTWARE\Classes\<scheme>` holds no `URL Protocol`, and no loaded user hive registers the scheme. The first failing fails verification. The second failing on a later check leaves the host applied but not confirmed, with the reason `handler_overridden`.

There is no launch probe: a launch of a scheme that still worked would run its handler.

## Blocks and monitor mode

**No blocks are reported.** A launch of a disabled scheme opens Windows' chooser, which names no scheme. The status carries `block_reporting: none`.

**Monitor mode** writes nothing and counts the launches an enforced rule would have disabled, but only for a scheme whose handler is a program started with the address on its command line. A scheme is observable only when all of these hold:

- The verb the shell uses (the `shell` key's default, else `open`) has a `command`.
- That verb has no `DelegateExecute` and no `ddeexec` subkey. An address handed over by COM or DDE reaches no process's command line, as with `search-ms:` and `search:`, which run inside `explorer.exe`.
- The command's address placeholder is `%1`, `%L` or `%l`.

Otherwise the sensor answers `unsupported` with `monitor_unavailable`, naming which condition failed. With `also`, every scheme must be observable.

A would-block is one start of the handler program with `<scheme>:` on its command line, seen by the sensor's process events. It overcounts a direct start of that program with such an argument, which is the safe direction. It is reported as a [`mitigation.would_block` event](events.md) with `kind: url_scheme`, the `scheme`, the handler program's `image` and `pid`, and its parent's `parent_image` and `ppid`. The sensor's report does not name the user. The address and command line are never sent, because they can carry a lure's payload or a secret. Process records the kernel dropped make the window incomplete.

## Drift and removal

If the value is back (an update or a reinstall registered the scheme again) or the key is gone, the sensor reports drift and does not write anything. Removal puts the `URL Protocol` value back with the type and data it had, only while the key still has none, and reads it back.

The mitigation survives a reboot and is removed when the sensor is uninstalled. It is described under `HKLM\SOFTWARE\LimaCharlie\Mitigation\<id>` with the manual undo:

```powershell
New-ItemProperty -Path 'HKLM:\SOFTWARE\Classes\<scheme>' -Name 'URL Protocol' -PropertyType <prior type> -Value '<prior data>'
```

## macOS is not served

A macOS record of this type is rejected, and a macOS sensor answers `unsupported` with `platform_unsupported`. macOS keeps scheme bindings as per-user state, reachable only through a deprecated per-user API for logged-in users and a private file edit for the others. For a scheme handled by a program of its own, the narrow answer on macOS is a mitigation that refuses to run that program.

## Limits

- A user hive loaded later that registers the scheme is seen at the next regular check and leaves the host applied but not confirmed. An unloaded hive is not read.
- An interactive launch shows Windows' application chooser, where a user may pick a program for the scheme. That writes the user's own association, which the sensor then finds as above.
- An application that opens the address itself, without the shell, is not affected.
- Launches of a disabled scheme are not reported.
- There is no in-use check.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
