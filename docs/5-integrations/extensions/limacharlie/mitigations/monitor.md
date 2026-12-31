# Monitor Mode: Judging a Window

A mitigation in monitor mode is live on the host and blocks nothing. Each time it would have blocked something, it reports that instead. After a window of time you look at what it reported and decide whether to turn it on. This page covers how to read that result and what to do about it. For how a monitor proposal reaches hosts, see [Mitigations](../mitigations.md).

A good mitigation almost never would-blocks. A hit means one of three things: someone tried it by hand, an attacker tried the thing you are blocking, or something in production depends on it and enforcing would break it. A [test](#run-a-test) the sensor makes itself is marked **Test** and is never a hit. The extension helps you tell which.

While a host monitors it is **not protected**, and its finding is not marked mitigated. Monitor mode is a way to learn what enforcing would do. It is not a lighter form of protection.

## The result at a glance

Open a monitor proposal, or a record that has monitoring hosts, and look at **Monitor results**. It gives:

- one sentence: the [verdict](#the-verdict) for the whole fleet;
- the counts it rests on: hosts clean, hosts that would have blocked, hosts still in their window, hosts not fully observed, and the total number of would-blocks;
- when the last open window ends, with the time zone named;
- **What tried it**: the processes behind the hits, grouped across hosts.

On a record page, the result adds up every open monitor proposal of that record. In a proposal, it covers that proposal only.

## The verdict

The verdict is one of five fixed outcomes. There are no thresholds to tune: the rule is the same in every organization. A sixth value, `not_observed`, appears in the API when no host is observing (see below).

| Verdict | What it says | What to do |
| --- | --- | --- |
| **Still watching** | Nothing would have been blocked so far, and some hosts are still in their window. | Wait. A hit on any host ends the wait: hits decide before the windows do. |
| **No hits** | Every window finished and nothing would have been blocked. Enforcing is unlikely to break anything these hosts did during the window. | Promote the hosts to enforce. The result only covers what the hosts did during the window: a job that runs monthly is not seen by a 24-hour window. Choose a [window](#the-monitor-window) that covers your business rhythm. |
| **No hits, not fully observed** | Every window finished with no hit, but some hosts may have missed events (the sensor could not observe everything during the window). A quiet window proves less on those hosts. | Open the hosts listed as not fully observed. Promote the others, and run the monitor again on the rest, or enforce them knowingly. |
| **Hits on one host** | Exactly one host would have blocked something. | Look at that host: it is either an attack, or one machine that needs what the mitigation blocks. Open **What tried it** and the host's Timeline. If it is an attack, investigate. If it is a legitimate dependency, promote the clean hosts: `include: clean` leaves this host out, because a host with a hit is not clean. |
| **Hits on several hosts** | Two or more hosts would have blocked something. Enforcing would likely break something they use. | Do not promote everything. Read what tried it: the same process on many hosts is usually a real dependency. The record may need changing, or this mitigation may not suit these hosts. If the process looks like an attack instead, investigate it. |

Two details about how the verdict is decided:

- Hits win. A hit on one host while others are still in their window is **Hits on one host**, not **Still watching**.
- A host that cannot monitor (the sensor does not support the mitigation, or the apply failed) never holds a verdict open. The console says so next to a quiet verdict, for example "No hits on the 40 observed hosts; 3 not observed". Check those hosts before you treat the result as covering the fleet.

The console also shows a few lines for the moments between these outcomes: no host has started monitoring yet, every host is already being switched to enforce, or the rollout is still reaching hosts.

## What tried it

When a host would-block, the sensor says what triggered it. The host panel lists up to five distinct causes per host, newest first, each with:

| Field | Meaning |
| --- | --- |
| Process | The program that made the attempt. |
| Command line | Its command line, when the sensor reports one. |
| User | A Windows account SID, else the account name the Linux sensor reads for the user id, or `uid:<n>` when only the numeric id is known. |
| Parent process | The program that started it. |
| Target | What was hit: a kernel module, a port, a socket family, a service, a scheduled task, a driver, a file, a web path, a file read, a kernel feature, a Defender rule or a URL scheme. For a write that would have been refused it is the file written, and the process is the program that wrote it. |
| First source address | For a blocked inbound connection or web request, where it came from. |
| Count, first and last time | How many times and when. |

A field the sensor did not report stays empty. The extension never fills one in by guessing.

Two attempts are the same cause when they share the kind of attempt, the process, the user and the target. A new cause is recorded at once. A repeated one updates its count about every 10 minutes. The count of would-blocks for the host stays exact, even when the list is capped at five.

**Grouped across hosts.** The Monitor results block groups causes across the fleet, so a dependency reads as one line: "`systemd-modules-load`, as root, on 38 hosts, 4,100 times". The five biggest groups are shown, ordered by the number of hosts, then by count, then by how recent they are. For blocked web requests and inbound connections the line names where the latest one came from: "Web requests (latest from 203.0.113.7) on 2 hosts, 6 times". That is one address, the most recent; other requests in the group, on the same host or others, may have come from elsewhere, and each host's own list shows its first source.

**Open in the host's Timeline.** From a host's culprit list, **Open in the host's Timeline** jumps to that host's Timeline at the time of the hit, filtered to the `MITIGATION_WOULD_BLOCK` event. There you see the same attempt in context: what else ran on the host just before and after.

## What can be monitored

Not every action has a monitor mode. A request for monitor mode on one that has none is answered `monitor_unsupported` and nothing is written. [Action types](../mitigations.md#action-types) describes each type. Monitor mode needs sensor version 5.5.0 or later on Linux and 5.5.1 or later on Windows. The action types that arrived in 5.6.0 need 5.6.0 on every platform.

| Action | Monitor mode |
| --- | --- |
| [File write blocking](file-write-deny.md) (`file_write_deny`) | Yes, on Linux, macOS and Windows. Would-blocks are `file_write`. |
| [File read blocking](file-read-deny.md) (`file_read_deny`) | Yes, on Linux, macOS and Windows. Would-blocks are `file_read`. |
| [Kernel feature blocking](kernel-feature-deny.md) (`kernel_feature_deny`) | Yes. Would-blocks are `kernel_feature`. |
| [Defender ASR rules](asr-rule-set.md) (`asr_rule_set`) | Yes, through Defender's audit mode. Would-blocks are `asr`. |
| [URL scheme disabling](url-scheme-disable.md) (`url_scheme_disable`) | Only where the scheme's handler is a program started with the address; any other scheme is answered `unsupported` with `monitor_unavailable`. Would-blocks are `url_scheme`. |
| [Blocking children by location](exec-deny-by-location.md) and the other forms of `windows_exec_deny` | Yes. Would-blocks are `exec`. |
| [Port blocking](net-port-deny.md) (`net_port_deny`) | Yes, on Linux and Windows. Would-blocks are `ingress`, and on Linux `bind`. |
| [Socket family blocking](socket-family-deny.md) (`socket_family_deny`) | Yes. Would-blocks are `socket_family`. |
| [Kernel module blocking](module-block.md) (`module_block`) | Yes. Would-blocks are `module_request` or `modprobe_exec`, and `modprobe_user` for a user's `modprobe` command. |
| [Linux service disabling](service-disable.md) (`service_disable`) | Yes. Would-blocks are `unit_running` and `unit_start`. |
| [Windows service disabling](windows-service-disable.md) (`windows_service_disable`) | Yes. Would-blocks are `service_running` and `service_start`. |
| [Scheduled task disabling](scheduled-task-disable.md) (`scheduled_task_disable`) | Yes. Would-blocks are `task_running` and `task_run`. |
| [Kernel driver disabling](driver-disable.md) (`driver_disable`) | Yes, with the sensor's kernel driver loaded. Would-blocks are `driver_loaded` and `driver_load`. |
| [File permission tightening](file-mode.md) (`file_mode`) | On Linux, for a record that removes only execute, setuid or setgid bits. Would-blocks are `file_exec`. A record that sets `owner` or `group` is answered `monitor_unsupported`, and one that removes a read or write permission, or a host without process events, is answered `unsupported` with `monitor_unavailable`. |
| [RPC interface blocking](rpc-interface-deny.md) (`rpc_interface_deny`) | No: an RPC call is reported only by a host-wide audit policy the sensor does not change. |
| [Service sandboxing](service-sandbox.md) (`service_sandbox`) | No: systemd has no audit mode for a sandbox. |
| [Web path blocking](web-path.md) with header conditions | No: access logs carry no request headers. Path rules without headers can be monitored. |
| macOS `exec_deny` | No. |
| [`registry_set`](registry-set.md), [`sysctl_set`](sysctl-set.md), [`config_set`](config-set.md), [`net_service_deny`](net-service-deny.md), [`unit_environment`](unit-environment.md), [`launchd_disable`](launchd-disable.md), [`preference_set`](preference-set.md) | No. |

On macOS, `file_write_deny` and `file_read_deny` are the only types that can be monitored. A Mac answers a monitor request for `net_port_deny` or `file_mode` as `unsupported` with `monitor_unavailable`.

## The monitor window

The window is how long each host is watched before its result counts. It starts when the sensor confirms the monitor is in place on that host. It is your choice, and the extension does not override what the author of a record asked for.

The window is chosen in this order. The first one that is set wins:

1. The window set on the proposal, when you propose by hand (**Monitor window** in the propose dialog, or `monitor_for` on the `propose` request).
2. The record's own `monitor_for`, set by whoever wrote it, including an AI agent.
3. The organization's default window, `monitor.default_window` in the extension configuration (**Default monitor window** in the **How this org runs** settings, under Monitoring).
4. 24 hours.

Auto-propose has no one to choose: it uses the record's window, then the organization's default, then 24 hours.

Whatever its source, a window is `10m` to `30d`, and it always ends before the mitigation's own expiry (with a margin of up to an hour, never more than half the lifetime). A record with `expires_after: 24h` and a requested window of 48 hours watches for 23 hours. A proposal shows the window it froze and where it came from: the proposal, the record, the organization's default, or the built-in default.

A window is complete only once a read of the host taken after the end confirms it. Hosts then classify as `clean` (nothing would have blocked and nothing was missed), `would_block` or `incomplete`. A host that would-blocks is classified at once, without waiting for the window to end.

You promote clean hosts to enforce from the web app or with the `promote` request. See [Monitor mode](../mitigations.md#monitor-mode) for the promotion rules, or turn on `monitor.auto_promote` to promote clean hosts without a person. When an [AI review](ai-review.md) has put a hold on the run, a person's promote confirms the holds it lifts and is refused `holds_changed` if they changed in the meantime: see [When a person overrides it](ai-review.md#when-a-person-overrides-it).

## Detection on a would-block (optional)

By default a would-block creates events and shows up in the console, and nothing else. If you want a detection, and a case when Cases is installed, turn on `monitor.would_block_detection`.

When it is on, the extension installs a managed rule named `ext-mitigation-cases-monitor` in your organization's D&R rules, where you can see it like the other rules the extension installs. The rule creates a detection named `mitigation-would-block`. It creates a case only when the Cases extension is installed: Cases then groups the detections into one case per host and mitigation. Without Cases the rule creates the detection and nothing else. It does this when:

- a monitoring host reports a would-block (at most once per host and mitigation per 10 minutes, except a new cause, which is reported at once, up to five per host; never for a test), or
- a host's window ends and the host is not clean.

The detection carries the mitigation id, its CVEs, the kind of attempt, the target and the process. A clean window creates nothing.

The case that the first detection of a host and mitigation creates opens with a summary: the host, the mitigation, what tried it and how many times (or that the host's window ended not clean), and a link that opens the mitigation's card in the console. A detection that joins an existing case leaves its summary as it is. To have an AI agent read the hits and add its findings to that case, see [AI review of monitor hits](ai-review.md).

When it is off, the extension removes the rule. An organization that had this rule from an earlier version loses it the first time the extension's scheduled pass runs, unless it turns the option on.

To turn it on, use **Report a detection on each would-block** in **How this org runs** on the Mitigations page, or set it in the configuration, which Git Sync can carry:

```yaml
monitor:
  would_block_detection: true   # default false
  default_window: 24h           # 10m to 30d
```

Saving the configuration needs `ext.conf.set`. The change emits a `mitigation.config_changed` event like any other configuration change.

Until you turn this on there is no alert on a would-block, and no case. If you want your own routing instead, write a D&R rule on the `mitigation.would_block` event: see [Events](events.md).

## Run a test

A quiet monitor window has a weak spot: it may be quiet because the monitor is not watching, not because nothing happened. **Run a test** closes that gap. The sensor makes a harmless attempt of the very thing the monitor watches for, through the same path a real attempt takes, and the monitor reports it. The sensor marks the report as its own test, so a test hit is shown as **Test** and never counts as a would-block: not in the host's count, not in the verdict, not in a promotion decision, and never as a detection.

### What you need

- **A sensor that runs tests.** Sensor version 5.5.0 or later. Older sensors cannot run a test: the host reports `test_supported: false` and the console shows no button on it. A host whose sensor was upgraded shows the button again once the sensor next reports the mitigation (its next list or reply).
- **Your own permissions.** The test is a task sent to each sensor with your own access, not with one the extension holds. You need `mitigation.get` and `sensor.task`. Without `sensor.task`, every host answers that you cannot task sensors, and nothing is sent. An API key needs the same two permissions.
- **A host that is monitoring the record's current version.** A host that is not monitoring, or that monitors an older version of the record, answers that it cannot be tested: propose the current version first.
- **An organization that collects `MITIGATION_WOULD_BLOCK`.** The test's result arrives as that event.

In the console, **Run a test** is on a monitoring host's panel, and for the canaries of a monitor proposal. From the API, use the `test_monitor` request with the mitigation `id` and 1 to 20 host ids (`sids`).

### What it tests

Tests run on Linux hosts, for two kinds of mitigation:

- **Block a kernel module**: the sensor runs `modprobe` for the module with no configuration and no module directory, so nothing loads.
- **Deny a TCP port** (without allowed sources): the sensor binds the port on `127.0.0.1` for an instant and never listens.

Every other kind of mitigation, and Windows and macOS hosts, answer that no harmless test exists, with the reason: a test would start the service, load the module through a socket, run the blocked program, or reach the application. A port rule with allowed sources has no test either, because the host cannot connect to itself from outside the list, and a UDP port has none because a bound UDP socket receives datagrams.

One test runs per host at a time. A host where another monitor watches the same module or port is not tested, because that monitor would count the attempt as a real hit. A host where another mitigation already enforces the port is not tested either, because the bind would be refused for real.

### The result

A test on a host shows as (the API value of `last_test.result` in brackets):

| Result | Meaning |
| --- | --- |
| **waiting** (`pending`) | Sent; the result usually takes seconds, at most five minutes. |
| **seen** (`seen`) | The monitor reported the attempt at the time of the test. |
| **not seen** (`not_seen`) | The sensor made the attempt and the monitor did not report it in time. The detail says what went wrong: the monitor did not see it, or it saw it but the report never reached the cloud (check that the organization collects `MITIGATION_WOULD_BLOCK`). |
| **unavailable** (`unavailable`) | The host could not run the test: the sensor's reason, no answer within five minutes (the host was offline or busy), or the host stopped monitoring. |

A test result describes a past attempt. For current protection, check the host state. **Monitoring** records what would be blocked, **Applied** means the change was made, and **Removed** means the mitigation is no longer on that host. The test result can remain visible after promotion or removal.

Each test emits `mitigation.test_started` and `mitigation.test_result`. They are not filed as cases.

## Reference

| Item | Details |
| --- | --- |
| `monitor.would_block_detection` | Boolean, `false` by default. Creates the `ext-mitigation-cases-monitor` rule. |
| `monitor.default_window` | `<n>m`, `<n>h` or `<n>d`, `10m` to `30d`. Empty means `24h`. |
| `propose` with `monitor_for` | Same form. Only for a monitor proposal: any other proposal refuses it. |
| `monitor_window_source` | On a proposal: `proposal`, `record`, `org` or `default`. |
| `status` with `proposal_id` | A monitor proposal returns `monitor_verdict`: `{verdict, hosts_total, hosts_pending, hosts_in_window, hosts_clean, hosts_would_block, hosts_incomplete, hosts_promoting, hosts_promoted, hosts_unobserved, would_block_total, window_ends_at, top_culprits}`. Each of `top_culprits` is `{kind, process_path, user, target, hosts, count, last_at, source}`: `source` is where the group's latest would-block came from (an inbound address, a web client), `""` when the kind has none. |
| `status` with `id` | The record's `monitor_verdict`, added up over its open monitor proposals. Absent when it has none. |
| `verdict` | `in_progress`, `no_hits`, `incomplete`, `one_host`, `several_hosts` or `not_observed` (no host is observing: all are being promoted, already enforcing, or cannot monitor). First match wins, in this order: `several_hosts`, `one_host`, `in_progress`, `incomplete`, `no_hits`, `not_observed`. |
| `would_block_culprits` | On each host row: up to five of `{kind, process_path, command_line, user, parent_path, target, source, count, first_at, last_at, test}`. `source` is the first address seen; `last_source` appears once a later attempt came from another address (`""` when the sensor could not read it). |
| `would_block_count` | The would-blocks that count. Tests are left out. While the window is open it is at least what the host's culprit lines add up to, so `would_block_total` agrees with them; the sensor's exact total replaces it when the window's last read reports more. |
| `would_block_test_count` | On each host row: how many of the sensor's own tests its monitor saw. Informational. |
| `test_supported` | On each host row: whether a test can run there (monitoring the record's current version, a kind with a test, a sensor that runs tests). |
| `test_monitor` | `{id, sids}` (1 to 20 hosts). Needs `mitigation.get` and `sensor.task`: the test is sent with the caller's own access. Answers `{test_id, hosts: [{sid, state, detail}]}` with `sent`, `refused` or `unavailable` per host. |
| `last_test` | On each host row: `{test_id, at, result, detail}`, result `pending`, `seen`, `not_seen` or `unavailable`. |
| `mitigation.would_block` event | Carries the `culprit`. |

`status` with `state: monitoring` and `monitor: would_block`, with a `proposal_id` or an `id`, lists exactly the hosts that would have blocked.
