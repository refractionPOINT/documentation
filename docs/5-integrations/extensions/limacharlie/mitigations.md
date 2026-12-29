---
description: Mitigations applies small, reversible changes to hosts that are exposed to a known-exploited vulnerability and cannot be patched yet. The sensor confirms each change on the host and removes it when the host is patched, when the mitigation expires or when someone removes it.
---

# Mitigations

Mitigations applies a small, reversible change to hosts that are exposed to a known-exploited vulnerability and cannot be patched yet. A mitigation can block a kernel module, turn a service off, deny a port, deny a web path, stop a program reading or writing a directory, refuse an RPC interface or a kernel feature, disable a URL scheme, sandbox a service, set a Defender attack surface reduction rule, set a configuration line or a registry value, or refuse to run a program. [Action types](#action-types) lists every type. The sensor applies the change, reads the host back to confirm it, and removes it when the host is patched, when the mitigation expires, or when someone removes it.

A mitigation is a record in the `mitigation` hive. LimaCharlie ships a catalog of records you can install, you can write your own, and an [AI agent](mitigations/ai-drafting.md) can draft records for CVEs the catalog does not cover. A record is applied to hosts through a proposal that someone approves, or that your organization's mode approves for you.

Mitigations does not make a host safe. It reduces what an attacker can reach until the patch lands. Whoever approves a proposal judges the record, what it breaks, and what the audit found on the hosts.

Mitigations costs [[price:mitigations]] per endpoint per month, billed on the organization's sensor quota once subscribed. That is the standard list price; the [Pricing API](../../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `mitigations` product. Community Edition organizations can use it on two endpoints: see [Free tier limits](#free-tier-limits).

This page covers the day-to-day flow. See also:

- [Record format](mitigations/records.md): every field of a mitigation record, every action type with its platforms, and the limits.
- [Requests and CLI](mitigations/requests.md): every request the extension takes, its parameters and permissions, and the `limacharlie mitigation` commands.
- [Auto-propose](mitigations/auto-propose.md): how newly exposed hosts get a proposal without anyone asking.
- [AI drafting](mitigations/ai-drafting.md): how an agent you choose drafts records for uncovered CVEs.
- [AI review](mitigations/ai-review.md): how the same agent can read monitor hits, write down what it found and, if you allow it, move a mitigation along.
- [AI check before approval](mitigations/ai-precheck.md): how the same agent can check a proposal against its hosts before you approve it and, if you allow it, approve it into monitor mode.
- [Monitor mode](mitigations/monitor.md): how to judge a monitor window, what tried the blocked thing, and the optional detection on a would-block.
- [Blocking a program's writes](mitigations/file-write-deny.md): the `file_write_deny` action, for flaws that make a program write where it should not.
- [Blocking children by location](mitigations/exec-deny-by-location.md): refuse a program's children by where the child's program file is, such as a network path.
- [Web path blocking](mitigations/web-path.md): what the `web_path_deny` action needs on Linux web servers and on IIS, its header conditions, and where it stops.
- [File read blocking](mitigations/file-read-deny.md): stop one program from reading credential stores and secret directories (`file_read_deny`, Linux, macOS and Windows).
- [RPC interface blocking](mitigations/rpc-interface-deny.md): refuse one Windows RPC interface, for example PetitPotam's (`rpc_interface_deny`).
- [Kernel feature blocking](mitigations/kernel-feature-deny.md): take user namespaces, io_uring, `bpf()`, keys or `perf_event_open()` from non-root programs except the ones you name (`kernel_feature_deny`, Linux).
- [URL scheme disabling](mitigations/url-scheme-disable.md): make a URL scheme such as `ms-msdt:` open nothing (`url_scheme_disable`, Windows).
- [Service sandboxing](mitigations/service-sandbox.md): tighten the systemd sandbox of one service (`service_sandbox`, Linux; restarts the service).
- [Defender attack surface reduction rules](mitigations/asr-rule-set.md): set named ASR rules to block (`asr_rule_set`, Windows).
- [Events](mitigations/events.md): every lifecycle event the extension emits, and how to automate on them with D&R rules.

## Before you start: permissions {#before-you-start-permissions}

Every person and API key that uses Mitigations needs the `mitigation.*` permissions. Subscribing the organization to the extension does not give them to anyone.

**What each role gets.** In an organization created after Mitigations was added to the roles, and for anyone given a role since then:

| Role | Mitigation permissions |
| --- | --- |
| Owner, Administrator | `mitigation.get`, `mitigation.set` and `mitigation.approve` |
| Operator | `mitigation.get` and `mitigation.set`. Approving needs `mitigation.approve`, which only the Owner and Administrator roles include. |
| Viewer | `mitigation.get`. A Viewer can read mitigation records, but has no `ext.request`, so it cannot send the extension's requests. |
| Basic | None |

No role gets `mitigation.draft` or `mitigation.activate`. They exist for a key that should do less, such as an [AI drafting agent's key](mitigations/ai-drafting.md#permissions-of-the-drafting-agent), and are granted to that key explicitly.

**Organizations created earlier.** A role gives the permissions it holds at the moment it is given, and existing users keep the permissions they have. So in an organization created before Mitigations was added to the roles, nobody has these permissions, not even the Owner, until an admin grants them. To see which case you are in, open your own permissions (steps 1 to 3 below) and look for `mitigation.get`.

In any organization, people who get their access from an [organization group](../../../7-administration/access/user-access.md#access-via-organization-groups) need the permissions on the group: a role never adds them to a group, and the steps below don't apply to someone who has access only through a group.

Anyone with `user.ctrl` (an Owner or Administrator) can grant the permissions, to others or to themselves:

1. In the web app, open the organization and go to **Access Management** > **Users & Roles**.
2. Click the person's email address. This opens their permissions. Your own email works too.
3. Type `mitigation` in the search box, and check `mitigation.get`, `mitigation.set` and `mitigation.approve`, or only the ones this person should have (see the table above).
4. Click **Save**.
5. The person reloads the web app page. Their next request carries the new permissions.

With the CLI, grant each permission to each person:

```bash
limacharlie user permissions add --email analyst@example.com --permission mitigation.get --oid "$OID"
limacharlie user permissions add --email analyst@example.com --permission mitigation.set --oid "$OID"
limacharlie user permissions add --email analyst@example.com --permission mitigation.approve --oid "$OID"
```

The CLI keeps its sign-in for up to an hour, so a CLI user sees the new permissions once that sign-in expires. To use them right away, run the next command with `LC_NO_JWT_CACHE=1` set.

Setting a person's role again (`limacharlie user permissions set-role`) also gives them that role's Mitigation permissions, but it replaces every permission they have with the role's list.

A user API key follows its user's permissions. An organization API key keeps the permissions it was created with, so automation that uses one needs a new key created with the Mitigation permissions it uses.

**The message you see without them.** A Mitigations request made without the `mitigation.*` permission it needs answers `forbidden: this action needs the mitigation.get permission`. The message names the missing permission (`mitigation.get`, `mitigation.set` or `mitigation.approve`). It means exactly that: ask an Owner or Administrator of the organization to grant it as above. If it was just granted, reload the page, or see the CLI note above. See [Permissions](#permissions) for what each request needs.

## Before your first audit or proposal

**Check the sensor version.** Mitigations need sensor version **5.5.0 or later**, on every platform. Some types need a later one: see [Action types](#action-types). As of December 22, 2026, the **stable** version label is 5.3.24, which has no mitigations. An organization on stable has to move the hosts it wants to protect to a newer version: set the organization to **latest** or to a specific version, or put the `lc:latest` tag on those sensors first. See [Versioning and upgrades](../../../2-sensors-deployment/endpoint-agent/versioning-upgrades.md).

A sensor that is too old takes the request and never answers. Mitigations reads each sensor's version and leaves such a host out before anyone approves:

- An audit, a proposal and automatic proposals exclude it with the reason `sensor_too_old`, and say which version it runs and which one it needs.
- The `exposure` request shows `sensor_version` for each host and counts the hosts that are too old under `sensors_too_old`.
- If a host was approved before its version was known, nothing is sent to it and it shows **Unsupported** with that reason. If the change was already sent, it shows **Not reached** with that reason: update the sensor, remove the mitigation from the host, then propose it again.

A version that LimaCharlie does not know does not exclude a host. It keeps a sensor's version for 30 days after the sensor last started.

We recommend that you subscribe to [Vulnerability Reporting](vulnerability-reporting.md) (`ext-vulnerability-reporting`) and check that it has assessed the host. Mitigations then checks for a matching exposure even when you select a sensor explicitly. You can also use Mitigations without it, with less automation: see [Without Vulnerability Reporting](#without-vulnerability-reporting).

Subscribe to [Reliable Tasking](reliable-tasking.md) (`ext-reliable-tasking`). It is required. Mitigations sends its changes and removals to sensors through it, so that a host that is offline gets them when it reconnects. Subscribing to Mitigations does not add either extension for you.

Sensors send an event when a mitigation blocks an attempt (`MITIGATION_BLOCKED`) and, in monitor mode, when it would have blocked one (`MITIGATION_WOULD_BLOCK`). These two events reach LimaCharlie only when event collection names them. **Subscribe to [Exfil](exfil.md) (`ext-exfil`) before you use monitor mode or rely on these events.** Mitigations then adds three rules to the Exfil configuration on its regular pass: `ext-mitigation-linux`, `ext-mitigation-macos` and `ext-mitigation-windows`. Check that they are there before you start monitoring: without them, a monitor window can look clean because its hits never arrive. Without Exfil, mitigations are still applied, verified and removed, but you do not see what they block, and `status` shows `exfil.rule_installed: false` with a warning. If you manage that configuration with Git Sync, keep the three rules in your files. Unsubscribing from Mitigations removes them.

Include the host's tag in [the configuration](#configuration) under `scope.include_tags`. An empty list selects no hosts. A proposal with `dry_run: true` shows which hosts qualify without changing them. A host excluded as `not_exposed` has no matching exposure in the current results.

### Without Vulnerability Reporting

An organization that is not subscribed to Vulnerability Reporting can still write, propose, approve and remove mitigations. What changes is everything that needs exposure data:

| | With Vulnerability Reporting | Without it |
| --- | --- | --- |
| Choosing hosts | Mitigations finds the exposed hosts. | You name the hosts (`sids`), or ask for every host in scope (`in_scope`). |
| [Automatic proposals](mitigations/auto-propose.md) and [AI drafting](mitigations/ai-drafting.md) | Start from each new exposure. | Do not run. |
| Exposure, Pipeline and audit answers | Complete. | Show no exposed hosts, and carry a `problem` block with the code `vuln_not_subscribed`. An audit still answers for the hosts you name. |
| Removal when the host is patched | By itself, see [`remove_when_patched`](mitigations/records.md). | Does not happen. The mitigation stays until `expires_after` passes or someone removes it. |

Modes, approvals, canaries, monitor mode and the Community Edition limit work the same.

To propose a record for every host in scope, use `--in-scope` (`in_scope: true` on the `propose` request). It selects the hosts on the record's platform that carry one of `scope.include_tags` and none of `scope.exclude_tags`. Run it with `--dry-run` first:

```bash
limacharlie mitigation propose --id copy-fail-algif-aead --in-scope --dry-run --oid "$OID"
limacharlie mitigation propose --id copy-fail-algif-aead --in-scope --confirm --oid "$OID"
```

The option is in the CLI from version 5.23.0. Upgrade an older CLI first.

One proposal holds at most 360 hosts. The rest are listed as `over_capacity`: send the request again for the next ones. The request needs `sensor.list` as well as the permissions `propose` always needs, and it is refused when more than 20,000 hosts match. `limacharlie mitigation propose --sid <sid>` proposes hosts by name, as usual.

A request that names no hosts and does not set `in_scope` is refused with `vuln_not_subscribed`. It never widens to every host by itself. One caller cannot choose hosts here: the agent named in `ai.agent` in your [configuration](#configuration). Its `sids` and `in_scope` are refused with `forbidden`. Other callers with the permissions can, including another AI agent you gave `mitigation.set`.

When you subscribe later, the patch check starts on its own. A host that was proposed without exposure data keeps its mitigation when a scan finds nothing on it, because it was never seen exposed. It loses the mitigation when a vulnerability finding for one of the record's CVEs closes on that host, when the mitigation expires, or when someone removes it.

## How a mitigation reaches a host

1. **A record exists and is active.** A record starts as a `draft`. Setting its `status` to `active` is the decision that it may be used. The catalog installs records as drafts, so nothing applies until a person (or an API key with the right permissions) activates one.
2. **A host is exposed.** The [Vulnerability Reporting](vulnerability-reporting.md) extension finds a known-exploited CVE on a host, and an active record lists that CVE for the host's platform. Without that extension, a person chooses the hosts: see [Without Vulnerability Reporting](#without-vulnerability-reporting).
3. **A proposal is made.** A proposal says "apply this record version to these hosts". Auto-propose makes proposals for newly exposed hosts. Someone can also make one by hand. See [Who proposes](#who-proposes).
4. **Hosts can be audited first.** An audit asks each sensor what an apply would do without changing anything: whether the change would stay until a reboot even after removal, whether the thing it blocks is in use right now, and whether the host can run it at all. The proposal shows what the audit found.
5. **The proposal is decided.** Your organization's mode decides who decides. See [Modes](#modes).
6. **Canaries go first.** The hosts tagged as canaries, or a 5% sample, get the change. In an enforce rollout the rest follow after every canary has applied and verified, and the rollout wait has passed. A monitor rollout does not wait: the rest follow as soon as every canary is confirmed monitoring. A proposal whose hosts are all canaries has no rest wave: it applies right away. See [Canaries](#canaries).
7. **Each host is verified.** The sensor reads the change back. A host counts as protected only once that read confirms it. When the record names [other mitigations it needs](mitigations/records.md#mitigations-that-need-each-other), the host is partly protected until those are confirmed too.
8. **The mitigation is removed.** When the host is patched (this needs Vulnerability Reporting), when `expires_after` passes, or when a person removes it. The sensor also removes it on its own at expiry, including while offline.

A proposal that nobody decides within 7 days expires.

A sensor takes at most 30 applies in any one hour. An apply counts when it is going to change the host or start monitoring, and so does a promotion from monitor to enforce. An audit, a removal, an apply of a mitigation the host already holds, and an apply the host refuses for another reason (its target is in use, for example) do not count. An apply past the limit is refused with the reason `rate_limited` and changes nothing; a promotion past it leaves the host monitoring. A request to a sensor that is larger than 64 KiB is refused with `request_invalid`.

## Free tier limits

Community Edition applies when your organization's **configured sensor quota is 2 or less**. You can monitor or enforce mitigations on **2 distinct endpoints** in total. An endpoint with several mitigations counts once. For example, monitoring one host and enforcing on another uses both slots. Audits are unlimited.

If you downgrade, existing mitigations stay in place. You can add a new endpoint once fewer than two endpoints are in use. Removal and rollback remain available. Raising the sensor quota above 2 lifts the Community Edition limit.

A host that the limit keeps out shows the reason `free_tier_limit`. If the limit refuses a canary of a rollout, the rollout halts with the same reason and the other hosts are not tasked. Remove the mitigations from one endpoint or raise the sensor quota above 2, then propose the hosts again.

## Modes

The organization's `mode`, set in the extension configuration, decides what happens after a proposal exists.

| Mode | What happens |
| --- | --- |
| `audit` | Proposals are created in the `planned` state and nothing is ever applied. Use it to see what would happen. |
| `approve` (default) | Every proposal waits for an explicit approval. |
| `auto` | A proposal whose breakage is at or below `max_auto_breakage` (`low` by default) is approved by the engine. It still waits for an explicit approval when the record needs a reboot to take effect or to undo, or when an [audit](#how-a-mitigation-reaches-a-host) of the hosts found that it would keep the change until reboot, or would apply over something in use. An audit finds those two only if you ran one before the proposal was made. Without it, a rollout that meets such a host on a canary halts. |

A mitigation in monitor mode blocks nothing, so `auto` approves a monitor proposal whatever its breakage. See [Monitor mode](#monitor-mode).

An approval made by the engine in `auto` mode is marked `automated: true`. An approval made by an API key is not: the engine records who acted, and `automated` means only that the organization's own mode approved it.

## Who proposes

A proposal comes from one of three places, and it carries which one in its `trigger` field.

| Source | `trigger` | When |
| --- | --- | --- |
| [Auto-propose](mitigations/auto-propose.md) | `exposure`, `activation` or `reconcile` | On by default. A newly exposed host in scope gets a proposal about 15 minutes after the vulnerability scan sees it. Activating a record, and a daily sweep, propose every host that is already exposed. |
| A person or an API key | `request`, or `request_noscan` | Someone chooses a record and hosts in the web app, or calls the `propose` request. This also proposes a host that auto-propose left out on purpose, such as one whose earlier proposal was rejected. `request_noscan` is a request whose hosts were chosen without exposure data, in an organization [without Vulnerability Reporting](#without-vulnerability-reporting). |
| An AI agent | `request` | An agent you gave `mitigation.set` can call `propose` like any other caller. The proposal says it came from an AI session. The drafting agent the web app installs cannot propose: its key does not allow it. It only writes drafts, and activating a draft is what makes auto-propose propose it. See [AI drafting](mitigations/ai-drafting.md). |

The `trigger` and the `created_by_kind` fields tell an automatic proposal from a manual one. An automatic one has `created_by_kind: engine`. Every approval, rejection and promotion carries who did it and what kind of caller they were: `user`, `api_key`, `ai_agent`, `dr_rule` or `engine`. The kind comes from how the request was authenticated, never from a name.

## What an analyst does

Open **Mitigations** in the web app. The page has these tabs: Pipeline, Exposure, Mitigations (the records), Proposals, Hosts, Catalog and Settings. The Pipeline leads with what needs you: proposals waiting for a decision, hits to look at, hosts that failed or are held, and clean hosts waiting to be turned on. See [The Pipeline board](#the-pipeline-board).

1. **Choose what is allowed to run.** Install records from the Catalog or write your own. Read what each one breaks. Activate the ones you accept. Nothing proposes or applies from a draft.
2. **Decide proposals.** Open a proposal. It shows the record, the hosts, the canaries, the breakage, and what the audit found: how many hosts would keep the change until a reboot, how many have it in use, and which hosts were left out and why. Approve or reject, with a note if you want one. The decision applies to exactly what you saw. If the record changes first, an approved proposal is superseded, and approving an undecided one is refused with `record_changed`: propose again for the new version.
3. **Approve a batch.** Auto-propose can split a large exposure into several proposals that share an automatic batch. The web app shows them as one batch and approves them with one action. Each proposal is still approved on its own, with its own digest, and the batch stops at the first refusal.
4. **Watch the rollout.** The Proposals and Hosts tabs show each host's state: applied and confirmed, monitoring, failed, drifted, pending a reboot, and so on. A rollout halts when the canaries do not verify, and says why.
5. **Remove a mitigation.** Remove it from chosen hosts, or from every host, from the record or host view. A host that was removed by hand is not proposed that record version again.
6. **Review who did what.** Records, proposals and decisions show whether a person, an API key, an automation rule, the engine or an AI agent made them. An AI agent's work shows "Drafted by AI", "Proposed by AI" or "Approved by AI" with a link to the session.

### Decision notes

`approve` and `reject` take an optional `note`. The note of a decision is stored as the proposal's `decision_note`, separate from `note`, which is only the proposer's. When the extension halts a rollout, or a proposal is superseded or expires, its own explanation is in `engine_note` (`"<reason>: <detail>"`, beside the stable code `halt_reason`); proposals that ended before this field existed keep that explanation in `note`. (The note of a `promote` call goes into the `mitigation.promoted` event, not into `decision_note`.) `decision_note` is always present: an empty string before a decision, after a decision with no note, and on proposals decided before the field existed (whose decision note stays appended to `note`).

The web app shows the decision note next to who decided and when. Use it for the reason: "accepted for the fleet except the build servers", "rejected, the vendor patch ships Thursday".

### Monitor mode

A proposal runs in `monitor` or `enforce`. In monitor, the mitigation is live on the host and reports each time it would have blocked or changed something, and blocks nothing. The host is not protected while it monitors, and its finding is not marked mitigated. The window is the proposal's own, else the record's `monitor_for`, else the organization's `monitor.default_window`, else 24 hours, and never longer than the mitigation's lifetime less a safety margin: a record with `expires_after: 24h` monitors for 23 hours. The window is complete only once a read of the host taken after it ended confirms it. Then each host is classed `clean`, `would_block` or `incomplete`. You promote clean hosts to enforce with the `promote` request or in the web app, or let the extension do it with `monitor.auto_promote: true`.

[Monitor mode](mitigations/monitor.md) explains how to judge the result: the fleet verdict and what to do for each one, what tried the blocked thing, the window's precedence, the optional detection on a would-block, and Run a test. A promotion with `include: clean` or `include: all` goes through a canary gate like a rollout. A promotion that names hosts with `sids` (at most 500) promotes exactly those hosts at once, with no gate.

A record that does not set `enforcement` monitors when its action type can be monitored ([Action types](#action-types) says which can). Catalog records are written to enforce.

## Canaries

A canary is a host that gets a change before the others, so a problem shows up on a few hosts instead of all of them.

**Who is a canary.** In this order:

1. The hosts the proposer named, when someone chose them by hand.
2. The hosts that carry your `rollout.canary_tag`. If none of the proposal's hosts has the tag, the sample below is used.
3. A sample: 5% of the proposal's hosts, at least one host and at most 50. The sample is picked by a hash of the proposal and the host, so it is spread across the fleet rather than the first hosts listed.

Tag a few hosts that are representative and low-risk (a test server for each kind of workload, for example) and set `rollout.canary_tag`, so you choose the canaries instead of the sample.

**What a canary proves.** That the change was applied and read back from the host: the sensor confirmed it is in place. That is all. It does not prove the applications on the host still work. The sensor cannot know that. In monitor mode the equivalent is that the canary confirmed it is monitoring.

**The wait.** In an enforce rollout the rest of the hosts are tasked only after every canary applied and verified, and then `rollout.wait` (24 hours by default) has passed. The wait is your time to notice that an application broke on a canary. A canary that fails to verify, or is skipped because the target is in use halts the rollout, and so does a canary of an automatically approved rollout that applies a change that stays until reboot. The rest never start. The rest then go out in batches, not all at once. A monitor rollout does not wait: the rest follow as soon as every canary is confirmed monitoring, because nothing is blocked.

**When every host is a canary.** A proposal with one host, or with hosts that are all tagged canary, has no rest wave. Nothing waits on a later step, so the change applies to those hosts right away once approved. The approval dialog says so in these words, and for a proposal with a rest wave it says how many canaries go first, how many hosts follow, and after how long.

## The Pipeline board

The **Pipeline** tab is the first tab of the Mitigations page. It answers "where is each mitigation, and what do I need to do" for the whole organization on one board. It reads fast at any size: the number of hosts does not change how long it takes to open.

**Layout.** From top to bottom the tab has:

1. **Summary tiles**, one row of equal tiles: **Exposed hosts** (hosts exposed to an actively exploited CVE), **Protected hosts** (hosts protected by an enforced mitigation, for any CVE), **Needs you** (how many cards wait for a person) and **AI drafting** (what the AI found for each exploited CVE, see [What the AI found for each CVE](mitigations/ai-drafting.md#what-the-ai-found-for-each-cve)). Each tile links to its list. The first two appear only when the extension has computed them.
2. **Needs you**, a compact list with one row per item: the title, the CVE, one line on why, and the one button. The cards themselves are only on the board below, so nothing is shown twice.
3. **The board**, one padded surface with its own toolbar: the filters on the left and **Refresh** on the right, plus a **?** that explains the colors in the cards' bars. The columns have the same width and height, and a header with the column's name, its count and a one-line hint.
4. **Get to a first rollout**, a short checklist for an organization that has not proposed its first mitigation yet. It shows which step is done, which is current and which is next, and a draft the AI wrote counts as the first step ("Review a draft"). It collapses to one line at the last step and you can hide it. Hiding is remembered in your browser only.
5. **Automation**, the [Automatic proposals](mitigations/auto-propose.md) card and the AI agent card, with **Recent drafting sessions** as a table: the CVE, what happened, and when, with links to the session and the record.

When the AI agent is not set up properly, a warning above the summary tiles says what to fix. See [Check the agent's setup](mitigations/ai-drafting.md#check-the-agents-setup).

**Columns.** Every mitigation is a card, and each card sits in one column, from left to right:

| Column | The card's hosts are |
| --- | --- |
| Proposed | Waiting for an approval, or a draft record to review. |
| Monitoring | Watching what the mitigation would block. Nothing is blocked there. |
| Canary | The canaries are being applied, or verified and the rest are waiting for the rollout wait. |
| Rolling out | The rest of the hosts are being tasked and not all confirmed yet. |
| Enforced | Applied and confirmed. |
| Held | Only appears when some mitigation has nothing but held or failed hosts left. |

**How the stage is decided.** A mitigation's card is placed by its least advanced hosts: the order is Proposed, Monitoring, Canary, Rolling out, Enforced. A mitigation with 200 hosts enforced and 3 still monitoring sits in Monitoring. A host that is held (skipped because the target is in use, would have blocked, a promotion that was refused, or waiting for a reboot) or failed never sets the stage. Those hosts raise a call to action instead.

**A card** shows the mitigation's title (two lines at most, the full title is in its tooltip), its CVEs, a chip when one is actively exploited and one for its breakage, a bar of where all its hosts are with the counts beside it, one status line, and at most one button. The counts name each part: for example "Clean, waiting: 60 · Not fully observed: 4", where **Not fully observed** counts the hosts whose monitor window ended without a hit but may have missed events (they are no longer counted under **Monitoring**, which holds only the hosts still watching). The status line is the fleet [verdict](mitigations/monitor.md#the-verdict) in short form while the mitigation monitors, and where the rollout is otherwise ("3 of 4 canaries verified", "Enforced on 120 hosts"). An enforced card shows a green check only when every enforced host is fully covered. When the application is still reachable directly around the mitigation on some hosts (a web path the server denies while the application also listens on another address), the card says on how many hosts, also when other hosts failed or are held. Until the extension has counted this for your organization, the line stays neutral.

**Needs you.** This list lists the cards where a person has a step to take. A card has at most one button, for the most urgent step:

| Button | When |
| --- | --- |
| Look at the hits | Hosts would have blocked something during their monitor window. Opens the hosts that would have blocked. |
| See failed hosts | Hosts failed, drifted or cannot run it. Opens exactly those hosts. |
| Review and approve | A proposal waits for approval. Opens the proposal, where you approve or reject. With the [AI check](mitigations/ai-precheck.md) on, the row and the card say what the AI suggests ("AI suggests: Monitor first"). |
| Promote clean hosts | Hosts finished the window clean and wait to be turned on. Only shown when `monitor.auto_promote` is off. |
| See held hosts | Hosts are held without hits: the target was in use, or the host waits for a reboot. Opens exactly the hosts the card counts as held, with a line saying so and **Show the whole group** to widen the list. |
| Activate | An AI-drafted record for an exposed CVE waits for a person. Asks you to confirm, then activates the record, so that it can be proposed. Read the draft first: open the card and follow its link to the record. Without permission to change records, the button is **Open the draft** and opens the record. |
| Look at the hosts | An [AI review](mitigations/ai-review.md) held the mitigation for a person. Read its findings, then look at the hits. |
| Continue the promotion | The AI moved the mitigation to canary, as the organization allows. Continue when you are ready. |

The buttons reuse the flows described above: a button opens the proposal or the hosts, and the decision is made there. **Activate** asks you to confirm first. Nothing is applied by clicking a card. When nothing needs you the list says so: the extension moves every mitigation along by itself.

**Filters.** **All**, **Actively exploited** and **Needs me**, in the board's toolbar. The filter is kept in the page address, so you can share the view. Every column pages with **Load more** until the last card.

**Opening a card** shows a side panel: where its hosts are, the monitor window's numbers and what tried it, the next step in words, and links to the proposal, its hosts and the record. The panel reads its own card and follows it as the board changes. Its button waits until the panel has the card's latest answer, so a step someone else already took is not offered again. If the card leaves the board (its last host removed), the panel says so.

**Refresh.** The board checks for changes while rollouts move, and does not poll when the browser tab is hidden. A column re-reads its cards exactly when one of them changed (a card joined or left it, or anything a card shows changed). A **Refresh** button re-reads everything. If a refresh fails, the board keeps the last answer and says so.

**From the API.** The board is the extension's `pipeline` action (`mitigation.get`). Without `stage` it returns the counts per column, the cards that need a person and a `stage_rev` per column: an opaque revision that changes whenever that column's cards change. With `stage` it pages one column. With `id` it returns that one mitigation's card (`card` is null when the board shows none). The org line of the answer (`org`) also carries `ai_states`, the same per-state counts as [`status`](mitigations/ai-drafting.md#in-the-api). A card's `hosts` gives its hosts by part: `proposed`, `monitoring` (still watching), `monitoring_clean`, `monitoring_incomplete` (the window ended without a hit but may have missed events), `canary`, `rolling_out`, `enforced`, `held` and `failed`; each host is in exactly one. Every card carries `coverage_gap_hosts`, the enforced hosts the mitigation does not fully cover (null until the extension has counted them). The `status` action with `id` and `bucket` (`held` or `failed`) lists exactly the hosts a card counts in that bucket, page by page: follow `cursor` until none is returned, even when a page is empty.

## The CVE exposure overview

The **Exposure** tab answers "what is exposed, and what covers it" for the whole organization. It needs [Vulnerability Reporting](vulnerability-reporting.md): without that subscription it has nothing to list. It lists every known-exploited CVE that at least one host has, with:

- the CVE's name from the CISA Known Exploited Vulnerabilities catalog, its severity, and how many distinct hosts are exposed. The catalog's vendor and product are there too (`vendor` and `product` in the request), each left out when the catalog gives none. They name what the catalog lists, not what the hosts run: a CVE listed under `OpenBSD` / `OpenSSH` is OpenSSH on Linux hosts as well;
- the mitigations that name it: your own records, and catalog records you have not installed yet;
- how the exposed hosts stand: `protected`, `monitoring`, `in_progress`, `needs_attention` or `ended`, each host counted once in its best state;
- how many hosts are not covered, which is the exposed hosts minus the protected, monitoring and in-progress ones. This is an estimate: the two counts come from two systems, so a host the engine still covers but Vulnerability Reporting no longer lists as exposed (for example while its removal is under way) makes the number low by one.
- an **AI analysis** column: one chip with what the AI found for the CVE, in the same words as everywhere else (**Draft to review**, **No workaround: patch**, **Retrying**, **Stuck**, **In progress**, **Queued**, **Declined**, **Not analyzed** or **Has a mitigation**). The **?** in the header explains each state and the chip's tooltip gives the AI's reason and when it looks again. See [What the AI found for each CVE](mitigations/ai-drafting.md#what-the-ai-found-for-each-cve).

Each row has one main **Next step**: **Propose** for a CVE an active record covers, **Activate** or **Review** for a draft or disabled record, **Install from catalog**, **Write a mitigation** when nothing exists, and **See hosts to patch** for a CVE whose AI state is **No workaround: patch** (**Write a mitigation** stays beside it as a quieter action). With [automatic proposals](mitigations/auto-propose.md) on, a row an active record covers reads **Will be proposed automatically**, with the timing `status` reports under `auto_propose`: within about the batch window while a sweep of that record is running, otherwise at the next daily check (`next_reconcile_at`, left out once it is already due). **Propose now** stays beside it as a quiet action. Automatic proposals do not propose a host again after a decision kept it out, such as a rejection or a removal by hand. The row counts those hosts ("2 hosts not proposed again automatically"). When every host that is not covered is kept out this way, the row says who decided and offers **Propose again**. With automatic proposals off, the row says so and **Propose** is the step. Asking the AI again (**Try now**, **Ask now**) is on the CVE's page, so every AI chip is one line.

With a platform filter, the per-state host counts and the not-covered count are not given, and CVEs are ranked by exposed hosts alone.

CVEs that have a mitigation available are listed first, ordered by how many exposed hosts are not covered. CVEs with no mitigation available are listed last. For those rows the tab shows whether an AI drafting request is queued, sent, or finished, and offers **Ask the agent to draft** when [AI drafting](mitigations/ai-drafting.md) is on.

You can filter by covered or uncovered, by CVE prefix, by platform and by **AI analysis** (one or more AI states; each choice shows its count). The engine applies the AI filter, so it covers every page of the list, not only the rows already loaded. The same data is available from the `exposure_summary` request, paged, 50 CVEs by default and 200 at most. Its `ai_state` filter is described in [AI drafting](mitigations/ai-drafting.md#in-the-api).

The numbers can be low until the Vulnerability Reporting extension has finished its first count of the organization's hosts, and until the engine has checked its own counters. The tab and the request report this as `complete: false`, and the web app shows "counting hosts" instead of the numbers.

## Action types

A record's `action.type` is one of the types below. Each type has a page of its own. A monitor request for a type marked **No** is refused with `monitor_unsupported`: the type can only be enforced. On macOS, `file_write_deny` and `file_read_deny` are the only types that can be monitored. See [What can be monitored](mitigations/monitor.md#what-can-be-monitored).

Mitigations need sensor version 5.5.0 or later (the stable label is [older than that](#before-your-first-audit-or-proposal)). On Windows, port blocking and monitor mode need 5.5.1 or later. These need 5.6.0 or later: `file_write_deny`, `file_read_deny`, `kernel_feature_deny`, `service_sandbox`, `rpc_interface_deny`, `url_scheme_disable`, `asr_rule_set`, `web_path_deny` on IIS, and `windows_exec_deny` and `exec_deny` with a [location](mitigations/exec-deny-by-location.md) as the target.

| Type | Platforms | What it changes | Monitor mode |
| --- | --- | --- | --- |
| [`file_write_deny`](mitigations/file-write-deny.md) | Linux, macOS, Windows | Stops one program writing into the directories named. | Yes, on all three platforms |
| [`file_read_deny`](mitigations/file-read-deny.md) | Linux, macOS, Windows | Stops one program reading files under the directories named. | Yes, on all three platforms |
| [`net_port_deny`](mitigations/net-port-deny.md) | Linux, macOS, Windows | Denies an inbound TCP or UDP port for the whole host, optionally except from the sources the record allows. | Yes, on Linux and Windows |
| [`file_mode`](mitigations/file-mode.md) | Linux, macOS | Takes access away from a file or directory: removes permission bits, or sets the owner or group to `root`. | On Linux, when the record sets no `owner` or `group` and removes only execute, setuid or setgid bits |
| [`web_path_deny`](mitigations/web-path.md) | Linux, Windows | Makes the web server on the host refuse requests for a URL path. | Yes, except a rule with header conditions |
| [`module_block`](mitigations/module-block.md) | Linux | Blocks a kernel module, and the others the record names with it, from loading. | Yes |
| [`sysctl_set`](mitigations/sysctl-set.md) | Linux | Sets one kernel parameter (a `sysctl` key), now and at every boot. | No |
| [`service_disable`](mitigations/service-disable.md) | Linux | Stops and masks a systemd unit, with the other units the record names with it, such as the socket, path and timer units that would start it again. | Yes |
| [`config_set`](mitigations/config-set.md) | Linux | Writes one setting into a new configuration file that the sensor creates (for sshd it can also add two lines to `sshd_config` so that the file is read), and can check the configuration and reload or restart the service that reads it. | No |
| [`net_service_deny`](mitigations/net-service-deny.md) | Linux | Takes all network access, or binding the ports named (TCP and UDP), from one systemd service. Restarts the service when it is running. | No |
| [`socket_family_deny`](mitigations/socket-family-deny.md) | Linux | Refuses new sockets of one address family for the whole host. | Yes |
| [`unit_environment`](mitigations/unit-environment.md) | Linux | Sets environment variables of one systemd service. Restarts the service when it is running. | No |
| [`kernel_feature_deny`](mitigations/kernel-feature-deny.md) | Linux | Takes a kernel feature, such as user namespaces or `io_uring`, from non-root programs except the ones named, or from named programs only. | Yes |
| [`service_sandbox`](mitigations/service-sandbox.md) | Linux | Tightens the systemd sandbox of one service. Restarts the service. | No |
| [`registry_set`](mitigations/registry-set.md) | Windows | Sets machine-wide registry values (`REG_DWORD`, under `HKLM`). | No |
| [`windows_service_disable`](mitigations/windows-service-disable.md) | Windows | Disables Windows services and stops them. | Yes |
| [`driver_disable`](mitigations/driver-disable.md) | Windows | Disables a kernel driver so that it can no longer be loaded. A driver that is already loaded stays loaded until the host restarts. | Yes |
| [`scheduled_task_disable`](mitigations/scheduled-task-disable.md) | Windows | Disables one scheduled task. | Yes |
| [`windows_exec_deny`](mitigations/exec-deny-by-location.md) | Windows | Refuses to start a program, whoever starts it or only when a named parent starts it. | Yes |
| [`rpc_interface_deny`](mitigations/rpc-interface-deny.md) | Windows | Refuses Windows RPC interfaces to network callers. | No |
| [`url_scheme_disable`](mitigations/url-scheme-disable.md) | Windows | Makes a URL scheme open nothing. | Only where the scheme's handler is a program started with the address |
| [`asr_rule_set`](mitigations/asr-rule-set.md) | Windows | Sets Defender attack surface reduction rules to block. | Yes, through Defender's audit mode |
| [`launchd_disable`](mitigations/launchd-disable.md) | macOS | Turns launchd system daemons off. | No |
| [`preference_set`](mitigations/preference-set.md) | macOS | Sets one key of a preference domain, for every user of the host. | No |
| [`exec_deny`](mitigations/exec-deny-by-location.md) | macOS | Refuses to run a program, whoever starts it or only when a named parent starts it. | No |

## Configuration

Mitigations is configured in the extension configuration record, `extension_config/ext-mitigation`, which Git Sync can carry like any other configuration. You can also edit it in the web app.

The **How this org runs** strip on the Mitigations page shows the organization's pipeline step by step: draft, propose, AI check, approve, monitor, roll out. At each step it says whether a person, the extension by itself or the AI agent acts, or that the step is off. It warns when the settings together let a mitigation reach enforce with no person deciding it. The strip starts folded: **Expand** shows the steps, and each step's **Change** opens the settings at that step. The settings are grouped in the same order:

- **Proposals and approval**: scope, automatic proposals, mode and announcements.
- **Monitoring**: the default window, what happens to clean hosts, and the detection on a would-block.
- **Rollout**: the canary tag and the wait.
- **AI assistance**: the AI agent, named once, and a switch each for [AI drafting](mitigations/ai-drafting.md), the [AI check before approval](mitigations/ai-precheck.md) and the [AI review](mitigations/ai-review.md) of hits.

The **Automatic proposals** card on the Pipeline tab edits automatic proposals too. Saving the configuration needs `ext.conf.set`.

```yaml
mode: approve                  # audit | approve | auto
max_auto_breakage: low         # low | medium | high, used by mode auto
scope:
  include_tags: [prod]         # empty selects no host
  exclude_tags: [no-mitigations]
rollout:
  canary_tag: canary           # empty: a 5% sample is the canary
  wait: 24h                    # <n>m, <n>h or <n>d, at most 30d
notify:
  channel: ""                  # an ext-feedback channel
  destination: ""              # playbook:<name> or ai_agent:<name>
monitor:
  auto_promote: false
  default_window: 24h          # <n>m, <n>h or <n>d, 10m to 30d
  would_block_detection: false # true: a detection on a would-block, and a case when Cases is installed
auto_propose:
  enabled: true
  batch_window: 15m
ai:
  agent: ""                    # the org's AI agent; naming it turns nothing on
  drafting:
    enabled: false             # AI drafting; needs agent
  capability: draft            # drafting only
  daily_drafts: 10             # drafting only
  review:
    enabled: false
    may_advance: none          # none | canary | enforce
    min_interval: 1h           # 10m to 7d
    daily_reviews: 20          # 1 to 500
  precheck:
    enabled: false
    may_approve: none          # none | monitor
    daily_prechecks: 20        # 1 to 500
```

| Key | Default | Meaning |
| --- | --- | --- |
| `mode` | `approve` | What happens to a proposal. See [Modes](#modes). |
| `max_auto_breakage` | `low` | In `auto` mode, proposals above this breakage wait for an approval. |
| `scope.include_tags`, `scope.exclude_tags` | none | Which hosts the engine may act on, by sensor tag. A host with none of the include tags is out of scope, and so is every host when the list is empty. An exclude tag always wins. |
| `rollout.canary_tag` | none | Hosts with this tag are the canaries. Without it, a 5% sample is. |
| `rollout.wait` | `24h` | How long after the last canary verified the rest are tasked. |
| `notify` | none | Announces each new proposal through the [Feedback](feedback.md) extension. The notification approves nothing. |
| `monitor.auto_promote` | `false` | Promote hosts that finished a monitor window clean. |
| `monitor.default_window` | `24h` | How long a monitor proposal watches each host when neither the proposal nor the record sets a window. `10m` to `30d`. See [the window](mitigations/monitor.md#the-monitor-window). |
| `monitor.would_block_detection` | `false` | Install a managed rule that creates a `mitigation-would-block` detection on each would-block. When Cases is installed the detection is grouped into a case; otherwise it is a detection only. See [Detection on a would-block](mitigations/monitor.md#detection-on-a-would-block-optional). |
| `auto_propose` | on | See [Auto-propose](mitigations/auto-propose.md#configuration). |
| `ai.agent` | none | The `ai_agent` record the organization's AI features share. Naming it turns nothing on. |
| `ai.drafting` | off | `ai.drafting.enabled: true` lets the agent draft records for uncovered CVEs. `ai.capability` and `ai.daily_drafts` apply to drafting only. See [AI drafting](mitigations/ai-drafting.md#configuration). |
| `ai.review` | off | `ai.review.enabled: true` lets the agent read monitor hits, write down what it found and, if you allow it, move a mitigation along. Independent of drafting. See [AI review](mitigations/ai-review.md#configuration). |
| `ai.precheck` | off | `ai.precheck.enabled: true` lets the agent check each proposal waiting for approval, and with `may_approve: monitor` approve it into monitor mode. `daily_prechecks` (`1` to `500`, default `20`) caps the checks per day. See [AI check before approval](mitigations/ai-precheck.md#configuration). |

`include_tags` and `exclude_tags` hold at most 64 tags each. Set both `notify.channel` and `notify.destination`, or neither. A configuration that breaks one of these rules is refused.

An organization that never saved a configuration runs with these defaults, which means `scope.include_tags` is empty and no host is in scope. Nothing is proposed until you choose which hosts the engine may act on.

The configuration is checked when you save it, and an invalid value is refused with a message naming the key.

## Permissions

Mitigations uses the platform's standard [permissions](../../../8-reference/permissions.md#mitigations). Which roles hold them, and how to grant them in an organization created earlier, is under [Before you start: permissions](#before-you-start-permissions). A person, a user API key and an organization API key are treated the same: what a caller may do depends only on its permissions, and whether a proposal needs an approval at all depends on the organization's `mode`. A managed service provider can run every step, from writing an active record to approving a rollout, from infrastructure as code with keys that hold the permissions below.

Every request needs `ext.request`, plus the permissions in the table. No request needs `ext.conf.get`: the platform reads the extension's configuration with its own access, not the caller's.

| Request | Also needs |
| --- | --- |
| `exposure`, `exposure_summary`, `pipeline`, `status`, `proposals`, `catalog`, `catalog_status`, `authoring_kit`, `validate` | `mitigation.get`. The agent's health in `status` (`ai.agent_health`) reads the agent record and its secrets' metadata with `ai_agent.get` and `secret.get.mtd`; without them each check says `unknown`. The `config` and `exfil` blocks of `status` read the extension's configuration record's metadata with `ext.conf.get.mtd` and the `ext-exfil` configuration with `ext.conf.get`; without them that block says `unknown: true` and the rest of `status` answers. |
| `test_monitor` | `mitigation.get`. It runs with the caller's own access, so the caller also needs `sensor.task`. See [Run a test](mitigations/monitor.md#run-a-test). |
| `audit`, `propose` | `mitigation.set`, `mitigation.get` and `sensor.get`. `propose` with `in_scope` also needs `sensor.list`. `propose` also takes an optional `monitor_for` (`<n>m`, `<n>h` or `<n>d`, `10m` to `30d`) for a monitor proposal. |
| `approve` | `mitigation.approve` and `mitigation.get`. Where sensors carry `acl:` tags, `sensor.get` lets the engine check each host's tags before tasking it; without it the task goes out and Reliable Tasking checks the scopes (see [Sensors restricted by a resource ACL](#sensors-restricted-by-a-resource-acl)). |
| `reject` | `mitigation.approve` |
| `promote` | `mitigation.approve` and `mitigation.get`. Optional `expect_holds`: see [AI review](mitigations/ai-review.md#when-a-person-overrides-it). |
| `remove` | `mitigation.set` |
| `tick` | `mitigation.set`, `mitigation.get` and `sensor.get`. Runs the scheduled passes now, at most once a minute per organization. |
| `request_draft`, `request_precheck` | `mitigation.set` |
| `draft_outcome` | `mitigation.draft` or `mitigation.set` |
| `review_outcome`, `precheck_outcome` | `mitigation.get`. Only an AI session of the agent named in `ai.agent` may call them. |
| `activate_own_draft` | `ext.request` only. The request must come from an AI session of the agent named in `ai.agent`, which the platform names, and `ai.drafting.enabled` must be `true` and `ai.capability` must be `draft_and_activate`. The engine activates the draft with its own credential. |
| Any write to a record in the `mitigation` hive (create, change, enable, disable, delete, change its tags) | `mitigation.set` and `sensor.task` |
| The same writes, but only on a record that is a draft before and after | `mitigation.draft` instead of the two above |
| Setting a draft record active, with nothing else changed | `mitigation.activate` instead of the two above |
| Saving the extension configuration | `ext.conf.set` |

`mitigation.draft` and `mitigation.activate` exist so a key can write drafts, or activate a draft, without being able to task any sensor. See [what each permission allows](#the-draft-and-activate-permissions).

When the platform refuses a call, the answer starts with `permission_denied:` and names the missing permission. A check the engine makes itself answers `forbidden`: a missing `mitigation.*` permission (`forbidden: this action needs the mitigation.get permission`), or who may call `activate_own_draft`.

### The draft and activate permissions

Any write to a record normally needs both `mitigation.set` and `sensor.task`, because an active record leads to commands on your sensors. Two narrower permissions let a key do less, without `sensor.task`.

| Permission | Allows | Does not allow |
| --- | --- | --- |
| `mitigation.draft` | Creating or changing a record whose stored status and new status are both `draft`, deleting a draft record, and changing a draft's tags and enabled flag. | Touching an active record, or producing `status: active`. |
| `mitigation.activate` | Changing a record's `status` from `draft` to `active` when nothing else in the record changes. | Changing the content of a record, creating a record as active, deactivating a record, or deleting one. |

`mitigation.activate` only turns a draft on. It cannot turn an active record back off, because deactivating a record removes its mitigation from every host, and a key that can activate should not also be able to do that. It also cannot edit an active record, so a key that holds it cannot rewrite something a person approved.

An approved record version is identified by its hash. Status, enforcement and `monitor_for` are not part of the hash, so activating a draft does not create a new version.

`mitigation.set` with `sensor.task` keeps allowing everything. A key can write a draft with `mitigation.draft`, or with `mitigation.set` and `sensor.task` together. `mitigation.activate` alone cannot write a draft: it only changes the status of one that exists.

### The extension's own permissions

The extension acts with its own credential when it subscribes, updates, unsubscribes, reads records and sensors for its passes, installs the rules described on the [events page](mitigations/events.md#the-rules-the-extension-installs), and activates a draft for an AI agent allowed to do that. You do not manage this credential. It includes `mitigation.activate` so the engine can activate a draft on behalf of an agent in `draft_and_activate` capability.

## Sensors restricted by a resource ACL

A sensor tagged `acl:<scope>` (see [Resource ACLs](../../../7-administration/access/resource-acls.md)) only sends its replies and events to the Mitigations extension when the extension's API key is a member of every scope on the sensor. The extension's rules list `*` in `acl_scopes`, so they follow that key's membership.

**To mitigate restricted sensors**, add these org API keys as `api_key` members of each scope:

- the Mitigations extension's key, named `_ext-mitigation-<uuid>` in your organization's API keys, so the extension hears the sensor's answers;
- the Reliable Tasking extension's key, named `_ext-reliable-tasking-<uuid>`, so the task reaches the sensor.

**Until the Mitigations key is a member**, the extension sends no mitigation to such a sensor, whoever approved the rollout. The host shows **Not reached** with the reason `acl_scope_not_member`, and the detail names the scope and the key to add. A removal is still sent, because taking a mitigation off is always safe, but its answer may not come back, so the host stays **Removing**, with the same reason, and the extension looks at it again once a day. It sends the removal again once its key covers the sensor. A removal always ends: about an hour after the mitigation's time limit (`not_after`) has passed, the host shows **Removed**, unconfirmed, because the sensor takes the mitigation off by itself then. The removal of an older version that a new version replaces shows **Failed** after 6 retries, as any removal that is never answered does. Without this check, a task approved by someone who holds the scope would reach the sensor, but its answer would never come back, and the host would show "Sent to sensor" for days. A task that Reliable Tasking skips for a resource ACL reason ends the same way. When only the person who approved lacks the scope and the extension's key is a member, the extension sends the task again with its own key at its next scheduled run.

**After you add the key**, the extension sees the change at its next scheduled run: it reads its key's scopes every 30 minutes, whether or not the organization has work in progress. A host that ended `acl_scope_not_member` is checked again at the daily reconciliation; with nothing applied it then shows **Removed**, and you propose it again. Auto-propose does not propose it again by itself, as for any host that was removed. To retry at once, remove the mitigation from the host and propose it again.

The `status` request's `acl` block shows the scopes the extension's key holds as the extension last read them (`extension_scopes`, `scopes_since`) and whether any sensor of the organization carries an `acl:` tag (`restricts_sensors`).

## CLI

The `limacharlie mitigation` commands send the requests above. [Requests and CLI](mitigations/requests.md) maps each request to its command. From version 5.20.0, `mitigation catalog-install` installs catalog records and `mitigation record` manages the records.

```bash
limacharlie mitigation catalog-install --id copy-fail-algif-aead --oid "$OID"
limacharlie mitigation record activate --key copy-fail-algif-aead --oid "$OID"
limacharlie mitigation exposure-summary --oid "$OID"
limacharlie mitigation pipeline --oid "$OID"
limacharlie mitigation propose --id copy-fail-algif-aead --all-exposed --dry-run --oid "$OID"
limacharlie mitigation status --id copy-fail-algif-aead --oid "$OID"
```

## Related pages

- [Record format](mitigations/records.md) and [Requests and CLI](mitigations/requests.md)
- [Auto-propose](mitigations/auto-propose.md)
- [AI drafting](mitigations/ai-drafting.md)
- [Web path blocking](mitigations/web-path.md)
- [File read blocking](mitigations/file-read-deny.md), [RPC interface blocking](mitigations/rpc-interface-deny.md), [Kernel feature blocking](mitigations/kernel-feature-deny.md), [URL scheme disabling](mitigations/url-scheme-disable.md), [Service sandboxing](mitigations/service-sandbox.md) and [Defender ASR rules](mitigations/asr-rule-set.md)
- [Events](mitigations/events.md)
- [Vulnerability Reporting](vulnerability-reporting.md), which finds the exposed hosts.
- [Host Posture](host-posture.md) and [Application Control](app-control.md) for related controls.
