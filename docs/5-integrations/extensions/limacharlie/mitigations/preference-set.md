# macOS Preference Setting

The `preference_set` action sets one key of a preference domain on a Mac, for every user of the host. Use it where the workaround for a flaw in an application is a preference that turns a feature off.

It works on macOS only. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [macos]
action:
  type: preference_set
  args:
    domain: com.example.pdfviewer
    key: [DC, FeatureLockdown, bDisableJavaScript]   # 1 to 4 components, top level first
    value: true                                       # a boolean, an integer or a string
    readers: [com.example.pdfviewer]                  # optional, at most 8, distinct
```

- `domain` is the preference domain, in reverse-DNS form: at least two labels of letters, digits, `_` or `-`, separated by `.`, at most 155 bytes.
- `key` is the path to the key, top level first: a list of 1 to 4 components, each 1 to 128 letters, digits, `_`, `.` or `-`. With more than one component, the key is inside nested dictionaries.
- `value` is a boolean, a whole number that fits in a signed 64-bit integer (negative numbers included), or a string of at most 1024 bytes of printable text on one line. A real number, a list, a dictionary and null are refused.
- `readers` names the applications that read the preference, by bundle identifier, in the same form as a domain. It is optional: at most 8, each listed once. When it is absent, the domain is taken as the application's bundle identifier. An empty list means no application is looked for.

A record sets one key. All three of `domain`, `key` and `value` are required, and a problem with the form of an argument is refused with `action_args_invalid`.

### Domains a record may not name

- **The global domain**, `NSGlobalDomain` or `.GlobalPreferences` in any case, which every application reads (`domain_protected`).
- **Apple's domains**, `com.apple` and every domain below it (`domain_protected`).
- **The sensor's own domain**, `com.refractionpoint` and every domain below it (`self_protected`).

## How the sensor applies it

The sensor writes through the system's preferences interface (`CFPreferences`), in the scope of any user on any host, whose file is `/Library/Preferences/<domain>.plist`. It never writes that file itself: the preferences daemon (`cfprefsd`) holds the domain and would overwrite a direct write. Only the one key changes. A dictionary on the key's path that is missing is created.

Before it writes, the sensor reads the domain. Each answer below writes nothing.

- **An existing value keeps its type.** When the key exists with another type than the record's `value`, the answer is `refused` with `preference_type_conflict`. So is a component of the key's path that exists and is not a dictionary.
- **The domain must be readable.** If `CFPreferences` does not answer, or the domain's file is not a readable property list, the answer is `failed` with `preference_unreadable`.

After the write, the sensor checks whether something else wins over the value. If so, it takes the write back, and the reply says what it found (`managed_override`, `user_overrides`):

- **A configuration profile that sets the key** (`/Library/Managed Preferences/<domain>.plist`, or a local user's file under `/Library/Managed Preferences/<user>/`) wins over any value the sensor sets. The answer is `unsupported` with `enforcement_unavailable`, naming the file.
- **A local user's own value for the key**, when it is another value, wins over the one for every user. The sensor reads each local user's `~/Library/Preferences/<domain>.plist` and its `ByHost` copies, and the copies in `/Library/Preferences/ByHost`. The answer is `failed` with `preference_overridden`, naming the user and the value.
- One of those files that cannot be read, or a list of local users that cannot be read, is `failed` with `host_read_failed`.

An [audit](../mitigations.md#how-a-mitigation-reaches-a-host) names the same findings as warnings, without writing. The value is in the domain's own preference file, so the mitigation holds while the sensor is stopped and through a reboot.

## How the sensor verifies it

The read-back tests what the application will read:

- `CFPreferences` returns the key with the record's type and value.
- The file on disk holds it. `cfprefsd` writes the file when it chooses, up to about 10 seconds after the change, so right after the apply the sensor waits up to 15 seconds for it.
- No configuration profile sets the key, and no local user's own file sets it to another value.
- No reader that started before the apply is still running. A reader is a process that runs from an application bundle whose bundle identifier is one of `readers`.

While a reader from before the apply still runs, the mitigation is applied but not confirmed, with the reason `restart_needed`, and the detail names the application and the process IDs. The sensor does not stop them. It looks again about every minute and confirms the mitigation once they have exited. Any other failed read-back undoes the change, and the answer is `failed` with `verify_failed`.

## Blocks, monitor mode and in-use

- **No blocks are reported, and no monitor mode.** The sensor sees no event for what a preference changes in the application that reads it. A request for monitor mode is answered `monitor_unsupported`.
- The in-use check (`pref_readers`) answers yes when a process of a reader application is running, and names its bundle identifier, path, process ID and user ID. It answers `unknown` when it cannot tell which application a process belongs to, because its path cannot be read. With `when_in_use: skip`, such a host is skipped and nothing is written. With `when_in_use: apply`, the value is written and the mitigation stays `restart_needed` until those processes have exited.

## Drift and removal

A key whose value changed or that is gone is reported as drift. So is a configuration profile or a user's own value that takes the key over later, and a preference file that no longer holds the value. The sensor does not write the value again. A read that fails, of `CFPreferences` or of one of those files, concludes nothing: it is not reported as drift, and the mitigation is not confirmed (`host_read_failed`).

Removal first reads the key through `CFPreferences`. If it now holds a value that is neither the mitigation's nor the one it had, or is gone when it existed before, the removal changes nothing and answers `drift` with `host_changed`. A key already back to what it was is left as it is. Otherwise the sensor puts the key's prior value back with its type, or removes the key when there was none, and removes the dictionaries the apply created when they are empty. It goes through `CFPreferences` here too, then waits up to 15 seconds for `cfprefsd` to write the file back. The domain's file is removed only when the domain held no key before the apply, holds none now, and `cfprefsd` has written it empty. A file that has not caught up in that time is left to `cfprefsd`.

The mitigation survives a reboot and is removed when the sensor is uninstalled, and when the sensor is deleted.

## Limits

- One key per record, with a boolean, integer or string value.
- The value is set for every user, which is the scope a user's own preferences and a configuration profile both win over. The sensor does not change a user's preferences or a profile: it refuses or fails as described above.
- Apple's domains and the global domain are closed to the action.
- Verification reads the preference. It does not test that the application obeys it.
- A process is matched to an application by the bundle it runs from, as the process reports it. A program that does not run from an application bundle is not counted as a reader. The check is there to wait for a reader that still holds the old value; it is not a defence against a reader that hides what it is.
- No block is reported, and the action cannot be monitored first.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
- [launchd Daemon Disabling](launchd-disable.md)
