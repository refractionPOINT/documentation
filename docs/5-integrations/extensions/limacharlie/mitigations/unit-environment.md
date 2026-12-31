# Service Environment Setting

The `unit_environment` action sets environment variables of one systemd service on a Linux host, through a drop-in file that the sensor owns. Use it where the workaround for a flaw is an environment variable that turns a feature off, such as a switch that a library the service uses reads at start.

**The sensor restarts the service when it is running**, at apply and again at removal. It works on Linux hosts that run systemd. It needs sensor version 5.5.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [linux]
action:
  type: unit_environment
  args:
    unit: tomcat.service
    set:                                  # 1 to 8 variables, each named once
      - name: LOG4J_FORMAT_MSG_NO_LOOKUPS
        value: "true"
    allow_remote_access_loss: false       # default false
```

- `unit` is required: a `.service` unit, under the rules of [Units a record may not name](service-disable.md#units-a-record-may-not-name).
- `set` is required: a list of 1 to 8 objects, each with a `name` and a `value`. A name listed twice is refused.
- `name` is a letter or `_`, then up to 127 letters, digits and `_`.
- `value` is 0 to 512 characters of letters, digits and `_ . , : / @ + = ! -`: no space, quote, backslash, `$` or `%`.
- `allow_remote_access_loss` is optional, `false` by default. It is needed for `ssh`, `sshd` and `dropbear`.

A refused variable, a value outside these bounds and any other argument are `action_args_invalid`. Only the first problem is reported.

### Variables a record may not set

A name is split into words at `_` and where a lower-case letter is followed by an upper-case one, and is compared without regard to case.

- **Names that change what the service loads or where it connects**: `PATH`, `HOME`, `SHELL`, `IFS`, `ENV`, `BASH_ENV`, `CDPATH`, `PS4`, `CLASSPATH`, `PHPRC`, `NOTIFY_SOCKET`, `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY`.
- **Names that start with the prefix of a loader, a runtime or a service manager setting**: `LD_`, `DYLD_`, `GCONV_`, `GLIBC_`, `MALLOC_`, `PYTHON`, `PERL`, `RUBY`, `NODE_`, `NPM_CONFIG_`, `JAVA_`, `_JAVA_`, `JDK_`, `GEM_`, `BUNDLE_`, `PHP_INI_`, `LUA_`, `TCL`, `GIT_`, `SSL_`, `OPENSSL_`, `CURL_`, `SYSTEMD_` and `LISTEN_`.
- **Names that hold a secret**, with a word `password`, `passwd`, `secret`, `token`, `key` or `apikey`. A record carries no secret.
- **Names that name code, a path or options** are accepted only with a value that turns them off: `0`, `off`, `false`, `no`, `none` or `disabled`, in any case. These are the names with a word that ends in one of the [words that name code](config-set.md#settings-that-name-code), and the names with a word `path`, `dir`, `dirs`, `home`, `lib`, `libs`, `opt`, `opts`, `options`, `args`, `flags`, `rc`, `startup`, `init`, `conf`, `config`, `file` or `files`.

## How the sensor applies it

The sensor first reads the host. It writes nothing and gives one of these answers when it finds:

| What the sensor finds | Answer |
| --- | --- |
| The host does not run systemd. | `unsupported` with `not_systemd` |
| The unit is not installed. | `not_applicable` with `unit_not_found` |
| A file of the unit's `EnvironmentFile=` sets one of the names, in a `NAME=` or `export NAME=` line. systemd applies it after `Environment=`. | `unsupported` with `enforcement_unavailable`, naming the file |
| The unit's `UnsetEnvironment=` names one of them. systemd applies it after `Environment=` too. | `unsupported` with `enforcement_unavailable` |
| The unit's main process is a container runtime (`docker`, `podman`, `nerdctl`, `conmon`, `crun`, `runc`, or a program whose name starts with `containerd-shim`), by its `ExecStart=` or by the running process. The variable would reach the runtime, not the application. | `unsupported` with `enforcement_unavailable` |
| `systemctl` does not give the unit's state. | `failed` with `command_failed` |
| A symbolic link is in the path of the drop-in directory. | `refused` with `symlink_in_path` |

A unit named through an alias is acted on as the unit it names, and is refused when that unit is one a record may not name.

Then:

1. It writes `/etc/systemd/system/<unit>.d/zz-limacharlie-mitigation-<id>.conf`, mode 0644, and creates the directory when the unit has none. The file starts with a header that names the mitigation and gives the commands that undo it, followed by one `Environment=` line per variable:

    ```ini
    [Service]
    Environment="LOG4J_FORMAT_MSG_NO_LOOKUPS=true"
    ```

2. It runs `daemon-reload` and, **when the unit is running, restarts it** and waits 3 seconds. When the reload or the restart fails, or the unit is not running after the wait, the sensor deletes the drop-in, reloads systemd and restarts a unit that was running, and the apply fails with `command_failed` or `unit_down_after_restart`.
3. A stopped unit is not started: it gets the variables when it next starts.

The drop-in is systemd's own configuration, so the variables hold through a reboot and while the sensor is stopped.

## How the sensor verifies it

- The drop-in's SHA-256 is that of the content the sensor wrote.
- systemd's merged view of the unit (`systemctl show -p Environment`) gives each name the record's value, as its last assignment.
- When the unit runs, its main process's environment (`/proc/<pid>/environ`) holds each value. A running unit whose process cannot be read is not verified.

The reply's evidence has `dropin`, `sha256`, `systemd` (the value systemd gives each name), `process` (the main process's `pid` and values), `unit` and `running`.

## Blocks, monitor mode and in-use

- **No blocks are reported.** The service reads the variable, and what it then does differently raises no event the sensor reads.
- **No monitor mode.** The sensor sees no event for each thing the variable would change. A request for monitor mode is answered `monitor_unsupported`.
- **The in-use check counts the unit's connections**, which the restart drops. The check (`unit_connections`) answers yes when the running unit has an established TCP connection on a port its processes listen on, loopback included. The answer is `unknown` when the unit listens on nothing over TCP, serves over UDP only, or its processes cannot be read, and no when it is not running.

## Drift and removal

The sensor checks the mitigation when it starts and on its regular check. Each of these is drift:

- the drop-in was removed or changed;
- systemd's merged view no longer gives a name the record's value, for example because a later drop-in sets it;
- the running main process does not hold the values.

Drift is reported once, as a [`mitigation.drift` event](events.md), and the sensor repairs nothing. If a later check finds the variables in force again, the mitigation is active again. A check where `systemctl` does not give the unit's environment concludes nothing (`host_read_failed`); it is not drift.

Removal deletes the drop-in, and the directory too when the apply created it and it is empty, runs `daemon-reload`, and **restarts the unit when it was running before the apply**. A unit that is not running 3 seconds after the restart fails the removal with `unit_down_after_restart`; a reload or restart that fails otherwise is `rollback_failed`. A drop-in that someone changed is left in place, and the removal answers `drift` with `host_changed`.

The mitigation survives a reboot. The sensor removes it at its expiry, when the sensor is uninstalled, and when the sensor is deleted.

## Limits

- A running service restarts at apply and at removal, which drops its connections and its work in progress.
- One service per record, and at most 8 variables.
- The sensor verifies that the service's process holds the value, not that the program reads it or acts on it.
- A variable that the unit's `EnvironmentFile=` or `UnsetEnvironment=` would override is not set (`unsupported`). One that a later drop-in sets is found only as drift.
- Services that run in containers are not changed by this.
- There is no monitor mode and no block report.

## Related pages

- [Mitigations](../mitigations.md)
- [Events](events.md)
- [Service Sandboxing](service-sandbox.md)
- [Service Network Blocking](net-service-deny.md)
- [Configuration Setting](config-set.md)
- [Linux Service Disabling](service-disable.md)
