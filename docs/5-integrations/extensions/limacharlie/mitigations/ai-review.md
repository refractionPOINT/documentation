# AI review of monitor hits

When a mitigation in [monitor mode](monitor.md) would have blocked something, a person has to read the hits before the mitigation moves on: was it a test, legitimate software that enforcing would break, or an attacker? AI review asks an AI agent to read the hits first. It writes down what it found, and, only if you allow it, moves the mitigation one step along.

AI review is off by default. It runs only with `ai.agent` set and `ai.review.enabled: true`. `ai.agent` names the organization's AI agent once, and [AI drafting](ai-drafting.md) uses the same agent, but the two features are independent: the review needs no drafting switch, and drafting needs no review switch. Either can be on without the other. The agent runs on the AI provider and credential you picked. Nothing falls back to anyone's connected provider.

## What it does

1. The engine notices something new in a monitor run (see [When a review runs](#when-a-review-runs)) and emits `mitigation.review_requested`.
2. A rule that the engine installs in your organization answers that event by starting an AI session for your agent. The session is told which mitigation and which hosts to look at, why the review was asked for, and how far it may go.
3. The agent reads the hits with the same read requests you can use (`status`, `pipeline`), under its own identity. It puts each distinct culprit in a class, picks a recommendation, and reports with `review_outcome`.
4. The engine stores the review and emits `mitigation.reviewed`. The Mitigations console shows it, and when [Cases](#cases) is installed it adds a note to the host's case.
5. If the recommendation is `hold`, the mitigation stops in **Held** until a person looks. If the recommendation is `advance` and the organization allows it, the agent can then move the mitigation along, within [the limits below](#how-far-the-ai-may-move-a-mitigation).

A review changes nothing on a host by itself. Every review and every move the AI makes is a [lifecycle event](#events), so you can alert or report on them.

## Configuration

Set it in the **AI review of hits** section of the organization settings on the Mitigations page (**How this org runs**), or in the extension configuration, which Git Sync can carry. It needs `ai.agent` to be set: turning the review on without an agent is refused when you save. It does not need `ai.drafting.enabled`.

```yaml
ai:
  agent: mitigation-drafter   # the ai_agent record; naming it turns nothing on
  review:
    enabled: true             # default false
    may_advance: canary       # none | canary | enforce, default none
    min_interval: 1h          # 10m to 7d, default 1h
    daily_reviews: 20         # 1 to 500, default 20
```

This example turns on the review alone. To also draft, add `drafting: {enabled: true}` under `ai` (see [AI drafting](ai-drafting.md#configuration)). `ai.capability` and `ai.daily_drafts` belong to drafting and do nothing for the review.

| Key | Default | Meaning |
| --- | --- | --- |
| `enabled` | `false` | Review hits with the AI. While it is `false` no review starts and the review rule is removed. It is independent of `ai.drafting.enabled`. |
| `may_advance` | `none` | How far the agent may move a mitigation. `none`: it only writes down what it finds. `canary`: it may start a monitoring mitigation's promotion, which stops after the canaries. `enforce`: it may also take a canary on to rolling out and enforced. See [below](#how-far-the-ai-may-move-a-mitigation). |
| `min_interval` | `1h` | The least time between two reviews of the same monitor run of a mitigation. `<n>m`, `<n>h` or `<n>d`, `10m` to `7d`. It stops the same run being reviewed again and again when hits keep arriving. |
| `daily_reviews` | `20` | The most reviews started per organization per UTC day, `1` to `500`. Each review is one AI session, billed by the provider you chose. A review that cannot start today waits for tomorrow. |

When you save, the engine fills every field, so the configuration you read back, and `status` under `ai.review`, say exactly what runs. `status` also shows how many reviews were used today.

## When a review runs

A review is asked for when something new shows up, never on a timer. A monitor run gets reviewed when:

| Reason | What happened |
| --- | --- |
| `new_culprit` | A host reported a cause that no other host of the run had: a new combination of the kind of attempt, the process, the user and the target. See [What tried it](monitor.md#what-tried-it). |
| `new_host` | A host reported its first would-blocks. |
| `window_not_clean` | A host's monitor window ended with hits. |

Hits from a [test](monitor.md#run-a-test) never trigger a review and never count. Several reasons that arrive before the review starts are merged into one review.

Two limits apply to every organization. `min_interval` spaces the reviews of one mitigation, and `daily_reviews` caps the day. Both keep the cost of a noisy mitigation bounded. A run can be reviewed while its hosts are being rolled out in monitor mode, while they monitor, and while the rollout is halted. Once it moves past that, there is nothing left to review. Turning `enabled` off drops everything waiting.

## What the review writes

For each review the agent reports:

- **Culprits.** For each distinct cause (kind, process, user, target) a class and a reason of up to 500 characters:

  | Class | Meaning |
  | --- | --- |
  | `legitimate` | Software your hosts depend on. Enforcing would break it. |
  | `exploit_attempt` | It looks like an attack. |
  | `test` | Someone testing. |
  | `unclear` | The agent could not tell. |

- **A recommendation.**

  | Recommendation | Meaning |
  | --- | --- |
  | `hold` | A person should look before this moves on. It puts the [`ai_review` hold](#holds-when-a-review-stops-everything) and the mitigation goes to **Held**. |
  | `advance` | Nothing worrying found. It is fine to move on. |
  | `narrow` | Legitimate software would break. The record should be narrower. With [AI drafting](ai-drafting.md) on, the agent may draft a narrower record, and only under your `ai.capability`: it never activates one unless you chose `draft_and_activate`. With drafting off it drafts nothing and says in its summary how to narrow the record. |

- **A summary** of up to 2,000 characters.
- **Stuck hosts** (optional): hosts that look patched but still carry the mitigation. See [Stuck removals](#stuck-removals).

The engine keeps the newest 10 reviews of each monitor run, and each review also records what happened next (`action_taken`): nothing, held, moved to canary, advanced, or refused, with the reason.

### Where you see it

- **The review itself** is always in the Mitigations console, whether or not Cases is installed. Open a card on the **Pipeline** tab and read the **AI review** block: when it ran, which agent, the summary, each culprit with its class and reason, and what it did ("Held for you", "The AI moved it to canary", "The AI wanted to move it on, but this organization only lets it write its findings down"). A host's side panel shows the part of the review that covers that host. A card carries a small marker when its latest review held it or moved it. A review that did not finish reads "The AI review did not finish. Next try: ...", and one that failed three times in a row says so and tells you to check the agent's setup.
- **Needs you.** A card held by an AI review appears in the **Needs you** strip with the button **Look at the hosts**. A mitigation the AI moved to canary shows **Continue the promotion**.
- **Cases**: when the Cases extension is installed, see below.

### Cases

Cases is optional. When it is installed, the review adds a note to the case of each host it covers, with the summary and each culprit's class. Notes go out from the extension's regular pass, so they can follow the review by a few minutes, and a note may in rare cases be written twice. When Cases is not installed nothing fails and no note is written. The review is still in the console. The review records whether its notes were written (`case_notes`: `pending`, `done`, `not_subscribed` or `failed`).

### Stuck removals

A mitigation leaves a host by itself when the host is patched and the vulnerability finding closes: see `remove_when_patched` in [Mitigations](../mitigations.md). Sometimes a host looks patched and still keeps the mitigation. The review lists those hosts, with why each is waiting:

| Waiting for | Meaning |
| --- | --- |
| `no_inventory` | There is no package scan of the host on record, so the engine cannot be sure it is patched. |
| `not_rescanned` | The host was patched but has not been scanned since the mitigation was applied. |
| `reboot_pending` | The patch needs a restart first. |
| `record_keeps` | The record says to keep the mitigation after the patch (`remove_when_patched: false`). |
| `not_seen_exposed` | The host was proposed without exposure data, in an organization [without Vulnerability Reporting](../mitigations.md#without-vulnerability-reporting) at the time. A scan that finds nothing does not prove it was patched, so the mitigation stays until a finding for it closes on the host, it expires, or someone removes it. |

The console shows them under **Still mitigated although patched**. This is information for a person. **The AI never removes a mitigation**: removal stays the `remove_when_patched` rule, which needs positive evidence that the host is patched.

## When the review does not finish

A review session can end without reporting, for the same reasons a [drafting session](ai-drafting.md#when-the-ai-does-not-finish) can. A review is never left `requested` for good:

- **A deadline.** A review request records when its answer is due: the agent's session time limit (`ttl_seconds` on its `ai_agent` record, one hour when not set) plus 30 minutes, never later than 24 hours after the request.
- **No answer is a result.** A review still waiting at its deadline becomes `no_result`. It decides nothing: no hold is put and none is released. The engine emits `mitigation.reviewed` with `outcome: no_result`, `reason: no_report` and `by: engine`, and the console shows "The AI review did not finish" with the next try. The engine records this even with the review switched off, so what was asked is always accounted for. A late report for that review is still accepted and decides as any other report (unless a newer report already decided), and its event carries `replaces: no_result`.
- **A retry within a day.** The proposal is queued for another review 24 hours later, or at once when something new shows up on the monitor run in between. `min_interval` and `daily_reviews` apply as to any review, and nothing is queued while the review is off.
- **Three in a row is stuck.** After three `no_result` reviews of the same proposal in a row, the engine stops asking it automatically. A new trigger still asks. The review shows `stuck: true`, the Pipeline tab warns that the AI review of hits did not finish, and the agent's setup check names the likely cause: see [Check the agent's setup](ai-drafting.md#check-the-agents-setup). A report that arrives resets the count.

## How far the AI may move a mitigation

`ai.review.may_advance` is one setting for the whole organization:

| Value | The AI may | A person |
| --- | --- | --- |
| `none` (default) | Only document. Any promote call it makes is refused. | Decides every step. |
| `canary` | Start the promotion of a monitoring mitigation. The promotion stops after its canaries. | Continues it with **Continue the promotion**, once they are happy with how the canaries did. |
| `enforce` | Run the whole promotion, through the canary stage and on to rolling out and enforced. It can also continue a canary-only promotion it started earlier. | Can step in at any time. |

Whatever the value, these hold:

- **It never skips the canary.** A promote call that names hosts and so skips the gate is refused. Everything goes through the same canary rule as a person's promotion.
- **It acts with its own permissions.** The AI moves a mitigation by calling `promote` as its own identity, the `ai_agent` record's API key, and needs `mitigation.approve` like any caller. An agent without it cannot promote, whatever `may_advance` says. The agent that the web app installs for drafting holds no approve permission, so by default it can document but not promote. If you want an agent that can advance, give its key `mitigation.approve` yourself. See [Permissions of the drafting agent](ai-drafting.md#permissions-of-the-drafting-agent).
- **It never joins a promotion someone else started.** If a person or `monitor.auto_promote` already has a promotion running, the agent's call is refused (`ai_may_not_advance`): it never sends hosts through a gate it did not open. The hosts it moves are marked `promoted_by: ai_agent:<name>`.
- **`may_advance` limits the agent even when `enabled` is off.** It governs every promote call from your agent. If you turn the review off but leave `may_advance` at `canary`, the agent is still allowed to start a promotion, and the console says so.
- **A refusal is recorded.** The reason is `ai_may_not_advance`, `ai_skips_canary`, `ai_review_held` or `ai_review_blocked`, and shows on the review as `refused:<reason>`. The console words it as "The AI wanted to move it on, but ...".

None of this limits a person. A person's promote call is checked only against their own permissions.

### Holds: when a review stops everything

A review can put a hold on a monitor run. There are three kinds:

| Hold | Put by | Effect |
| --- | --- | --- |
| `ai_review` | A review whose recommendation is `hold`. | The card goes to **Held**, with the next step **Look at the hosts**. |
| `ai_block` | A review where any culprit is classed `exploit_attempt` or `unclear`. | The same effect as `ai_review`. |
| `canary_only` | The agent's promotion under `may_advance: canary`. | The promotion stops after its canaries. Only what is past the canary stage waits. |

**While a monitor run has an `ai_review` or `ai_block` hold, nothing advances on it by any path**: not the agent, not `monitor.auto_promote`, not a promotion that is already running (it sends nothing more), not a retry. Only a person's promote call releases the holds. A newer review that finds nothing worrying releases `ai_review` and `ai_block` too, but only if it is newer than the review that put them: a late report from an older review changes nothing. Holds end with the run.

### When a person overrides it

A person releases the holds by promoting the mitigation (the **Promote** button in the web app, or the `promote` request). That call releases every hold of the run, and a `canary_only` release lets the rest of the promotion go. The reviews that put the holds record who cleared them. The answer says which holds it released: `released_holds` lists `ai_block`, `ai_review` and/or `canary_only`, sorted, and is empty when there was nothing to release.

**A promote confirms the holds the person saw.** A person's promote can send `expect_holds`, a list of up to 10 entries `{kind, review_id, proposal_id?}`: the holds they confirmed, as `status` shows them. Each entry holds `kind` (required), and `review_id` and `proposal_id` as strings when present; a `proposal_id` must be the proposal's. The web app sends it with every promote. The engine compares them, as sets of (`kind`, `review_id`), in the same transaction that releases the holds. If the holds changed in between (a review landed, or a newer one released a hold), the call is refused **`holds_changed`**, its message names the holds as they are now, and nothing is released, taken over or promoted. The web app then re-reads the holds and asks the person again, telling them what changed. Leave `expect_holds` out, or send `null`, for no comparison, and `[]` confirms there is no hold. It guards the caller's own view; it is not an authorization: a caller with `mitigation.approve` may promote without it. The agent's own call is never compared, because it releases nothing. An unknown or misspelt field in the `promote` request is refused, not ignored.

**A person takes over from the AI.** A person's promote call takes over a promotion the agent has running when it releases the holds. The proposal then keeps `promotion_taken_over_at`, the time the agent's gate stopped being the agent's, and the web app shows "Taken over from the AI". It does not move on a later call. The next gate's opening clears it. `promoted_by` names whoever promoted last, not necessarily who took over. If a gate of the agent opens after the person's call released the holds and before the call set its hosts up, the call is not joined to it and is refused **`promotion_waits`**; the next call takes it over, and the web app asks again.

Each promote call that chooses a host is one attempt with an id: the answer carries `attempt_id`, each host row it chose carries it as `promotion_attempt`, and `mitigation.promoted` carries it as `attempt_id`, so a console can tell the hosts of this attempt from an earlier one's. The answer also has `incomplete` when the attempt was recorded but the call's own pass of the gate failed on a read. That is not an error: the promotion's state says where the gate stands, and the engine's regular pass carries on from there.

## Events

Both events are about the monitor run, not a host (no `sid`) and are never filed as a case.

| Event | When | Fields besides the envelope |
| --- | --- | --- |
| `mitigation.review_requested` | A review starts. | `review_id`, `agent`, `may_advance`, `reasons`, `review_hosts` (the hosts with hits it covers, most hits first, at most 50) and `stuck_candidates`. |
| `mitigation.reviewed` | The agent reported, or the review did not finish. | `review_id`, `outcome` (`reported`, or `no_result` when the engine recorded that no report came), `recommendation`, `summary`, `culprits`, `stuck_hosts`, `action_taken`, `blocks_ai_advance`, and `by: ai_agent:<name>` (`by: engine` for `no_result`). `no_result` also carries `reason: no_report`, `attempts` and, below three in a row, `next_attempt_at`, and has an empty `recommendation` and `action_taken: none`. A late report that replaces it carries `replaces: no_result`. |

When the AI moves a mitigation, `mitigation.promoted` carries `by: ai_agent:<name>`, and so do the `mitigation.wave_started` events of the promotion the agent opened. After a person releases a `canary_only` hold, the rest wave is the person's and names no agent. The engine installs the rule `ext-mitigation-ai-review` while `ai.agent` is set and `ai.review.enabled` is `true`, and removes it otherwise. It is its own rule: [AI drafting](ai-drafting.md#the-trigger-rule) keeps a separate one, and each is installed and removed by its own switch. See [Events](events.md).

## From the API

| Item | Details |
| --- | --- |
| `ai.review` | In the configuration and, with `used_today`, in `status` under `ai.review`. |
| `pipeline` card | `ai_review` (the latest review of the mitigation, `null` when none) and `held_reason: "ai_review"` while an `ai_review` hold is active. The card's stage is then `held`. Next steps `review_ai_hold` and `continue_promotion`. `canary.proposal_id` names the proposal whose canaries the card shows. |
| `status` with `proposal_id` | `ai_review` (latest) and `ai_reviews` (every kept review, up to 13, newest first). A new review keeps the newest 10 of its proposal and also every review a standing hold names (at most one per hold kind), so a hold's review stays readable. |
| `status` host rows | `ai_review`, narrowed to that host, when the latest review covers it, and `promotion_attempt`, the id of the promote attempt that chose the row. |
| `status` proposal | `promotion_taken_over_at`, when a person took over the agent's running promotion. |
| `status` under `ai.review` | Also `unfinished_in_a_row` (reviews that ended `no_result` since the last report) and `stuck` (true at three or more). |
| `ai_review` fields | `state` also takes `no_result`. While requested it has `result_deadline`; after that `attempts`, `stuck` and `next_attempt_at` (absent when stuck). |
| `review_outcome` | Used by the agent. Needs `mitigation.get`, and only an AI session of the configured `ai.agent` may call it. |
| `promote` | Takes `expect_holds` (see [above](#when-a-person-overrides-it)); refused `holds_changed` or `promotion_waits`. The answer carries `released_holds`: `ai_block`, `ai_review` and/or `canary_only`, `attempt_id` (absent when the call chose nothing) and `incomplete`. |

An `ai_review` holds: `review_id`, `state` (`requested`, `reported` or `no_result`), `requested_at`, `at`, `agent`, `summary`, `recommendation`, `culprits`, `stuck_hosts`, `reasons`, `action_taken` and `blocks_ai_advance`.

## Limits

- The review reads the hits the sensor reported. It cannot see what a monitor window missed: a host that is not fully observed still proves less.
- A review is advice from an AI model. Read what it found before you rely on it, and keep `may_advance` at `none` until you trust how your agent reviews.
- Events are delivered at least once. The review's idempotent key makes a redelivered `mitigation.review_requested` start no second session.
