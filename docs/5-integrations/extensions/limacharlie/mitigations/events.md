# Mitigations events

Every lifecycle step of [Mitigations](../mitigations.md) is an event: a record is created or activated, the configuration changes, a proposal is made, decided, halted or finished, a host is changed, verified or restored, a CVE has no mitigation, an AI agent drafts one. The extension emits these as `mitigation.*` events, so you can route them with Outputs or react to them with a D&R rule like any other event.

## How events are delivered

The extension sends its events through a webhook adapter it creates in your organization, the same way the [Vulnerability Reporting](../vulnerability-reporting.md) extension does. They arrive as events of that adapter, with `target: edr` and the event name in the routing `event_type`. They go to your organization's own hooks endpoint.

- Delivery is **at least once**. Every event has a unique `event_id`, and a redelivery carries the same one. Deduplicate on it.
- Events are sent in batches: one request carries a JSON array of at most 500 events or 1 MiB, in the order they were committed. The order across separate deliveries is not guaranteed, so do not rely on arrival order. `ts` is the time of the change in whole seconds, so several events can share one.
- Nothing is sampled. For changes the extension makes itself (proposals, rollouts, host states, coverage), it writes the event in the same transaction as the change, so the event exists if and only if the change happened. Record and configuration events are different: the extension compares the record with its last snapshot, so several writes between two comparisons can produce one event, and the first comparison for an organization produces none. The only rate limit is on a source that is unbounded by nature: `mitigation.would_block` is at most one per host and mitigation per 10 minutes.

## The envelope

Every event carries these fields. `schema` is `1`, and fields are only ever added within a schema version.

| Field | Meaning |
| --- | --- |
| `event_type` | `mitigation.<name>`. |
| `event_id` | Unique per event, the same on a redelivery. |
| `schema` | `1`. |
| `ts` | Unix time, in whole seconds, of the change. |
| `id`, `hash`, `cves` | The mitigation record and its version, and the CVEs it lists. Empty when the event is about none. |
| `sid`, `hostname` | The host, on per-host events. Empty otherwise. |
| `proposal_id` | The proposal, when one is involved. Empty otherwise. |
| `actor` | Who acted. A person's email, `apikey:<key id>:<name>`, `dr:<rule name>`, a record's hive author, or a system actor such as `engine`, `sensor`, `platform`, `ext-vulnerability-reporting`, `ext-mitigation:auto` or `ext-mitigation:auto-propose`. |
| `actor_kind` | `user`, `api_key`, `ai_agent`, `dr_rule`, `engine`, `sensor`, `platform`, `vuln` or `unknown`. |
| `ai` | `{"agent": "<ai_agent record>", "session": "<AI session id>"}`. Present only when `actor_kind` is `ai_agent`. |

`actor_kind` comes from how the request was authenticated, never from the text of `actor`. `ai_agent` means the platform minted the credential for an AI session. `unknown` is the kind of record and configuration events: the hive names the author of a write, a person's email or a key's name alike, but not what kind of credential it was.

## Reacting to events

An event of the adapter is an ordinary sensor event, so a D&R rule matches it by name and reads its fields under `event/`. This rule opens a detection when an automatic proposal needs a decision:

```yaml
detect:
  target: edr
  event: mitigation.proposed
  op: and
  rules:
    - op: is
      path: event/created_by_kind
      value: engine
    - op: is
      path: event/state
      value: awaiting_approval
respond:
  - action: report
    name: mitigation-proposal-awaiting-approval
    priority: 2
```

Some patterns that work well:

- Page someone when `mitigation.halted` arrives for a mitigation of a CVE on your critical list.
- Open a ticket on `mitigation.uncovered_exposure` when `event/kev/known_ransomware` is true, without using AI drafting at all.
- Post to a channel on `mitigation.record_activated` or `mitigation.config_changed`, so a change of `mode` or of `ai.agent` is never silent.
- Alert on `mitigation.draft_outcome` with `outcome: no_result` and `attempts` of `3`, or on a `mitigation.reviewed` with `outcome: no_result` and no `next_attempt_at`: the AI did not finish three times in a row, usually because the agent's setup is incomplete.
- Open a ticket on `mitigation.draft_outcome` with `outcome: no_mitigation`: the AI found no workaround, so the fix for that CVE is to patch.
- Count `mitigation.verified` per `id` to show coverage progress.
- Alert on `mitigation.would_block` for a mitigation in monitor: it may be a legitimate use you are about to break, or an exploit attempt that was not stopped.

These events arrive after the change, in batches, so do not build a rule that needs one the instant it happens.

## Case filing

The extension installs a rule that raises the detection `mitigation-event` for per-host events. If the Cases extension is subscribed, the detection is filed as a case under the host and the mitigation. Without it, the detection is still raised and no case is filed, so an Output that forwards detections sends it. The rule covers every per-host event except `mitigation.removing`, the monitor events (`mitigation.monitoring`, `mitigation.would_block` and `mitigation.monitor_complete`) and the test events (`mitigation.test_started`, `mitigation.test_result`). A removal that is starting does not open a case, the `mitigation.removed` that ends it does. A skip because the thing is in use is filed into a separate case, grouped by host, mitigation and record version. The monitor events have their own rule, which is off by default. When `monitor.would_block_detection` is `true`, a `mitigation.would_block` (not one caused by a test), or a `mitigation.monitor_complete` that is not clean, is raised as the detection `mitigation-would-block`, priority 0, and filed into the host's and the mitigation's case. Without the Cases extension the detection is raised and no case is filed. A clean monitor window files nothing. See [Detection on a would-block](monitor.md#detection-on-a-would-block-optional). Events without a `sid` are never filed as cases.

## Records and configuration

The extension learns of a write to a mitigation record, or to its own configuration record, from the hive's audit entry. It reads the record, compares it with its last snapshot, and writes the events and the new snapshot together. The extension's regular pass, which runs every 30 minutes for an organization with work to do and reads an idle organization's records once a day, catches an audit entry that was lost. Events found that way carry `observed: reconcile` instead of `observed: audit`.

The first comparison for an organization fills the snapshot with no event, so subscribing does not announce every existing record as created.

| Event | When | Fields besides the envelope |
| --- | --- | --- |
| `mitigation.record_created` | A record the extension had not seen appears. | `status`, `enabled`, `title`, `breakage`, `platforms`, `action_type`, `created_by`, `created_by_kind`, `observed` |
| `mitigation.record_changed` | A record's hash changed. | `previous_hash`, `status`, `title`, `breakage`, `action_type`, `superseded_proposals` (how many approved proposals of the old version this ended), `observed` |
| `mitigation.record_activated` | `status` went from `draft` to `active`. | `previous_status`, `enabled`, `observed` |
| `mitigation.record_deactivated` | `status` went from `active` to `draft`. | `previous_status`, `removing_hosts` (how many hosts the engine starts removing from), `observed` |
| `mitigation.record_enabled`, `mitigation.record_disabled` | The record's enabled flag changed. | `status`, `observed`. `removing_hosts` on disabled. |
| `mitigation.record_deleted` | The record is gone. | `previous_status`, `removing_hosts`, `observed` |
| `mitigation.record_unparseable` | A stored record this version cannot read. | `problems` (codes, at most 20), `observed` |
| `mitigation.config_changed` | The extension configuration changed. | `changed` (the dotted keys), and `before` and `after` for `mode`, `max_auto_breakage`, `auto_propose.enabled`, `ai.agent`, `ai.drafting.enabled`, `ai.capability` and the `ai.precheck` keys when they changed. |

Deactivating, disabling or deleting a record starts the removal from its hosts at once (`mitigation.removing`). Changing a record supersedes the approved proposals of its old version at once.

## Proposals and rollouts

Proposal events carry the proposal's `hosts` (a count), `canaries`, `breakage`, `automated`, `state`, `enforcement`, `created_by_kind` and `decided_by_kind`, and `created_by_ai`, `decided_by_ai` or `promoted_by_ai` when an AI session acted. Every proposal event also carries `trigger`, and `auto_batch_id` and `follows` when they are set.

| Event | When | Fields besides the proposal's |
| --- | --- | --- |
| `mitigation.proposed` | A proposal is created. | `trigger` (`request`, `request_noscan`, `exposure`, `activation` or `reconcile`), `auto_batch_id`, `follows`, `activated_by`, `activated_by_kind` and `activated_by_ai` (for `activation`), `note`, and the audit summary. |
| `mitigation.approved`, `mitigation.rejected` | A decision. | `automated`, `note`. `automated: true` means the engine's own `auto` mode approved it. An approval into monitor mode carries `enforcement: monitor`, and one the AI agent made carries `by: ai_agent:<name>` (see [AI check before approval](ai-precheck.md#approving-into-monitor-mode)). |
| `mitigation.auto_approval_withheld` | `auto` mode did not approve a proposal. | `reason`: `one_way_change`, `in_use`, `reboot_change` or `breakage_above_max`. |
| `mitigation.audit_done` | Every host of an audit answered, or the audit passed its deadline. | `audit_id`, `hosts`, `answered`, `would_apply`, `one_way`, `refused`, `unsupported`, `no_answer`, `in_use_yes` |
| `mitigation.wave_started` | The engine starts tasking a wave of hosts. | `wave` (`0` for canaries, `1` for the rest), `kind` (`canary`, `rest`, `promotion_canary` or `promotion_rest`), `hosts` or, for a promotion, `include` |
| `mitigation.halted` | A rollout or a promotion stops. | `reason`, `detail`, `promotion`. Reasons include `canary_not_verified`, `canaries_removed`, `one_way_canary`, `canary_skipped_in_use`, `canary_sensor_too_old`, `canary_monitor_unavailable`, `promotion_canary_failed`, `no_clean_canary`, `leader_halted`, `leader_rejected`, `leader_superseded`, `leader_expired`, `leader_unverified`, `leader_missing` and `free_tier_limit`. |
| `mitigation.superseded` | A record change replaced an approved proposal, or a person replaced a waiting one (`reason: replaced`, see [Leaving hosts out](ai-precheck.md#leaving-hosts-out)). | `new_hash` (empty when the record was deactivated or deleted, and for `replaced`), `reason`, `detail` |
| `mitigation.proposal_expired` | Nobody decided within 7 days. | `detail` |
| `mitigation.rollout_done` | Every host of the proposal was tasked. | `applied`, `failed`, `skipped`, `not_reached`, `monitoring`, `removed`, `in_flight` (hosts still moving: tasked, being removed, waiting for a reboot, or drifted) |
| `mitigation.promoted` | Hosts were promoted from monitor to enforce. | `promoted_hosts`, `automated`, `promoted_by_ai`, `by` (the caller: `ai_agent:<name>` when an AI agent promoted, see [AI review](ai-review.md#how-far-the-ai-may-move-a-mitigation)), `attempt_id` (the id of the promote attempt, also on each host row it chose as `promotion_attempt`), and the `note` of the call |
| `mitigation.review_requested`, `mitigation.reviewed` | An [AI review](ai-review.md#events) of monitor hits started, and the agent reported it (`outcome: reported`) or did not finish (`outcome: no_result`, recorded by the engine). These are about the monitor run, with no `sid`, and are never filed as cases. | `review_id`, `agent`, `may_advance`, `reasons`, `review_hosts`, `stuck_candidates` on the request. `recommendation`, `summary`, `culprits`, `stuck_hosts`, `action_taken`, `blocks_ai_advance` and `by: ai_agent:<name>` on the report. `reason: no_report`, `attempts` and `next_attempt_at` on a review that did not finish. |
| `mitigation.promotion_withheld` | `monitor.auto_promote` did not promote a host. | `reason`: `reboot_change`, `one_way_change`, `in_use` or `ai_approved` (the AI agent approved the monitor rollout: a person promotes it). `hosts`. |
| `mitigation.precheck_requested`, `mitigation.prechecked` | An [AI check](ai-precheck.md#events) of a proposal waiting for approval started, and the agent reported it (`outcome: reported`) or did not finish (`outcome: no_result`). About the proposal, with no `sid`, and never filed as cases. | `precheck_id`, `agent`, `may_approve`, `digest`, `reason`, `precheck_hosts` on the request. `recommendation`, `summary`, `precheck_hosts`, `hosts_summary`, `evidence`, `action_taken` and `by` on the report. `reason: no_report`, `attempts` and `next_attempt_at` on a check that did not finish. |

A follower proposal of an automatic batch has no canary wave. Its one `mitigation.wave_started` is of kind `rest`.

## Per host

Every per-host event carries `sid`, `hostname`, `id`, `hash`, `cves`, `proposal_id` and `state`, and when present `reason`, `detail`, `not_after` (the unix time at which the sensor removes the mitigation by itself) and, for a host in monitor, `enforcement: monitor` and `monitor_class`.

| Event | When | Fields besides the common ones |
| --- | --- | --- |
| `mitigation.applied` | The apply landed. | `state` is `applied`, or `pending_reboot` when the change takes effect after a restart. `promoted_from: monitor` after a promotion. `partners_missing`: the [mitigations this one needs](records.md#mitigations-that-need-each-other) that are not in place on the host, when there are any. |
| `mitigation.verified` | The sensor read the change back and confirmed it. | `partners_missing`, as above. |
| `mitigation.skipped` | The host was not changed. | `state`: `unsupported`, `not_applicable`, `skipped_in_use` (with `in_use`) or `not_reached` (with `op`). |
| `mitigation.failed` | The apply or the removal failed. | `reason`. `stage: promotion` for a refused promotion. |
| `mitigation.drift` | The sensor saw the host change away from the mitigation. | |
| `mitigation.blocked` | An enforced mitigation blocked a connection, an execution, a file write, a web request, a file read, a kernel feature call, a socket, a kernel module load or a Defender rule. | `denials` (how many denials this one report stands for, since the sensor folds repeated ones together), `first_seen_ms` and `last_seen_ms`. The sensor's report is in `sensor`: it holds the `kind` and that kind's fields. `web_path` (a blocked web request: the `server` that refused it, `nginx`, `apache` or `iis`, and for a header rule `headers: inferred` or `not_logged`; see [Web path blocking](web-path.md)), `file_write` (a refused write: `operation`, `image`, `target_path` and `member_class`; see [Blocking a program's writes](file-write-deny.md#events)), `file_read` (a refused read, copy or link: `operation` and `target_path`; see [File read blocking](file-read-deny.md)), `kernel_feature` (a refused kernel feature call: `feature`, `pid`, `tid`, `comm`, `image`, `uid`, `hook`; see [Kernel feature blocking](kernel-feature-deny.md)) and `asr` (a Defender rule that blocked: `rule`, `rule_name`, `action`, `image`, `target_path`, `user`; see [Defender attack surface reduction rules](asr-rule-set.md)), `ingress` and `bind` (an inbound packet dropped or a `bind()` refused by a port rule: `proto`, `port`, `source_address`, `source_port`, `bind_address` for a bind, and the local `pid`, `uid` and `image` where known; see [Port blocking](net-port-deny.md)) and `socket_family` (a refused socket: `family`, `family_num`, `type`, `protocol`, `pid`, `tid`, `uid`, `comm`; see [Socket family blocking](socket-family-deny.md)). A kernel module block's report has no `kind`: it carries `source` (`module_request` or `modprobe_exec`), `module`, `requested` and `process` (see [Kernel module blocking](module-block.md)). RPC interface, URL scheme, service sandbox, service network and file permission mitigations report no blocks, and neither do the mitigations that set a value or turn a service, driver, task or daemon off. One event per block report from the sensor, so sum `denials` to count. |
| `mitigation.monitoring` | A host started monitoring. | `monitor_class` |
| `mitigation.would_block` | A monitored mitigation would have blocked something. | `culprit`: what tried it (`kind`, `process_path`, `command_line`, `user`, `parent_path`, `target`, `source`, `count`, `first_at`, `last_at`, `test`). At most once per host and mitigation per 10 minutes, except that a cause the host's row does not know yet (up to five per host) is reported at once. The kinds of the blocks above apply, and a URL scheme mitigation adds `kind: url_scheme` (see [URL scheme disabling](url-scheme-disable.md)). A file permission mitigation adds `kind: file_exec` (see [File permission tightening](file-mode.md)). A kernel module block counts `module_request`, `modprobe_exec` and `modprobe_user` (a user's `modprobe` command; see [Kernel module blocking](module-block.md)), and a Linux service mitigation `unit_running` and `unit_start` (see [Linux service disabling](service-disable.md)). The Windows service, scheduled task and driver mitigations add `service_running` and `service_start`, `task_running` and `task_run`, and `driver_loaded` and `driver_load` (see [Windows service disabling](windows-service-disable.md), [Scheduled task disabling](scheduled-task-disable.md) and [Kernel driver disabling](driver-disable.md)). These and the Linux unit kinds name the service, unit, task or driver and no program, so their culprit's `process_path` stays empty. The `culprit` is built from the event's per-kind fields: the process the block names as `image` is the culprit's `process_path`, and its `uid` or `user` is the culprit's `user`. For a refused read the culprit is the subject program and the protected directory, never the file it tried to read. A field the kind does not carry (`command_line` for `url_scheme`, `asr`, `file_read` and `kernel_feature`) stays empty. The event also carries `kind` at the top level. The kind-specific fields themselves (`operation`, `feature`, `hook`, `rule`, `rule_name`, `action`, `scheme`) are in the sensor's report in `sensor`, as they are on `mitigation.blocked`. |
| `mitigation.monitor_complete` | A host's monitor window ended. | `monitor_class` (`clean`, `would_block` or `incomplete`) and `clean`. |
| `mitigation.test_started` | A test was sent to a monitoring host (see [Run a test](monitor.md#run-a-test)). | `test_id`, `probe` (`modprobe_user` or `bind`), `target`, and who asked in `actor` and `actor_kind` (with `ai` for an AI session) |
| `mitigation.test_result` | A test has its result. | `test_id`, `result` (`seen`, `not_seen` or `unavailable`) and `detail` |
| `mitigation.removing` | The extension starts a removal. | `cause`: `manual`, `patched`, `expired`, `replaced`, `record_deactivated`, `record_deleted`, `sensor_deleted` or `uninstall`. A removal that is already wanted emits nothing again. |
| `mitigation.removed` | The removal was confirmed, or it was unconfirmed at the mitigation's `not_after`. | `cause`, `confirmed`, `after_reboot` |
| `mitigation.expired` | The mitigation reached its expiry. | Read `state` and `reason`: the sensor may have removed it, found the host drifted (`expired_drift`), failed to remove it (`expiry_failed`), or removed it with the change still waiting for a reboot. |
| `mitigation.restored` | A deleted sensor came back. | |

Events of a proposal in monitor mode also carry `monitor_for`, its monitor window.

## Coverage and AI drafting

None of these has a `sid`.

| Event | When | Fields besides the envelope |
| --- | --- | --- |
| `mitigation.uncovered_exposure` | A known-exploited CVE has exposed hosts and no record, active or draft, lists it. Once per episode. `kev` and `packages` carry the facts the extension has at that moment. The `kev` entry and the package names come from the CVE's findings that were waiting in the inbox, and the KEV entry in Vulnerability Reporting's totals adds name, vendor, product, and the dates and `known_ransomware` when it sends them. An exposure found only by the daily coverage check has no package names. `mitigation.draft_requested` carries the same facts. | `cve`, `episode`, `hosts_seen` (a count), `platforms`, `packages` (names, at most 20), `kev` (`date_added`, `due_date`, `vendor`, `product`, `name`, `known_ransomware`), `severity`, `epss` |
| `mitigation.covered` | A record listing the CVE appeared, which ends the episode. | `cve`, `episode`, `id`, `status`, `observed` |
| `mitigation.draft_requested` | The engine asked your [AI agent](ai-drafting.md) to draft a record. | The fields of `mitigation.uncovered_exposure`, plus `round`, `agent`, `capability` and `reason` (`new_exposure`, `retry_after_30d`, `retry_unfinished` when the last round did not finish and is tried again a day later, `agent_changed` when the organization named another agent after the last one ended with no draft, `requested_by`, or `resent` when the same round is sent once more because no outcome came back; a resent event also carries `deliver_before`). |
| `mitigation.draft_declined` | A person deleted or disabled the draft the [AI agent](ai-drafting.md#declined) reported, or edited it so it no longer lists the CVE. Once per CVE. | `cve`, `cves`, `round`, `id` (the record), `change` (`deleted`, `disabled` or `edited`), `declined_by` (absent when unknown), `draft_agent`, `draft_session`, `next_attempt_at` (the 30-day re-check), `observed`, and the change's actor as on the record events. |
| `mitigation.draft_outcome` | The agent reported, the engine activated the draft the agent reported, or no report came by the round's deadline. | `cve`, `round`, `outcome` (`drafted`, `activated`, `no_mitigation`, `failed` or `no_result`), `record_id`, `summary`, `ai`, `attempts` (consecutive rounds that did not finish) and, except for `drafted` and `activated`, `next_attempt_at`. `no_result` is recorded by the engine (`by: engine`) with `reason: no_report` and an empty `summary`. A report that arrives late for a round already recorded as `no_result` carries `replaces: no_result`. |

An episode is one stretch of time during which a CVE had exposed hosts and no record. If you delete the covering record, or edit it so it no longer lists the CVE, while hosts are still exposed, the next episode opens as follows. With [AI drafting](ai-drafting.md) on, the extension checks coverage at once, opens episode 2 and emits `mitigation.uncovered_exposure` again. With drafting off and auto-propose on there is no such check: episode 2 opens when the next new finding for the CVE arrives. With both off, no episode opens. More hosts of the same episode only raise `hosts_seen`. When the deleted record was a draft the AI wrote, the new episode does not ask the AI for another one: see [Declined](ai-drafting.md#declined).

## The rules the extension installs

The extension installs the rules it needs in your organization, and they are listed with its other rules in the D&R view. Besides the rules that carry sensor replies and exposure events to it, these are the ones that matter for events:

- `ext-mitigation-records` watches the hive's audit entries for the `mitigation` hive and for the extension's configuration record, and sends them to the extension.
- `ext-mitigation-ai-draft` exists only while `ai.agent` is set and `ai.drafting.enabled` is `true`, and starts the drafting agent. See [AI drafting](ai-drafting.md#the-trigger-rule).
- `ext-mitigation-ai-review` exists only while `ai.agent` is set and `ai.review.enabled` is `true`, and starts the review agent. Each rule is installed and removed by its own switch. See [AI review](ai-review.md#events).
- `ext-mitigation-ai-precheck` exists only while `ai.agent` is set and `ai.precheck.enabled` is `true`, and starts the AI check. See [AI check before approval](ai-precheck.md#events).
- The case rules described above. `ext-mitigation-cases-monitor` exists only while `monitor.would_block_detection` is `true`.

The rules that carry sensor replies and exposure events, `ext-mitigation-records` and the AI rules list `*` in `acl_scopes`, so they act on sensors restricted by a resource ACL once the extension's API key is a member of their scopes. The case rules, which only report, list none. See [Sensors restricted by a resource ACL](../mitigations.md#sensors-restricted-by-a-resource-acl).

You can write your own rules on `mitigation.*` events next to these. Do not edit the rules the extension installs: it rewrites them on its regular pass.

## Volume

For one organization with 100,000 exposed hosts, one CVE and one record in `approve` mode:

| Step | Events |
| --- | --- |
| Exposure | 100,000 Vulnerability Reporting `opened` events feed the inbox. One `mitigation.uncovered_exposure` only if no record exists. |
| Auto-propose | 400 `mitigation.proposed` for hosts split into proposals of 250, and as many `mitigation.approved` once approved. |
| Rollout | Two `mitigation.wave_started` for the leader, one for each follower, and one `mitigation.applied` and one `mitigation.verified` per host. |
| Steady state | One `mitigation.blocked` per block report from a sensor, each folding repeated denials together. |
| Patch day | One `mitigation.removing` and one `mitigation.removed` per host. |

A request carries up to 500 events, so the 200,000 `mitigation.applied` and `mitigation.verified` events of this rollout are about 400 requests to your hooks endpoint, not 200,000.
