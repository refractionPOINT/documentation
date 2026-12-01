# Deception: Managing Many Organizations

Deception is built for MSSPs and teams that run many tenants through infrastructure as code. Everything that changes what alerts lives in each organization's `ext-deception` configuration record, so one reviewed file can be pushed to every tenant with Git Sync or your own pipeline, and nothing depends on per-organization clicks or hidden state. This page covers what helps at that scale: the cross-tenant **Deception board**, shared reader allowlists, tokens declared as code, and stable refusal codes.

## The Deception board

The board shows one row per organization, across every organization you can see, with its protection state and what needs attention. Open it from **Deception** in the web app's top navigation.

### Scope and permission

- **Scope**: **All my organizations**, or one organization group you are a member or owner of.
- **Permission**: you need `ext.request` in an organization to see its row. An organization where you lack it is left out silently, never shown as an error.
- **Size**: a scope can hold at most 10,000 organizations. For a larger one, pick an organization group.
- Organizations without Deception are hidden behind a count. **Show organizations without Deception** lists them.

The sort and the filters are applied on the server over every organization in scope, so the first page already holds the top of the order and a filter is always complete; more rows load as you scroll. Paging follows the order at the time each page is read, so an organization whose numbers change while you scroll can move between pages. If an organization you were paging past by name leaves your scope, the board starts again from the first page.

**Order.** The board is sorted by live hits in the last 24 hours, most first, then by the worst status, then by hits in 7 days, so an organization that is being hit comes before one whose housekeeping is late. Click a column to sort by it. The sort and the filters are kept in the page's address, so a view can be shared.

### Statuses

Each row has one status: the first of these rules that matches, in this order. A tooltip names every reason that matched.

| Status | Reasons |
| --- | --- |
| Uninstalling | An [uninstall](operations.md#uninstalling-before-you-unsubscribe) is in progress. |
| Configuration disabled | The `ext-deception` configuration record is disabled: nothing is planned, placed or checked. |
| Not configured | No policy is enabled, no token exists and no host holds a decoy: nothing can alert yet. |
| Broken | Deception is not alerting: at least one alert path is deployed, and the `deception-alert` rule is missing or disabled (no read, modification or use of a decoy raises a detection), no alert path raises an alert, or only Delete paths still do. With nothing deployed the row reads Not configured or Needs attention, never Broken. Only a rule or a source a path needs can break it: a test that raised no detection never does (it is a [self-check](#the-self-check) warning on the host it ran on), and a path partly covered still alerts on the hosts that hold its decoy. |
| Needs attention | Alerts work, with something to fix: an alert path or token form is broken (a token form also when its daily test raised no detection), a policy is enabled but nothing is deployed yet, a shipped detection rule is missing, disabled, edited or has changed tags (the test rule included), the rules could not be checked, a path is only partly covered, or targeted hosts [can't report file activity](#hosts-that-cant-report-file-activity). |
| Unavailable | Policies select templates the organization cannot run. (A quiet source would count here too, but no source is ever judged quiet in this release: see the `blind` status in [Coverage statuses](decoys.md#coverage-statuses).) |
| Rolling out | A [rollout](operations.md#rollouts) is still running. |
| Hosts missing decoys | A targeted host is not fully protected (partial, pending, failed, skipped, no decoy yet, not reached, or restricted by ACLs), a targeted sensor has not been reached, or the host counts are lower bounds, so whether every host holds its decoys is unknown (never assumed). |
| Observing | A policy is in [observe mode](configuration.md#observe-mode): its unapproved reads and modifications alert at low priority. |
| Protected | None of the above: every alert path works, every shipped rule is in place, and every targeted host holds its decoys. No test is needed: a tenant reads Protected as soon as its decoys are in place, whether or when it was tested. |

Observing comes after every problem status, so it never hides a problem, and a healthy organization in observe mode reads Observing, not Protected. An **Observing** badge is also shown next to any other status.

**Filtering by status.** A row shows one status, but the filter and the counts on the totals strip match every status any of the row's reasons names. An organization that needs attention and also has hosts missing decoys is found by both filters and counted under both. `fleet_summary` returns each row's `statuses` (every status its reasons name, its own status first; `[protected]` when none) and, in the rollups, `orgs_with_status` (per status, the organizations whose `statuses` hold it). These counts can add up to more than the number of organizations. `orgs_by_status` still counts each organization once, by its status.

The board adds three states of its own: **Pending first run** (subscribed, but its first summary has not been computed yet, or that computation failed, with the reason), **Datacenter unavailable** (a datacenter did not answer, or runs an older Deception that cannot answer the board), and **No Deception**.

### One verdict

Each row also has a verdict, the same one the organization's **Coverage** tab and **Overview** show: **Working** (no reason in the table above matches, other than the four named below that never change the verdict: every alert path works, every shipped rule is in place, nothing is unavailable, and every targeted host holds its decoys; no test condition), **Working, with gaps** (a reason of Not configured, Needs attention, Unavailable or Hosts missing decoys matches: alerts work with gaps, or, for Not configured, nothing is set up to alert yet), or **Not alerting** (the Broken status). Four reasons never change the verdict: observe mode, a running rollout round (`deploy_in_progress`), an uninstall in progress (`uninstalling`) and a disabled configuration (`config_disabled`); the verdict of such a row comes from its other reasons. Hosts the round has not reached yet still count (`rollout_incomplete`). A missing, old or failed template test is never a reason: the daily test is a [self-check](#the-self-check) that says what it found. Only a token form whose test raised no detection is broken (`drop_form_broken`). `verdict.reasons` never includes `deploy_in_progress`, `uninstalling` or `config_disabled`. It includes `observe_mode` when a policy observes, so the Coverage tab can say so, but that reason never changes the verdict. `fleet_summary` returns it as `verdict: {state, reasons}` (`working`, `gaps`, `not_alerting`), and an organization-wide [`coverage`](requests.md#coverage) returns the same object.

### Columns and freshness

Columns: Organization, Status, Hits 24h, Hits 7d, Last hit, Alert paths, Hosts with decoys, Mode, Active tokens and Self-check. Hits come first. **Alert paths** gives the number broken (by a rule or a source), unverified and unavailable. A totals strip above the rows adds them up across the scope: organizations by status (click one to filter), hosts with decoys, live and observe hits, active tokens, what needs attention and the oldest summary. **Show only** narrows the board to organizations that are broken, unverified, with a rollout not complete, observing, with hosts that can't report file activity, or hit in 24 hours or 7 days.

- **Hits and the self-check are live**: they are read when the board loads.
- **The coverage half of a row** (sensors, paths, rules, rollout, mode) is computed by the organization's daily run, and again whenever someone opens that organization's **Coverage** tab. It is also recomputed about 30 seconds after a subscribe, a configuration change, the start or end of a rollout round, and a save, enable, disable or delete of one of the shipped `deception-*` detection rules: a tenant whose alert rule is switched off reads **Not alerting** within about a minute. Rule writes within about 25 seconds of each other, such as an IaC push of every shipped rule, share one recomputation. If that recomputation is lost, the extension asks for it again within about 30 minutes. With nothing changing, a row can be up to about a day old. Letting a rule's expiry pass is not a write, so the board sees it at the next daily run. **As of** says when the row was computed. If a later computation failed, the row keeps the earlier numbers and shows **Last run failed** with the reason.
- **Hosts with decoys** is the number of hosts that hold a placed or verified decoy of an enabled policy, out of the distinct hosts the enabled policies target (`coverage.sensors`, see [`coverage`](requests.md#coverage)). It is not the billing count, and it says how far the rollout got, not how many hosts a decoy has been verified on. The billed covered-sensor count of the last completed UTC day, at its peak, is in the organization's side panel.
- A count shown as `≥N` is a lower bound: the extension stopped counting at a bound, so the real number can be higher.
- The targeted hosts are counted from the platform's resolution of the policies' targeting, which the extension reuses for up to a minute: a change to a host's tags or enrollment in the minute before a computation (added or removed) can show only at the next one.
- **Mode** reads Live, or "Observing N of M" when N of the M enabled policies observe on-host reads (a policy that alerts on use only is not counted). They stay there until you set `mode: live`.

**Details** on a row opens a side panel next to the table (over it on a narrow window) without leaving the board. It shows why the row has its status, its numbers (hosts with decoys, alert paths with the broken ones, mode, hits, tokens, the last self-check, covered sensors for billing, and when the coverage was computed and by what), the top reasons, the requirement missing most often (for example "Subscribe ext-exfil"), and links to the organization's Deception page and its cases.

### Hosts that can't report file activity

Some sensors send no file events at all, so a read, modification or deletion of a decoy on that host can never alert, whatever the rules say:

- A Linux or macOS sensor with **no kernel monitoring**: for example a sensor in a Linux container without the privileges it needs (an unprivileged LXD or ChromeOS container), or a Mac whose system extension is not running.
- A **Windows sensor whose kernel acquisition is not running** (its driver is not loaded on that host).
- A **Windows sensor 5.2.2 to 5.3.15, or 5.4.0 to 5.4.2** (see [Sensor versions](decoys.md#sensor-versions-windows)).

Each host's inventory finds this out from the sensor itself (`get_debug_data`). The board row counts the targeted hosts in this case that hold, or are due, a decoy whose read or modification alert this takes away. A decoy that also has a use alert is still placed for it, so those hosts still alert when its credential is used. A decoy whose only alerts are reads and changes (a wallet file, for example) is not placed there at all. Either way the row is never **Not alerting** for this alone, and the verdict is **Working, with gaps**. Above zero, the row reads **Needs attention**, reason `hosts_no_file_events`, "N hosts can't report file activity". A sensor version gap clears only when you upgrade the sensor, at the host's next daily inventory. A kernel monitoring gap can clear on its own: kernel monitoring often starts a few minutes after a sensor enrolls, so the extension asks a host whose inventory found none again, 5, 10, 20, 40, 80, 160 and 320 minutes after that inventory (at most 7 times a day, during a deploy or by the 30-minute rollout rule, so about 30 minutes can pass after the check is due). When the sensor then reports monitoring, the host leaves the count and its decoys alert on reads and changes again, with no new deploy. A host that never gets kernel monitoring stays counted. Not counted:

- A host whose sensor did not answer the question.
- A host in a sensor mode that turns the file collectors off, such as `lc:epp`: its coverage says the sensor mode instead.
- A host that takes no decoy at all, such as a sleeper or response-mode sensor or a Kubernetes DaemonSet sensor: it says why on its own row.
- A template that does not fit the host, such as a Linux-only template on a Windows host.

The extension records, per host, which policies this affects: those that target the host with a template whose read or modification alert it takes away. A policy's own count (its **Coverage** view, or `list_hosts` with that `policy`) counts only the hosts where that policy is affected. A host is counted from its first deployment pass after the check exists, and the row shows it at its next computation (see [Columns and freshness](#columns-and-freshness)).

Limits of the count: it follows each host's last deployment pass, so a host you exclude by tag stays counted until its next pass (the next rollout round, or when an offline host reconnects), and a host whose sensor was fixed stops being counted at its next daily inventory. It covers at most 5,000 hosts per organization: past that the number is a lower bound (shown as `≥N`, with `file_events_unavailable_exact` false).

What to do, per policy:

- **Exclude those hosts** from the policy's targeting, for example by tag or platform. They then stop being counted.
- **Or accept the gap**: those hosts alert on credential use only, and get no decoy of a template that alerts only on reads and changes. The row stays **Needs attention** while they are targeted.
- On the affected **Windows versions**, upgrading the sensor (5.3.16 or later, or 5.4.3 or later) fixes it.
- For a host with **no kernel monitoring** or whose **kernel acquisition is not running**, an upgrade does not help. The host itself has to give the sensor what it needs: a privileged container, an approved system extension on the Mac, or the sensor's driver loaded on Windows.

To see which hosts they are, call [`list_hosts`](requests.md#list_hosts) with `file_events_unavailable: true`. The host's own page keeps saying "unavailable on this sensor" on its read and modify paths. `fleet_summary` returns the count in each row's `hosts`: `file_events_unavailable`, and `file_events_unavailable_exact` (false when the count is a lower bound). An organization-wide [`coverage`](requests.md#coverage) returns the same two fields in `sensors`. Both are absent when the count is not known.

### The self-check

Deception tests itself every day: the daily run fires each policy's test decoys and each token form's hidden test token (see [Test-fire](detections.md#test-fire)), and **Run self-check** (`test_fire`) runs it now. This is a background check. A template's test, missing, old or failed, never decides a status or the verdict, so a tenant you just pushed by infrastructure as code reads its real status at once, and a tenant whose test host is offline is not flagged for it. What it can still raise:

- A **token form** whose latest test raised no detection is broken (**Needs attention**, `drop_form_broken`): its test goes through your organization's own webhook adapter, which nothing else checks.
- A **template's** test that raised no detection while every rule and source the path needs is fine is a warning on the host it ran on (note code `test_not_proven`): in the path's coverage item and on that host in the host list (`list_hosts`' `warnings`). It never changes the host's status or a board count. The one count it does change is billing: such a path does not count toward covering a host (see [Billing](operations.md#billing)), so a failed test can only lower the bill. A host that went offline, or a sensor that did not report the touch in time, is the usual cause; the next test settles it.
- The `deception-test` rule missing or disabled is a shipped rule you disabled, like any other (**Needs attention**, `test_rule_off`): no test runs until it is back.

`fleet_summary` returns each row's `self_check` (an organization-wide [`coverage`](requests.md#coverage) returns the same object):

| Field | Meaning |
| --- | --- |
| `last_run_at` | When the self-check last started tests (daily, or manual: a policy's `test_fire` or a token's **Send a test hit**). Absent when it never ran. |
| `result` | `passed`, `problems` (`problems` is above 0), `not_run` (the latest run started no test, `not_run_reason` says why, for example `test_rule_off`) or `never`. |
| `problems` | How many alert paths and token forms raised no detection at their latest test (of the first 1,000 tested paths; token forms are always among them). A test that ran while `deception-test` was off proves nothing either way and is not counted. |
| `not_run_reason` | With `not_run` only. |

These are plain facts with no time limit: an old result is not a problem. To see each path's latest result, use [`list_test_paths`](requests.md#list_test_paths).

If a datacenter does not answer, its organizations are listed with no numbers and the totals are marked partial. The board can be reloaded about once every two minutes at the largest scope; past its rate limit it asks you to wait a minute.

## Shared approved readers

Approved readers (indexers, backup agents, antivirus) are usually the same across your tenants. Keep them in one [Lookup](../../../../7-administration/config-hive/lookups.md) and reference it from every organization's configuration instead of copying entries:

```yaml
reader_allowlist:
  - lookup: mssp-approved-readers
    comment: shared approved readers
```

The Lookup must exist in each organization that references it (sync it with the configuration). See [Reader allowlist](configuration.md#reader-allowlist) for its format, bounds and failure behavior, and for the one-time re-key that organizations subscribed before Lookup support need.

## Tokens as code

Declare tokens in the configuration's `drops` list and they are created, updated and deleted by name in every organization the record goes to. Reverting a commit within 90 days restores the same tokens. See [Declare tokens in the configuration](drops.md#declare-tokens-in-the-configuration).

## Rollouts finish on their own

After a push, every targeted sensor of a large tenant is reached by a paced rollout that runs to its end with no further request. See [Rollouts](operations.md#rollouts).

## Automation and refusal codes

Every refusal carries a stable code next to its English sentence, so a pipeline or an AI agent can react to the code and never has to match text. See [Errors and refusal codes](requests.md#errors-and-refusal-codes).

## Upgrades never change your rules silently

A new release never replaces a detection rule it installed earlier. `plan` shows a shipped rule whose newer version differs in content as `modified`, and `deploy` with `apply_pack` applies it when you choose. Naming a shipped rule in `apply_pack` (or sending `apply_all_pack`, or `restore_rules`) also **enables** it, so a pipeline that keeps a shipped rule switched off on purpose must not name it. See [Upgrading](operations.md#upgrading).
