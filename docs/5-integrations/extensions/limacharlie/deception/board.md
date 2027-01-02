# Deception: Managing Many Organizations

Deception is built for MSSPs and teams that run many tenants through infrastructure as code. Everything that changes what alerts lives in each organization's `ext-deception` configuration record, so one reviewed file can be pushed to every tenant with Git Sync or your own pipeline, and nothing depends on per-organization clicks or hidden state. This page covers what helps at that scale: the cross-tenant **Deception board**, shared reader allowlists, tokens declared as code, and stable refusal codes.

## The Deception board

Open **Deception** in the web app's top navigation. The **Organizations** view has one row per organization, across every organization you can see, with its protection state and what needs attention. The **By issue** view [groups the issues across organizations](#review-issues-across-organizations).

### Scope and permission

- **Scope**: **All my organizations**, or one organization group you are a member or owner of.
- **Permission**: you need `ext.request` in an organization to see its row. An organization where you lack it is left out silently, never shown as an error.
- **Size**: a scope can hold at most 10,000 organizations. For a larger one, pick an organization group.
- Organizations without Deception are hidden behind a count. **Show organizations without Deception** lists them.

The sort and the filters apply to every organization in scope, so a filter is always complete; more rows load as you scroll.

**From the CLI.** `limacharlie deception fleet`, in the CLI from version 5.20.0, reads the same board:

```bash
limacharlie deception fleet --sort status --status broken --status needs_attention
limacharlie deception fleet --group "$GROUP_ID" --sort hits24h
```

`--status`, `--only`, `--site`, `--query`, `--issue` and `--include-no-deception` filter the whole scope, and a filter without `--sort` sorts by `hits24h`. `--issue` lists the organizations with one issue, for example `--issue pack_rule_broken` (run `limacharlie deception fleet --help` for the keys). `--dir` sets the direction and `--limit` the rows per page. Pass the answer's `next_cursor` as `--cursor` for the next page. The command fails rather than print an unfiltered board when a datacenter cannot apply a filter.

**Order.** The board is sorted by live hits in the last 24 hours, most first, then by the worst status, then by hits in 7 days, so an organization that is being hit comes before one whose housekeeping is late. Click a column to sort by it. The sort and the filters are kept in the page's address, so a view can be shared.

### Review issues across organizations

Select **By issue** to find a problem that affects several customers. Choose all your organizations or a group. Each row counts the organizations with that issue and, for some issues, the affected hosts, rules or alert paths. The counts cover the whole scope, not only the rows loaded so far. An organization that is uninstalling, or whose configuration is disabled, has no issues here.

For example, find **Missing or disabled rules** and select **View orgs**. Select an organization to open its **Health** page, find the rule and review the proposed fix. If you manage rules as code, check the shared configuration before you change individual organizations.

An organization counts once per issue and can appear in several rows, so do not add up the rows. A count shown as a lower bound means more may be affected. **Incomplete placement** leaves out hosts that only wait to come online. If a datacenter does not answer, its organizations are not counted: check again later.

The view uses each organization's [latest summary](#columns-and-freshness). Its [**Health** page](../deception.md#investigate-an-issue) also shows problems from the deployment plan, which the board does not have.

In the API, `fleet_summary` returns the same counts in `rollups.board.issues`: per issue key, `orgs`, `affected` (absent when there is no count) and `at_least`. `board.issue` lists only the organizations with one issue.

### Statuses

Each row has one status: the first of these rules that matches, in this order. A tooltip names every reason that matched.

| Status | Reasons |
| --- | --- |
| Uninstalling | An [uninstall](operations.md#uninstalling-before-you-unsubscribe) is in progress. |
| Configuration disabled | The `ext-deception` configuration record is disabled: nothing is planned, placed or checked. |
| Not configured | No policy is enabled, no token exists and no host holds a decoy: nothing can alert yet. |
| Not alerting (`broken` in the API and CLI) | Deception is not alerting: at least one alert path is deployed, and the `deception-alert` rule is missing or disabled (no read, modification or use of a decoy raises a detection), no alert path raises an alert, or only Delete paths still do. With nothing deployed the row reads Not configured or Needs attention, never Not alerting. Only a rule or a source a path needs can break it: a test that raised no detection never does (it is a [self-check](#the-self-check) warning on the host it ran on), and a path partly covered still alerts on the hosts that hold its decoy. |
| Needs attention | Alerts work, with something to fix: an alert path or token form is broken (a token form also when its daily test raised no detection), a policy is enabled but nothing is deployed yet, a shipped detection rule is missing, disabled, edited or has changed tags (the test rule included), the rules could not be checked, a path is only partly covered, or targeted hosts [can't report file activity](#hosts-that-cant-report-file-activity). |
| Unavailable | Policies select templates the organization cannot run. |
| Rolling out | A [rollout](operations.md#rollouts) is still running. |
| Hosts missing decoys | A targeted host is not fully protected (partial, pending, failed, skipped, no decoy yet, not reached, or restricted by ACLs), a targeted sensor has not been reached, or the host counts are lower bounds, so whether every host holds its decoys is unknown (never assumed). |
| Observing | A policy is in [observe mode](configuration.md#observe-mode): its unapproved reads and modifications alert at low priority. |
| Protected | None of the above: every alert path works, every shipped rule is in place, and every targeted host holds its decoys. No test is needed: a tenant reads Protected as soon as its decoys are in place, whether or when it was tested. |

Observing comes after every problem status, so it never hides a problem, and a healthy organization in observe mode reads Observing, not Protected. An **Observing** badge is also shown next to any other status.

**Filtering by status.** A row shows one status, but the filter and the counts on the totals strip match every status any of the row's reasons names. An organization that needs attention and also has hosts missing decoys is found by both filters and counted under both. `fleet_summary` returns each row's `statuses` (every status its reasons name, its own status first; `[protected]` when none) and, in the rollups, `orgs_with_status` (per status, the organizations whose `statuses` hold it). These counts can add up to more than the number of organizations. `orgs_by_status` still counts each organization once, by its status.

The board adds three states of its own: **Pending first run** (subscribed, but its first summary has not been computed yet, or that computation failed, with the reason), **Datacenter unavailable** (a datacenter did not answer, or runs an older Deception that cannot answer the board), and **No Deception**.

### One verdict

Each row also has a verdict, the same one the organization's **Coverage** tab and **Overview** show:

- **Working**: every alert path works, every shipped rule is in place, nothing is unavailable, and every targeted host holds its decoys.
- **Working, with gaps**: a reason of Not configured, Needs attention, Unavailable or Hosts missing decoys matches. Alerts work with gaps, or, for Not configured, nothing is set up to alert yet.
- **Not alerting**: the status of the same name.

Observe mode, a running rollout round, an uninstall in progress and a disabled configuration never change the verdict by themselves; hosts the round has not reached yet still count. A missing, old or failed template test never changes it either: the daily test is a [self-check](#the-self-check) that says what it found. Only a token form whose test raised no detection is broken (`drop_form_broken`). `fleet_summary` returns the verdict as `verdict: {state, reasons}` (`working`, `gaps`, `not_alerting`), and an organization-wide [`coverage`](requests.md#coverage) returns the same object.

### Columns and freshness

Columns: Organization, Status, Hits 24h, Hits 7d, Last hit, Alert paths, Hosts, Active tokens and Self-check. Hits come first. A narrow window hides Last hit, Active tokens and Self-check. **Alert paths** gives the number broken (by a rule or a source), partial and unavailable. A totals strip above the rows adds them up across the scope: organizations by status (click one to filter), hosts protected, live and observe hits, active tokens, what needs attention and the oldest summary. **Show only** narrows the board to organizations with partial alert paths, a rollout running, hosts missing decoys, hosts that can't report file activity, a policy in observe mode, live hits in 24 hours, or any hits in 24 hours or 7 days.

- **Hits and the self-check are live**: they are read when the board loads.
- **The coverage half of a row** (sensors, paths, rules, rollout, mode) is computed by the organization's daily run, whenever someone opens that organization's **Coverage** tab, and about 30 seconds after a subscribe, a configuration change, the start or end of a rollout round, or a change to one of the shipped `deception-*` detection rules. A tenant whose alert rule is switched off reads **Not alerting** within about a minute. With nothing changing, a row can be up to about a day old. **As of** says when the row was computed. If a later computation failed, the row keeps the earlier numbers and shows **Last run failed** with the reason.
- **Hosts** is the number of protected hosts (hosts with a verified decoy) out of the hosts the enabled policies target. It also says when a protected host still misses a decoy of another template. It is not the [covered-sensor count](operations.md#billing), which is in the organization's side panel.
- A count shown as `≥N` is a lower bound.
- **Mode**, in the side panel, reads Live, or "Observing N of M" when N of the M enabled policies observe on-host reads (a policy that alerts on use only is not counted).

**Details** on a row opens a side panel next to the table (over it on a narrow window) without leaving the board. It shows why the row has its status, its numbers (hosts with decoys, alert paths with the broken ones, mode, hits, tokens, the last self-check, covered sensors, and when the coverage was computed and by what), the top reasons, the requirement missing most often (for example "Subscribe ext-exfil"), and links to the organization's Deception page, its **Health** page and its cases.

### Hosts that can't report file activity

Some sensors have no kernel file events, so the sensor cannot tell its own file activity from anyone else's and a read, modification or deletion of a decoy on that host could never alert. Such a host gets no decoy while this lasts (see [Kernel file events](decoys.md#kernel-file-events)):

- A Linux or macOS sensor with **no kernel monitoring**: for example a sensor in a Linux container without the privileges it needs (an unprivileged LXD or ChromeOS container), or a Mac whose system extension is not running.
- A **Windows sensor whose kernel acquisition is not running** (its driver is not loaded on that host).

Each host's inventory finds this out from the sensor itself. The board row counts the hosts in this case that an enabled policy targets with a template whose read, modify or delete alert this takes away. The row is never **Not alerting** for this alone, and the verdict is **Working, with gaps**. Above zero, the row reads **Needs attention**, reason `hosts_no_file_events`, "N hosts can't report file activity". A new sensor connects a few seconds before its kernel monitoring is running, so the extension asks such a host again within seconds, then less and less often through the day (see [Kernel file events](decoys.md#kernel-file-events)); when monitoring runs, the host leaves the count and is planned again, with no new deploy. Not counted:

- A host whose sensor did not answer the question.
- A host in a sensor mode that turns the file collectors off, such as performance mode or `lc:response`: its coverage says the sensor mode instead.
- A host that takes no decoy at all, such as an `lc:sleeper` or `lc:epp` sensor, a sensor older than the minimum version for placement, or a containerized sensor with no writable view of the host's files: it says why on its own row.
- A template that does not fit the host, such as a Linux-only template on a Windows host.

A policy's own count (its **Coverage** view, or `list_hosts` with that `policy`) counts only the hosts where that policy's alerts are affected. The count follows each host's last deployment pass, so a host you exclude by tag stays counted until the next rollout round reaches it. Past 5,000 hosts per organization the number is a lower bound (shown as `≥N`).

What to do, per policy:

- **Exclude those hosts** from the policy's targeting, for example by tag or platform. They then stop being counted.
- **Or accept the gap**: those hosts get no decoy. The row stays **Needs attention** while they are targeted.
- An upgrade does not help these hosts. The host itself has to give the sensor what it needs: a privileged container, an approved system extension on the Mac, or the sensor's driver loaded on Windows. (A Windows sensor older than 5.5.0 is a different case: it shows `sensor_too_old`, and upgrading fixes it.)

To see which hosts they are, call [`list_hosts`](requests.md#list_hosts) with `file_events_unavailable: true`. The host's own page keeps saying "unavailable on this sensor" on its read and modify paths. `fleet_summary` returns the count in each row's `hosts`: `file_events_unavailable`, and `file_events_unavailable_exact` (false when the count is a lower bound). An organization-wide [`coverage`](requests.md#coverage) returns the same two fields in `sensors`. Both are absent when the count is not known.

### The self-check

Deception tests itself every day: the daily run fires each policy's test decoys and each token form's hidden test token (see [Test-fire](detections.md#test-fire)), and **Run self-check** (`test_fire`) runs it now. This is a background check. A template's test, missing, old or failed, never decides a status or the verdict, so a tenant you just pushed by infrastructure as code reads its real status at once, and a tenant whose test host is offline is not flagged for it. What it can still raise:

- A **token form** whose latest test raised no detection is broken (**Needs attention**, `drop_form_broken`): its test goes through your organization's own webhook adapter, which nothing else checks.
- A **template's** test that raised no detection while every rule and source the path needs is fine is a warning on the host it ran on (note code `test_not_proven`): in the path's coverage item and on that host in the host list (`list_hosts`' `warnings`). It never changes the host's status or a board count. The one count it does change is covered sensors: such a path does not count toward covering a host (see [Billing](operations.md#billing)). That count does not set the price. Check the sensor’s connection, the last rollout result and the [requirements for verification](decoys.md#sensor-requirements-for-placement) before retrying. A warning can remain visible until another test completes.
- The `deception-test` rule missing or disabled is a shipped rule you disabled, like any other (**Needs attention**, `test_rule_off`): no test runs until it is back.

`fleet_summary` returns each row's `self_check` (an organization-wide [`coverage`](requests.md#coverage) returns the same object):

| Field | Meaning |
| --- | --- |
| `last_run_at` | When the self-check last started tests (daily, or manual: a policy's `test_fire` or a token's **Send a test hit**). Absent when it never ran. |
| `result` | `passed`, `problems` (`problems` is above 0), `not_run` (the latest run started no test, `not_run_reason` says why, for example `test_rule_off`) or `never`. |
| `problems` | How many alert paths and token forms raised no detection at their latest test (of the first 1,000 tested paths; token forms are always among them). A test that ran while `deception-test` was off proves nothing either way and is not counted. |
| `not_run_reason` | With `not_run` only. |

These are plain facts with no time limit: an old result is not a problem. To see each path's latest result, use [`list_test_paths`](requests.md#list_test_paths).

If a datacenter does not answer, its organizations are listed with no numbers and the totals are marked partial.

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
