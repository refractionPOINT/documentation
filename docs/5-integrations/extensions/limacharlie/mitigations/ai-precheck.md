# AI check before approval

A proposal that waits for approval asks one question: should this be applied to these hosts? The audit says what the change would do on each host, but not whether the thing it blocks is installed and used there, whether monitor runs of the same mitigation elsewhere in your organization had hits, or which hosts are better left out. The AI check asks an AI agent to look at those questions before you decide. It writes down what it found on the proposal, and you approve as before.

The AI check is off by default. It runs only with `ai.agent` set and `ai.precheck.enabled: true`. It uses the same agent as [AI drafting](ai-drafting.md) and [AI review](ai-review.md), but each feature has its own switch: the check needs neither of the others.

By default the agent only writes down what it found. If you allow it, the agent may also approve a proposal it checked **into monitor mode**, where nothing is blocked. It never approves a proposal to enforce, never rejects one, and never changes which hosts a proposal holds.

## What it does

1. A proposal starts waiting for approval: [auto-propose](auto-propose.md) made it, or someone called `propose` while your organization runs in mode `approve`. The engine queues one check for it and emits `mitigation.precheck_requested`.
2. A rule the engine installs in your organization answers that event by starting an AI session for your agent. The session is told which proposal, which mitigation and which hosts to look at, and what it may do.
3. The agent reads with its own identity: the proposal (`status` with `proposal_id`), the mitigation record, the hosts' inventory and packages, your organization's telemetry for use of what the record blocks, and the monitor results of the same mitigation on other hosts (`pipeline` and `status`). It reports with `precheck_outcome`. It also judges how narrow the mitigation is (see [how the AI chooses a mitigation](ai-drafting.md#how-the-ai-chooses-a-mitigation)): when a narrower record would close the same flaw, its evidence says "Narrower record possible:" and what it would be, and it does not recommend enforcing a broad record whose description does not explain why it cannot be narrower.
4. The engine stores the check on the proposal and emits `mitigation.prechecked`. The Mitigations console shows it where you approve.
5. Only if your organization allows it, and only after a check that recommends **Monitor first** or **Safe to enforce**, the agent may approve the proposal into monitor mode.

A check never changes the proposal: no host is added or left out, and nothing is approved or rejected by the report itself.

## Configuration

Set it in the **AI check before approval** part of the organization settings on the Mitigations page (**How this org runs**), or in the extension configuration, which Git Sync can carry. Turning the check on without `ai.agent` is refused when you save.

```yaml
ai:
  agent: mitigation-drafter   # the ai_agent record; naming it turns nothing on
  precheck:
    enabled: true             # default false
    may_approve: none         # none | monitor, default none
    daily_prechecks: 20       # 1 to 500, default 20
```

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `false` | Check each proposal with the AI when it starts waiting for approval. While it is `false` no check starts and the check's rule is removed. |
| `may_approve` | `none` | `none`: the agent only writes down what it found. `monitor`: after a check that recommends `enforce` or `monitor_first`, the agent may approve that proposal into monitor mode. It counts only while `enabled` is `true`. |
| `daily_prechecks` | `20` | The most checks started per organization per UTC day, `1` to `500`. Each check is one AI session, billed by the AI provider you chose. A check that cannot start today waits for tomorrow. |

When you save, the engine fills every field, so the configuration you read back says what you set. `status` under `ai.precheck` says what runs and how many checks were used today: `enabled` is `true` there only with an agent named, and `may_approve` reads `none` while the check is off. While the check is on, `waiting` reads `daily_limit` when queued checks wait for the next UTC day's allowance (`waiting_for_rule` while the rule is being installed), and `backfill` reads `pending` while the engine still looks for waiting proposals that have no check, `done` otherwise.

## When a check runs

- **Once per proposal**, when it starts waiting for approval.
- **When a person asks.** **Ask again** on the proposal (the `request_precheck` request, which needs `mitigation.set`) asks for a new check. The answer says whether it was sent at once (`state: requested`) or waits (`state: queued`, with `waiting`: `daily_limit` for tomorrow's allowance, `waiting_for_rule` while the rule is being installed, or `pass` when the engine's next pass sends it within a minute). It is refused with `already_requested` while a check of that proposal is still out, `already_decided` once the proposal is decided, `precheck_off` while the check is off, `no_agent` without an agent, and `not_found` for an unknown proposal.
- **Proposals that were already waiting** when you turned the check on, or that started waiting while it was off, are checked too, without anyone asking. They come after every other check (new proposals, requests, retries), oldest proposal first, within the same daily allowance, so they never hold up a new proposal's check. What the day's allowance does not cover waits for the next UTC day. The check event's `reason` is `backfill` for these.
- A proposal that already has a check, finished or not, is not picked up by this catch-up. A check that ended `no_result` is retried as described in [When the check does not finish](#when-the-check-does-not-finish). Use **Ask again** for a new check of any other proposal.

Once a proposal is decided by any path (approved, rejected, expired, replaced), nothing more is asked about it.

## What the check writes

| Field | Meaning |
| --- | --- |
| `recommendation` | `enforce` (safe to enforce), `monitor_first` (approve into monitor mode first), `exclude_hosts` (leave some hosts out) or `do_not_approve`. |
| `hosts` | Up to 200 of the proposal's hosts, each with a `verdict` (`ok`, `monitor_first` or `exclude`) and a reason of up to 300 characters. Only the proposal's own hosts are kept, named by the engine's own host record, never by the agent's text. Others are left out and counted in `hosts_dropped`. |
| `hosts_summary` | Up to 2,000 characters about the hosts the agent did not list one by one. |
| `evidence` | Up to 10 short findings the agent based its recommendation on. |
| `summary` | Up to 2,000 characters. |
| `action_taken` | `none`, `approved_monitor` when the agent approved into monitor mode, or `refused:<reason>` when it tried to approve and was refused. |

The engine keeps the newest 5 checks of each proposal.

### Where you see it

- **The proposal's side panel** has an **AI check** block: the recommendation in plain words (**Monitor first**, **Safe to enforce**, **Leave out 2 hosts**, **Don't approve**), the agent's summary, a table of the hosts it looked at with each verdict and reason, what it found, when it ran, which agent, a link to the AI session, and **Ask again**.
- **Approve as.** For an enforce proposal whose mitigation can run in monitor mode, the panel lets you approve it as proposed (**Enforce**) or into monitor mode (**Monitor first**). When the check recommends monitoring first, **Monitor first** is selected for you; you can change it. A proposal that follows another one in an automatic batch rolls out with that batch and is approved as proposed.
- **Leave these out.** When the check names hosts to leave out, the panel offers **Leave these N hosts out**. It opens the propose dialog with those hosts ticked: the new proposal replaces the waiting one, for the same hosts without the ticked ones, and the dialog shows how many hosts it would hold before you send it. See [Leaving hosts out](#leaving-hosts-out).
- **Needs you and the board.** A card whose proposal waits for approval says what the check suggests in one line, for example "AI suggests: Monitor first".

## Approving into monitor mode

`approve` takes an optional `enforcement`. With `monitor`, an enforce proposal is approved as a monitor rollout: its hosts report what the mitigation would block and block nothing until they are promoted. The monitor window is the one a monitor proposal of that record gets: the record's `monitor_for`, else the organization's `monitor.default_window`, else 24 hours. Any caller holding `mitigation.approve` may use it.

It is refused with:

- `monitor_unsupported` when the mitigation's action cannot run in monitor mode;
- `monitor_not_for_batch` for a proposal that follows another one in an automatic batch, or for the first proposal of a batch whose other proposals are still to roll out (a batch moves in one enforcement);
- `bad_request` for `enforcement: enforce` on a monitor proposal (a monitor proposal is moved to enforce with `promote`).

### What the agent may approve

The agent approves with its own identity, the `ai_agent` record's API key, so its key needs `mitigation.approve`. On top of that, every approval made by an AI session of your agent is checked in one place:

| Refusal | When |
| --- | --- |
| `ai_may_not_approve` | `may_approve` is not `monitor`, the check is off, or the call comes from another agent than the one configured. |
| `ai_approves_monitor_only` | The approval would enforce. The agent may only approve into monitor mode. |
| `ai_precheck_missing` | The proposal's newest check is not one this agent reported. |
| `ai_precheck_not_approving` | The check recommended `exclude_hosts` or `do_not_approve`. |
| `ai_may_not_reject` | The agent tried to reject. Only a person rejects. |

A refusal is recorded on the check as `refused:<reason>`. None of this limits a person's approval.

**A monitor rollout the agent approved stays in monitor mode** until a person promotes it: `monitor.auto_promote` does not promote it (the reason is `ai_approved`). A monitor rollout a person approved is promoted as your organization promotes any other.

## Leaving hosts out

The agent never changes a proposal's hosts. Leaving hosts out stays your decision, made with `propose`:

- `replaces: <proposal_id>` names a proposal of the same mitigation that waits for approval. Without `sids`, the new proposal is for that proposal's hosts; `sids` narrows them. In the same call the replaced proposal ends `superseded` with reason `replaced`. It is refused with `not_replaceable` when that proposal is gone, decided, of another mitigation or record version, or the first proposal of a batch whose other proposals are still to roll out.
- `exclude_sids` (at most 200, needs `replaces`) lists hosts of the replaced proposal to leave out. They are reported as left out with the reason `excluded_by_request`, and [auto-propose](auto-propose.md#why-a-host-is-left-out) does not propose them again for this version of the record. A later `propose` that names them may.

Both work with `dry_run`, which is how the console shows the count before you send. An AI session of your agent cannot use either field.

## When the check does not finish

The check follows the same rules as the [AI review](ai-review.md#when-the-review-does-not-finish):

- A check still waiting at its deadline (the agent's session time limit plus 30 minutes, never later than 24 hours) ends `no_result`. It decides nothing. The engine emits `mitigation.prechecked` with `outcome: no_result`, and the console says "The AI check did not finish" with the next try.
- While the proposal still waits for approval, it is checked again 24 hours later.
- After three `no_result` checks in a row the check is `stuck`: it is not retried by itself, the console says the agent's setup needs a look (see [Check the agent's setup](ai-drafting.md#check-the-agents-setup)), and **Ask again** still asks.
- A late report is still accepted, as documentation. A report for a decided proposal decides nothing.

## Events

Both events are about the proposal (no `sid`) and are never filed as cases.

| Event | When | Fields besides the envelope |
| --- | --- | --- |
| `mitigation.precheck_requested` | A check starts. | `precheck_id`, `agent`, `may_approve`, `digest`, `reason` (`proposed`, `requested`, `retry` or `backfill`: a proposal that was waiting with no check) and `precheck_hosts` (`sid`, `hostname`, `canary`; at most 200). |
| `mitigation.prechecked` | The agent reported, or the check did not finish. | `outcome` (`reported` or `no_result`), `precheck_id`, `recommendation`, `summary`, `precheck_hosts` (the hosts the agent listed, each with its verdict; `hosts` is the proposal's host count), `hosts_summary`, `evidence`, `action_taken` and `by: ai_agent:<name>` (`by: engine` for `no_result`, with `reason: no_report`, `attempts` and, below three in a row, `next_attempt_at`). A late report that replaces it carries `replaces: no_result`. |

When the agent approves, `mitigation.approved` carries `by: ai_agent:<name>` and `enforcement: monitor`. The engine installs the rule `ext-mitigation-ai-precheck` while `ai.agent` is set and `ai.precheck.enabled` is `true`, and removes it otherwise. See [Events](events.md).

## From the API

| Item | Details |
| --- | --- |
| `ai.precheck` | In the configuration, and in `status` under `ai.precheck` with `used_today`, `waiting` (while the check is on) and `backfill` (`pending` or `done`). |
| `status` with `proposal_id` | `ai_precheck` (the newest check) and `ai_prechecks` (up to 5, newest first). Absent when none ran. |
| `pipeline` card | `ai_precheck`: the newest check of the proposal the card's `approve` step names, `null` otherwise. Also on the cards that need you. |
| `request_precheck` | `{proposal_id}`. Needs `mitigation.set`. See [When a check runs](#when-a-check-runs). |
| `precheck_outcome` | Used by the agent. Needs `mitigation.get`, and only an AI session of the agent the check was sent to may call it. |
| `approve` | Takes `enforcement: monitor`. See [Approving into monitor mode](#approving-into-monitor-mode). |
| `propose` | Takes `replaces` and `exclude_sids`. See [Leaving hosts out](#leaving-hosts-out). |

An `ai_precheck` holds `precheck_id`, `id`, `proposal_id`, `hash`, `state` (`requested`, `reported` or `no_result`), `requested_at`, `result_deadline` (while requested), `at`, `agent`, `session`, `reason`, `recommendation`, `hosts`, `hosts_summary`, `evidence`, `summary`, `action_taken`, and when they apply `action_at`, `attempts`, `stuck`, `next_attempt_at` and `hosts_dropped`.

## Limits

- The check is advice from an AI model, based on what it could read. Read its reasons before you rely on it, and keep `may_approve` at `none` until you trust how your agent checks.
- A check looks at up to 200 hosts one by one and summarises the rest.
- Events are delivered at least once. The check's idempotent key makes a redelivered `mitigation.precheck_requested` start no second session.
