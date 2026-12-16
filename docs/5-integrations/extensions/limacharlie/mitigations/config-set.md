# Configuration Setting

The `config_set` action writes one setting into a new configuration file that the sensor creates on a Linux host, for a program that reads its settings from a directory of files. It can check the configuration with the program's own validator and restart the service that reads it. Use it where the workaround for a flaw is one setting, such as turning off a feature of a service, or tightening sshd.

The sensor never edits a file it did not create, with one exception: `placement: include` adds two lines to `/etc/ssh/sshd_config` when sshd would not otherwise read the new file. It works on Linux. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: config_set
  args:
    file: /etc/ssh/sshd_config.d/10-mitigation.conf   # the new file
    format: sshd                      # keyvalue, ini or sshd
    key: X11Forwarding
    value: "no"                       # quoted, so that YAML reads a string
    placement: dropin                 # dropin or include
    validate: sshd                    # none, sshd, nginx or apache
    restart_unit: sshd.service        # optional
    allow_remote_access_loss: true    # needed for every sshd setting
```

- `file` is required: the absolute path of the file to create, 1 to 4096 bytes of printable ASCII, with no empty, `.` or `..` component and no trailing `/`. A relative path is refused with `path_not_absolute`, a `..` component with `path_traversal`. The record's author picks the name, and with it where the setting falls in the order in which the program reads its files.
- `format` is required, and decides the line written:
  - `keyvalue`: `key=value`. The key is a shell name: a letter or `_`, then letters, digits and `_`.
  - `ini`: `[section]` when `section` is given, then `key = value`.
  - `sshd`: `Key value`, with one of the [sshd settings](#sshd-settings). The file must be `/etc/ssh/sshd_config` or a `.conf` file directly in `/etc/ssh/sshd_config.d/`.
  - A `keyvalue` or `ini` file's name ends in `.conf`, `.cnf`, `.cfg` or `.ini`. `json`, `yaml`, `yml`, `xml` and `toml` are refused with `config_format_unsupported`.
- `key` is required: a letter or `_`, then up to 127 letters, digits, `_`, `.`, `:` or `-`.
- `value` is required: at most 1024 bytes of printable ASCII. For `keyvalue` and `ini` it has no space: letters, digits and `_ . , : / @ % + = ! -` only.
- `section` is optional, for `ini` only: 1 to 128 characters, a letter, digit or `_` first, then letters, digits, spaces and `_ . : / -`.
- `placement` is required: `dropin`, or `include` with `format: sshd` only. `inline` is accepted by the record language and answered `unsupported` with `config_inline_unsupported` by the sensor, which edits no existing file in place.
- `validate` is required: `none`, `sshd` (`sshd -t`), `nginx` (`nginx -t`) or `apache` (`apachectl configtest`). An sshd setting needs `validate: sshd`.
- `restart_unit` is optional: a `.service` unit to restart once the file is in place, under the rules of [Units a record may not name](service-disable.md#units-a-record-may-not-name).
- `allow_remote_access_loss` is optional, `false` by default. A record with `format: sshd` or `validate: sshd` is refused without it (`remote_access_loss_not_allowed`), and so is a `restart_unit` of `ssh`, `sshd` or `dropbear`.

Anything else outside these bounds, and any other argument, is refused with `action_args_invalid`.

### sshd settings

An sshd setting only tightens sshd. `key` is one of `PasswordAuthentication`, `KbdInteractiveAuthentication`, `ChallengeResponseAuthentication`, `PermitEmptyPasswords`, `PermitRootLogin`, `PermitUserEnvironment`, `HostbasedAuthentication`, `GSSAPIAuthentication`, `X11Forwarding`, `AllowTcpForwarding`, `AllowAgentForwarding`, `AllowStreamLocalForwarding`, `PermitTunnel` and `GatewayPorts`, compared without regard to case, and `value` is exactly `no`.

### Settings that name code

For `keyvalue` and `ini`, a key that names code or a program to run is accepted only with a value that turns it off: `0`, `off`, `false`, `no`, `none` or `disabled`, in any case. The key is split into words at `_`, `.`, `-` and `:`, and where a lower-case letter is followed by an upper-case one. A word that ends in `command`, `exec`, `preload`, `prepend`, `append`, `script`, `plugin`, `extension`, `module`, `hook`, `interpreter`, `program`, `library`, `sendmail`, `subsystem`, `include`, `shell`, `cmd` or `loader` names code.

### Files a record may not name

- A path with a component that contains `limacharlie`, and the sensor's own executables (`self_protected`).
- Anything under `/proc` or `/sys`.
- Files that make the host run programs, decide who is trusted, or belong to another action type, and everything under them: `/etc/crontab`, `/etc/anacrontab`, `/etc/cron.d`, `/etc/cron.hourly`, `/etc/cron.daily`, `/etc/cron.weekly`, `/etc/cron.monthly`, `/var/spool/cron`, `/var/spool/at`, `/etc/at.allow`, `/etc/at.deny`, `/etc/rc.local`, `/etc/init.d`, `/etc/init`, `/etc/inittab`, `/etc/rc.d`, `/etc/rc0.d` to `/etc/rc6.d`, `/etc/rcS.d`, `/etc/xdg/autostart`, `/etc/update-motd.d`, `/etc/logrotate.conf`, `/etc/logrotate.d`, `/etc/NetworkManager`, `/etc/network`, `/etc/netplan`, `/etc/dhcp`, `/etc/ppp`, `/etc/X11`, `/etc/environment`, `/etc/environment.d`, `/usr/lib/environment.d`, `/etc/bash_completion.d`, `/usr/share/bash-completion`, `/etc/pm`, `/etc/default`, `/etc/sysconfig`, `/etc/conf.d`, `/etc/apache2/envvars`, `/etc/profile`, `/etc/profile.d`, `/etc/bash.bashrc`, `/etc/bashrc`, `/etc/zsh`, `/etc/zshenv`, `/etc/zprofile`, `/etc/csh.cshrc`, `/etc/csh.login`, `/etc/ld.so.preload`, `/etc/ld.so.conf`, `/etc/ld.so.conf.d`, `/etc/nsswitch.conf`, `/etc/sudoers`, `/etc/sudoers.d`, `/etc/sudo.conf`, `/etc/doas.conf`, `/etc/passwd`, `/etc/shadow`, `/etc/group` and `/etc/gshadow` with their `-` backups, `/etc/pam.d`, `/etc/pam.conf`, `/etc/security`, `/etc/polkit-1`, `/usr/share/polkit-1`, `/etc/selinux`, `/etc/apparmor.d`, `/etc/apparmor`, `/etc/systemd`, `/lib/systemd`, `/usr/lib/systemd`, `/usr/local/lib/systemd`, `/run/systemd`, `/etc/tmpfiles.d`, `/usr/lib/tmpfiles.d`, `/etc/binfmt.d`, `/usr/lib/binfmt.d`, `/etc/modules`, `/etc/modules-load.d`, `/usr/lib/modules-load.d`, `/etc/modprobe.d`, `/lib/modprobe.d`, `/usr/lib/modprobe.d`, `/run/modprobe.d`, `/etc/sysctl.conf`, `/etc/sysctl.d`, `/lib/sysctl.d`, `/usr/lib/sysctl.d`, `/run/sysctl.d`, `/usr/local/lib/sysctl.d`, `/etc/udev`, `/lib/udev`, `/usr/lib/udev`, `/etc/initramfs-tools`, `/usr/share/initramfs-tools`, `/etc/dracut.conf`, `/etc/dracut.conf.d`, `/usr/lib/dracut`, `/etc/mkinitcpio.conf`, `/etc/mkinitcpio.conf.d`, `/etc/mkinitcpio.d`, `/etc/makepkg.conf`, `/etc/makepkg.conf.d`, `/etc/kernel`, `/etc/grub.d`, `/boot`, `/etc/apt`, `/etc/yum.repos.d`, `/etc/yum.conf`, `/etc/dnf`, `/etc/zypp`, `/root` and `/home`.
- A path with a component that starts with `authorized_keys`.
- In `/etc/ssh`, `sshrc`, `ssh_config` and `ssh_config.d`; a `keyvalue` or `ini` file anywhere under `/etc/ssh`, where sshd may read it; and anything under `/usr/etc/ssh` or `/usr/local/etc/ssh`, which package updates replace.

These are refused with `action_args_invalid`, except where a code is named.

## How the sensor applies it

The sensor first reads the host. It writes nothing and gives one of these answers when it finds:

| What the sensor finds | Answer |
| --- | --- |
| The directory of `file` does not exist: the program is not on this host. | `not_applicable` with `target_missing` |
| `file` already exists. | `refused` with `target_exists` |
| `file` or its directory is a symbolic link. | `refused` with `symlink_in_path` |
| With `placement: dropin`, an sshd setting that sshd would not load: `/etc/ssh/sshd_config` has no `Include` that covers the file, or it or a file it includes first sets the keyword to another value. sshd keeps the first value it reads. | `failed` with `config_dropin_not_included`, saying which |
| `restart_unit` is named on a host without systemd. | `unsupported` with `not_systemd` |
| `restart_unit` is not installed. | `failed` with `unit_not_found` |

When sshd is installed and `sshd -T` fails before the write, the sshd check of step 3 below cannot run. The answer then carries the warning `sshd_check_skipped`, and so does the evidence of every later read-back.

For an sshd setting with `restart_unit: sshd.service` or `ssh.service`, the sensor restarts whichever of the two is installed and runs `sshd`, following aliases, and prefers the one that is running.

### placement: include

When sshd would not load the file, `placement: include` adds an `Include` of it to `/etc/ssh/sshd_config`, before the first line that is not blank and not a comment, so that sshd reads it first:

```text
# LimaCharlie mitigation <id>: delete this line and the next to undo
Include /etc/ssh/sshd_config.d/10-mitigation.conf
```

The file's directory is created when it is missing, as on a host whose sshd has no `sshd_config.d`. The main file keeps its owner, group and mode, and a change to it between the sensor's read and its write is `failed` with `target_changed`. `sshd -t` must pass before anything is changed, or the answer is `failed` with `config_validation_failed`. When sshd loads the file without help, nothing is added to the main file.

For `placement: include`, the sensor also writes nothing and gives one of these answers when it finds:

| What the sensor finds | Answer |
| --- | --- |
| `/etc/ssh/sshd_config` does not exist. | `not_applicable` with `target_missing` |
| This sshd does not accept an `Include` line. | `unsupported` with `enforcement_unavailable` |
| `/etc/ssh/sshd_config` has no setting to put the `Include` before. | `not_applicable` with `include_anchor_missing` |
| `/etc/ssh/sshd_config` resolves outside `/etc/ssh`, is larger than 1 MiB, has more than one hard link, or is not owned by root. | `unsupported` with `include_layout_unsupported` |

### The apply

1. The sensor creates `file`, mode 0644, and never writes over a file that appeared since its read. The file starts with a header that names the mitigation and says how to undo it (`;` comments for `ini`, `#` otherwise), followed by the one setting.
2. With `validate` set, it runs the validator with the file in place. A refusal, or a validator that is not installed, is `failed` with `config_validation_failed`.
3. Where `sshd -T` ran before the write, every setting of the [sshd settings](#sshd-settings) list that sshd had at `no` must still be at `no`, whatever the format and path of the new file: sshd can read any file. Otherwise the answer is `failed` with `sshd_loosened`, naming each setting. `sshd -T` failing now, when it ran before, is `config_validation_failed`.
4. For an sshd setting, `sshd -T` must show the record's value. Another value is `config_dropin_not_included`; a keyword `sshd -T` does not print is `verify_failed`.
5. When `restart_unit` is running, the sensor runs `systemctl reload-or-restart` on it, and the unit must be running 3 seconds later. Otherwise the change is taken back, the unit is restarted again, and the answer is `failed` with `unit_down_after_restart`. A unit that is not running is not started: the setting takes effect when it next starts.

A failure at any step removes the file, the `Include` lines and the directories the sensor created. Steps 2 to 4 come before any restart, so a refused change is never restarted into.

The file is part of the program's own configuration, so the setting holds through a reboot and while the sensor is stopped.

## How the sensor verifies it

- The file's SHA-256 is that of the content the sensor wrote.
- For an sshd setting, `sshd -T` shows the record's value.
- For `placement: include`, the two lines are in place as written.
- When the apply restarted the unit, it is running.

The reply's evidence has `file`, `sha256`, `unit` and `sshd_loads`, `include_intact` for `placement: include`, and `sshd_check_skipped` when that check was skipped.

## Blocks, monitor mode and in-use

- **No blocks are reported.** The program applies the setting, and what it then refuses raises no event the sensor reads.
- **No monitor mode.** The sensor sees no event for each thing the setting would change. A request for monitor mode is answered `monitor_unsupported`.
- **The in-use check covers sshd's login settings.** For `PasswordAuthentication`, `KbdInteractiveAuthentication` and `ChallengeResponseAuthentication`, the check (`sshd_password_only_accounts`) answers yes when an account that sshd lets in, with a login shell and a usable password, has no authorized keys. The answer is `unknown` when `sshd -T` does not run, `AuthorizedKeysCommand` is set, `AllowUsers` or `AllowGroups` uses patterns, accounts come from a directory service, or `/etc/passwd` or `/etc/shadow` cannot be read. For `PermitRootLogin`, the check (`sshd_root_credentials`) answers yes when root has a usable password or authorized keys. Other settings and formats have no check.

## Drift and removal

The sensor checks the mitigation when it starts and on its regular check. Each of these is drift:

- the file was removed or changed;
- the `Include` lines were removed or changed;
- sshd now loads another value for the setting;
- the unit the apply restarted is not running.

Drift is reported once, as a [`mitigation.drift` event](events.md), and the sensor repairs nothing. If a later check finds the setting in force again, the mitigation is active again. A check where `sshd -T` fails, or where systemd does not give the unit's state, concludes nothing (`host_read_failed`); it is not drift.

Removal takes the `Include` lines out exactly as they were written, deletes the file, and removes the directories it created when they are empty. When `restart_unit` was running before the apply, it runs `systemctl reload-or-restart` on it again, and a unit not running 3 seconds later fails the removal with `unit_down_after_restart`; a restart that fails otherwise is `rollback_failed`. A file or `Include` lines that someone changed are left in place, and the removal answers `drift` with `host_changed`.

The mitigation survives a reboot. The sensor removes it at its expiry, when the sensor is uninstalled, and when the sensor is deleted.

## Limits

- One setting per record, in a file the sensor creates. Settings in existing files are not edited: a `file` that exists, `/etc/ssh/sshd_config` included, is refused with `target_exists`.
- Which file wins is the program's rule. The sensor checks it only for sshd, with `sshd -T`. For another program, a setting that a later file overrides is still verified, since the read-back is the file.
- Only sshd has the include placement. For another program, the directory of `file` must already exist, and whether the program reads it is not checked.
- The validators are `sshd`, `nginx` and `apache`.
- A unit that is not running is not started, so the setting reaches it only when it next starts.
- There is no monitor mode and no block report. The in-use check covers the sshd settings above and no others.

## Related pages

- [Mitigations](../mitigations.md)
- [Events](events.md)
- [Service Environment Setting](unit-environment.md)
- [Service Sandboxing](service-sandbox.md)
- [Linux Service Disabling](service-disable.md)
