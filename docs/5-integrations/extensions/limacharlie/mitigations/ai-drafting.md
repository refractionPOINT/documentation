# AI drafting

Some known-exploited CVEs have exposed hosts in your organization and no [Mitigations](../mitigations.md) record that covers them. AI drafting asks an AI agent that you choose to write a draft record for such a CVE. A person reviews the draft and decides whether to activate it.

AI drafting is off by default. It runs only when you name an agent (`ai.agent`) **and** turn drafting on (`ai.drafting.enabled: true`). The agent runs on the AI provider and credential that you pick. Nothing falls back to anyone's connected provider.

`ai.agent` only names the organization's AI agent. Naming it turns nothing on. Drafting and [AI review](ai-review.md) of monitor hits are two independent features that share that one agent: drafting runs only with `ai.drafting.enabled: true`, the review only with `ai.review.enabled: true`, and either can be on without the other.

## What it does

1. The engine finds a known-exploited CVE with exposed hosts that no record lists, active or draft. It opens a coverage **episode** for the CVE and emits `mitigation.uncovered_exposure`. This happens whether or not drafting is on, so you can automate on it yourself. It needs auto-propose on or drafting on: with both off, newly exposed hosts are not tracked and no episode opens.
2. If drafting is on (and an agent is named), the CVE joins a queue. With drafting off no CVE is queued. The engine sends queued CVEs to the agent, highest priority first, up to your daily allowance, by emitting `mitigation.draft_requested`.
3. A rule that the engine installs in your organization answers that event by starting an AI session for your agent. The session gets the CVE's public facts.
4. The agent reads the vendor advisory and the CISA Known Exploited Vulnerabilities entry, writes one draft record, checks it with the record validator, and reports an outcome.
5. The engine emits `mitigation.draft_outcome`. If the session ends without reporting, the engine records that itself as the outcome `no_result` once the session's time is up, and tries again (see [When the AI does not finish](#when-the-ai-does-not-finish)). When a record listing the CVE appears, in any status, the episode ends and the engine emits `mitigation.covered`.

A draft does nothing by itself. It is not proposed and it is not applied. A person (or a key you have allowed) activates it. With auto-propose on, activating a record then proposes it for every host already exposed, and your [mode](../mitigations.md#modes) decides the rest.

The agent the web app installs cannot propose, approve, remove or task a sensor, because its key holds none of those permissions. An agent of your own can do whatever its key allows.

## Configuration

```yaml
ai:
  agent: mitigation-drafter   # the name of one of your ai_agent records; empty means no AI. Naming it turns nothing on.
  drafting:
    enabled: true             # default false; drafting runs only with this on and an agent named
  capability: draft           # draft | draft_and_activate (drafting only)
  daily_drafts: 10            # drafting requests per UTC day, 1 to 200 (drafting only)
```

| Key | Default | Meaning |
| --- | --- | --- |
| `agent` | empty | The `ai_agent` record the organization's AI features use, for drafting and for [AI review](ai-review.md). Empty means no AI. Up to 256 bytes of printable characters, with plain spaces allowed. Naming an agent does not turn drafting or the review on. |
| `drafting.enabled` | `false` | Draft records for uncovered CVEs with the agent. Turning it on without `agent` is refused when you save. While it is `false`, nothing is queued or requested, `request_draft` is refused `drafting_off`, `activate_own_draft` is refused `forbidden`, and the trigger rule is removed. |
| `capability` | `draft` | `draft`: the agent writes drafts only. `draft_and_activate`: it may also ask the engine to activate the draft it reported. This needs `auto_propose.enabled`. Applies to drafting only: with drafting off it is kept and does nothing. |
| `daily_drafts` | `10` | How many drafting requests the engine sends per UTC day. Each request starts one AI session, billed by the provider you chose. Applies to drafting only: with drafting off it is kept and does nothing. |

The engine fills `drafting.enabled` when you save, so the configuration you read back, `status` under `config.ai.drafting.enabled`, and `status` under `ai.drafting.enabled` say what runs: the last is `true` only while an agent is named and drafting is on. A configuration saved before drafting had its own switch still parses; its `capability` and `daily_drafts` are kept, and drafting stays off until you set `drafting.enabled: true`.

The engine does not check, when you save, that the agent exists, because Git Sync may write the configuration before the agent. If the agent is missing, disabled or has no credentials, no session starts and the platform reports an error for the `ext-mitigation-ai-draft` rule. The web app shows "Agent not found" for a missing record and the rule error for the rest. It also checks the agent's setup for you, before and after you turn drafting on: see [Check the agent's setup](#check-the-agents-setup).

### Install the agent from the web app

On the Mitigations page, the **AI drafting** card offers **Install the LimaCharlie drafting agent**, or **Use one of my agents**.

**Use one of my agents** names an agent you already have and asks whether to start drafting with it (on by default); it does not turn drafting on by itself otherwise. The install dialog asks for:

- the **AI provider**, which has no default;
- the **model**, filled in with a default for the provider you choose, which you can change;
- the **provider API key**, as an existing organization secret or a new one, which is never shown again;
- what the agent may do, **Write drafts only** or **Write drafts and activate them**;
- the agent's record name, `mitigation-drafter` by default.

It then creates, in order: an organization API key holding only the permissions listed below, stored as the secret `<name>-lc-key`; the `ai_agent` record from a template you can read before you confirm; and the `ai` settings in the extension configuration, with `ai.drafting.enabled` set to `true`, since drafting is what the agent is installed for. If a step fails, what was already created stays listed with a **Remove** action.

You need `ai_agent.set`, `secret.set`, `apikey.ctrl`, `ext.conf.get` and `ext.conf.set`. The dialog names any you are missing before it creates anything.

The agent is an ordinary `ai_agent` record. You can open it in the agent editor, change its model or prompt, and replace the provider. The engine appends the task for the current capability to the agent's prompt on each run, so changing `capability` never requires editing the agent.

Turning drafting off (`ai.drafting.enabled: false`) stops drafting and removes the trigger rule. It leaves `ai.agent` and the [AI review](ai-review.md) as they are. **Stop using this agent** clears `ai.agent` and, in the same save, sets `ai.drafting.enabled` and `ai.review.enabled` to `false`, so it ends drafting and the review together. A configuration with a switch on and no agent is refused when saved, so write `agent: ""` by hand (Git Sync included) only with both switches `false`. The web app says what it will end before it runs. Either way the agent record, its API key and its secret are kept. Remove them yourself if you no longer need them.

### Use your own agent

Set `ai.agent` to any `ai_agent` record in the organization. The agent runs with the API key you gave it and keeps every permission that key holds. The `capability` setting limits it only if the key holds neither `mitigation.activate` nor `mitigation.set` together with `sensor.task`. For the agent to draft, its key needs the permissions in the next section.

## Permissions of the drafting agent

The agent's key holds exactly these permissions, whatever the capability:

| Permission | Why |
| --- | --- |
| `ai_agent.operate` | Every agent session checks it. |
| `ext.request` | The platform checks it on every extension request. |
| `ext.conf.get` | Included in the key the web app creates. No Mitigations request needs it, so you can leave it out of a key you create yourself. |
| `mitigation.get` | Read exposure, the catalog and its own drafts. |
| `mitigation.draft` | Write draft records, and nothing else in the `mitigation` hive. |

With `mitigation.draft` the key cannot create or change an active record, activate a draft, deactivate or delete an active record, or task a sensor. See [the draft and activate permissions](../mitigations.md#the-draft-and-activate-permissions).

The key does not change when you change `capability`. With `draft_and_activate`, the agent asks the engine to activate its draft, and the engine does it with its own credential after checking its own configuration at that moment. Switching the capability is one configuration save.

## Capabilities

### `draft` (default)

The agent writes a draft and reports it. Every draft waits for a person to activate it. Review the record, what it breaks and its references, then set it to `active` in the web app or the `mitigation` hive.

### `draft_and_activate`

After reporting `drafted`, the agent may call the engine's `activate_own_draft` request. The task text the engine gives the agent says to do so only when the breakage is `low` and the mitigation is the vendor's own published workaround. That is an instruction to the model, not a check the engine makes. What the engine does check, every time:

- drafting is on (`ai.drafting.enabled: true`), the capability is `draft_and_activate` and `ai.agent` is set;
- the request comes from an AI session of exactly that agent, which the platform signs and the agent cannot forge;
- the record is the draft that agent reported as `drafted` for a round the engine requested, and it is still the revision reported: every field except `status` is unchanged, including `enforcement` and `monitor_for`;
- the record is still an enabled draft, and was created and last written by the identity of the agent's session.

If all hold, the engine sets `status: active` and changes nothing else, in one write that checks all of this again. It claims the activation first, so one session activates at a time: a second caller gets `in_progress`, and a retry from the same session resumes. Whichever pass records the change emits, together, `mitigation.draft_outcome` with `outcome: activated` and `mitigation.record_activated` with `actor_kind: ai_agent` and the session. The proposals that auto-propose then makes carry `activated_by_kind: ai_agent` and `activated_by_ai`. They still pass through your mode: in `approve` mode someone approves them. The credit follows who wrote `active`: only a version the extension's own credential wrote is the agent's. If a person or another key activates the same draft at that moment, they are the actor of the change, the engine's claim goes back, and the call answers `changed`.

The engine refuses with `forbidden` (also while drafting is off), `not_own_draft`, `not_a_draft`, `changed` or `in_progress`. A draft a person wrote is never accepted as the agent's.

If you do not want an AI agent to put anything into production, leave the capability at `draft`. If you want it to activate drafts but still want a person in the loop, use `draft_and_activate` with mode `approve`.

## How the AI chooses a mitigation

The agent aims for the narrowest mitigation that closes the flaw, so the rest of the host's software keeps working, and it aims at the bug behind the CVE rather than at the whole program. The engine gives every agent this guidance with each request, so you do not need to edit your agent. The agent takes the first of these that works:

1. **The vendor's workaround**, as the vendor publishes it.
2. **Switch off only the vulnerable feature**, for example one configuration setting, registry value or preference, so the program keeps running.
3. **Block only the vulnerable versions**, for example by the SHA-256 of the vulnerable builds, so an updated build keeps running. The agent takes each hash from a source it read (the vendor, or your organization's own telemetry of the vulnerable program) and cites it in the record's references; it never guesses one, because a wrong hash blocks nothing.
4. **Restrict how the flaw is reached**: the parent process that triggers it, where its child's program file is (a [network path](exec-deny-by-location.md), for example), the directories it may write into ([`file_write_deny`](file-write-deny.md)), a web path, which clients may reach a port, one protocol feature. For a flaw that makes a program write where it should not, the agent prefers denying that program's writes into the directories the exploit needs over denying the program.
5. **Block the whole program or service**, only as a last resort, with breakage `high`.

The record's description starts with one sentence that names which of these it is and what keeps working. Read it before you activate a draft.

`validate` returns **warnings** for broad patterns that the record language could make narrower, for example a Windows program blocked by path alone with no hash and no parent process, a port denied to every client, or a service turned off when a catalog record switches off only the vulnerable feature for the same CVE. A warning never makes a record invalid. The agent either narrows the record or explains in the description why it cannot. The [AI check before approval](ai-precheck.md) also judges how narrow a record is, and says so when a narrower one is possible.

## The coverage check

Drafting starts from exposures, so it needs the [Vulnerability Reporting](../vulnerability-reporting.md) extension. With drafting on, the engine also checks coverage against the Vulnerability Reporting extension's per-CVE totals. It runs at the organization's daily slot, and at once when you turn drafting on, name another agent while it is on, or when a covering record is deleted or stops listing a CVE. It compares every known-exploited CVE that the organization's hosts have against a fresh listing of your records. It finds exposures no finding event brought, such as hosts exposed before you turned drafting on, and it ends the episode, silently, of a CVE that no host has any more. That second step happens only from totals that counted every host, and the coverage keeps its episode and round numbers. A due 30-day retry checks the totals first, so you never pay for a retry on a CVE that is gone from your organization. If that check fails because Vulnerability Reporting does not answer, the retries wait an hour. A CVE waiting for the daily allowance is still sent at the next pass.

An episode that this check opens takes the facts of the CVE's findings that still wait for their batch window (the KEV entry and the package names), and the KEV entry the totals carry: name, vendor, product, and the dates and ransomware use when Vulnerability Reporting sends them. An exposure only the totals know has no package names.

## The queue and the daily allowance

Each uncovered CVE waits in a queue. The engine takes queued CVEs in priority order, which is known ransomware use first and then the number of exposed hosts seen. It sends requests while the day's allowance (`daily_drafts`, per UTC day) lasts. The allowance is claimed in the same transaction that emits `mitigation.draft_requested`, so concurrent passes never send more requests than you allowed. The rest wait for the next UTC day.

A request that ended `no_mitigation` is sent again 30 days after it was sent, with the next `round`, if the CVE is still uncovered. This interval is fixed, and new hosts of the same episode never send it sooner. A new episode does. A request that did not finish (`failed` or `no_result`) is retried sooner: see [When the AI does not finish](#when-the-ai-does-not-finish). A draft that is waiting for a person is never retried: no further request is sent for that CVE while its draft is still a draft. A person who deletes or disables the AI's draft, or edits it so it no longer lists the CVE, **declines** it: the AI does not draft that CVE again on its own until the 30-day re-check (see [Declined](#declined)).

A request reaches the agent through the [trigger rule](#the-trigger-rule), and the platform loads a rule a few seconds after it is written. So the engine sends nothing until the rule matches the current config and was written at least 20 seconds ago. Right after you turn drafting on or change the agent, queued CVEs wait until then and go out with the next pass. A manual request made in that moment waits for the rule itself, up to 30 seconds, before it is sent. A request that still gets no outcome within 15 minutes is sent once more, with the same `round` and `reason: resent`, while the CVE is uncovered and the request is less than 23 hours old. It does not count against the allowance again. The resent event carries `deliver_before`, and an event that cannot be delivered by then is dropped, not delivered late. If the first request did start a session, the trigger rule's idempotent key (the CVE and the round) makes the platform start no second one.

Turning drafting on (or naming another agent while it is on) makes a coverage check run at once, so CVEs that are already uncovered are queued without waiting for a new finding. To draft for a specific CVE right now, use **Ask the agent to draft** on the CVE's row in the Exposure tab, or the `request_draft` request. A manual request goes first in the queue and counts against the same allowance. When the allowance is used up the answer has `rate_limited: true` and `retry_after_seconds`, and the CVE stays queued first. When the trigger rule is not ready and will not be within 30 seconds, the answer has `waiting_for_rule: true`, and the CVE stays queued first until the next pass sends it. It is refused when no agent is set (`no_agent`), when an agent is named but drafting is off (`drafting_off`), when a record already lists the CVE (`covered`), and when the last request is still inside its time to answer (`already_requested`, see [When the AI does not finish](#when-the-ai-does-not-finish)).

The AI drafting card shows `N of M drafting sessions used` for today, how many CVEs wait for tomorrow, the last 10 outcomes with links to the sessions and records (a draft a person removed since reads **Declined**, with who and when), and any error the platform reported for the trigger rule. The same data is in `status` under `ai`: `agent`, `drafting.enabled`, `capability`, `queue` (`waiting`, `used_today`, `limit`) and `recent_outcomes`. `exposure_summary` gives each CVE its draft state: `queued`, `requested` or `done`, with the time and outcome, and its [AI state](#what-the-ai-found-for-each-cve). The draft state also says whether a new request is allowed: `request_allowed` is `false` while a request has gone out and has no outcome yet and is still inside its time to answer, and `request_allowed_at` is then when it becomes `true` (the request's result deadline: see [When the AI does not finish](#when-the-ai-does-not-finish)). A CVE that is queued or has an outcome allows a request, and so does one with no draft state. This reflects the queue only: `no_agent`, `drafting_off` and `covered` still refuse a request whatever `request_allowed` says.

## What the AI found for each CVE

Every known-exploited CVE on your hosts is in exactly one AI state, and every screen uses the same word for it: the **AI analysis** column and filter on the Exposure tab, the **AI analysis** block on the CVE's page, the **AI drafting** tile on the Pipeline tab and the table of recent drafting sessions. The first line that fits decides, so a CVE a mitigation already lists is **Has a mitigation** whatever the AI did earlier. That state is about the records, not the hosts: the Exposure tab's **Coverage** column says how many hosts the mitigation protects so far, so a row can read **Has a mitigation** and "1 not covered" at once while the mitigation reaches its hosts.

The **?** beside the column's name lists each of the nine states with one sentence that says the same as the table below, and hovering a chip shows what the AI said for that CVE (its summary, or the sentence for the state), since when, and when it looks again.

| State (console word) | What it means | What to do |
| --- | --- | --- |
| **Has a mitigation** (`covered`) | An active record of yours, or a catalog record you have not installed yet, lists the CVE. | Nothing new. The mitigation is in the Pipeline; **Coverage** shows how many hosts it protects so far. |
| **Draft to review** (`needs_review`) | The AI drafted a record, or a record that lists the CVE is a draft or disabled. | Review the draft. It is in the **Needs you** list. |
| **No workaround: patch** (`patch_only`) | The AI looked and found no safe workaround. | Patch the exposed hosts. The AI looks again in 30 days. |
| **Retrying** (`retrying`) | The AI did not finish: its session ended without a result, or it reported a failure. | Nothing: it tries again by itself; the chip's tooltip says when. **Try now** on the CVE's page asks at once. |
| **Stuck** (`stuck`) | The AI did not finish three times in a row. | Check [the agent's setup](#check-the-agents-setup), then **Try now** on the CVE's page. |
| **In progress** (`in_progress`) | A request is out and the session is running. | Wait. |
| **Queued** (`queued`) | A queue row waits for a turn, or for the next UTC day because today's `daily_drafts` is used. | Nothing. The console shows when; **Ask now** on the CVE's page puts it first. |
| **Declined** (`declined`) | A person deleted or disabled the draft the AI wrote, or edited it so it no longer lists the CVE. | Nothing, if you meant it. The AI looks again at the 30-day re-check; **Ask now** on the CVE's page asks at once. |
| **Not analyzed** (`not_analyzed`) | AI drafting is off, or no agent is named, and no result is known; or drafting is on and the CVE has no queue row yet. | Turn on AI drafting if you want the AI to look. |

Each CVE's page has an **AI analysis** block with the state, when it began, the agent, a link to the AI session and the AI's own summary. **Draft to review** is the only state that waits for you; the others are information or a self-healing retry.

### No workaround: patch

**No workaround: patch** is a result, not a failure. The AI read the vendor advisory and the CISA entry and found no mitigation that is safe to apply: the vendor publishes none, or the only ones would break the software they protect. The CVE's page says "No workaround exists: patch" with the AI's reason (and the fixed version when the AI names it) and lists the exposed hosts, so the next step is to patch them: on the Exposure tab the row's main action is **See hosts to patch**, and **Write a mitigation** stays beside it as a quieter one. The AI checks again 30 days after it last looked, in case a vendor workaround appeared in the meantime.

If you disagree with the AI, or the vendor published something since, write the record yourself: a record of yours that lists the CVE makes it **Has a mitigation**.

### Declined

**Declined** says that a person did not want the AI's draft. The console shows "Declined by *who* on *date*" (and "a person" when the engine does not know who). It starts when the engine sees the record the AI reported being deleted, disabled (`enabled` turned off) or edited so that it no longer lists the CVE. A change the extension's own credential makes is never a decline.

- **The AI does not draft it again on its own.** A new episode of the CVE (for example after you deleted the draft and hosts are still exposed) does not queue a request, and neither does changing the agent. The AI looks again at the 30-day re-check, under the usual rules: the CVE is still exposed and uncovered, and the allowance holds. The console shows that date.
- **Ask now overrides it.** **Ask now** on the CVE's page (`request_draft`) is accepted at once, and the new round still remembers the earlier decline.
- **A disabled draft that was declined does not cover the CVE.** Other records still do, whatever their status.
- **It ends** when the declined record is enabled again and lists the CVE (re-enabled, edited back, or created again under the same name): it is a draft waiting for a person again.

The engine emits `mitigation.draft_declined` once per CVE declined: see [Events](events.md#coverage-and-ai-drafting).

### When the AI does not finish

A session can end without reporting: the agent's credentials were not delivered, the provider refused it, it ran out of time or budget. The engine accounts for it:

- **A deadline for the answer.** When a request goes out, the engine notes when the answer is due: the agent's session time limit (`ttl_seconds` on its `ai_agent` record, one hour when not set) plus 30 minutes, and never later than 24 hours after the request. Until then the CVE is **In progress** and a new request is refused with `already_requested`.
- **No answer is an outcome.** At the deadline the engine records the outcome `no_result` itself (`by: engine`, `reason: no_report`) and the CVE becomes **Retrying**. An agent that reports `failed` is treated the same way. A late `draft_outcome` for that round is still accepted and replaces `no_result`, so work that arrives late is not lost. The event says it replaced a `no_result`.
- **A retry after 24 hours.** An unfinished round is followed by a new round a day later, if the CVE is still on a host and still uncovered. The retry counts against `daily_drafts`, goes before every CVE queued by exposure, and is not sent while a draft waits for a person.
- **Three in a row is stuck.** After three consecutive unfinished rounds the CVE is **Stuck**: the fast retries stop and it goes back to the 30-day re-check. The console shows the stuck count as a warning on the Pipeline tab. **Try now** (`request_draft`, needs `mitigation.set`) asks again at once, and any result that finishes, a draft or **No workaround: patch**, resets the count.
- **Drafting off.** While drafting is off nothing is recorded or retried. It resumes when you turn drafting on.

An AI session that cannot get what it needs is the usual cause of a stuck CVE, which is why the console checks the agent's setup for you.

The same logic applies to the [AI review of hits](ai-review.md#when-the-review-does-not-finish).

## Check the agent's setup

An AI session needs two keys: the agent's LimaCharlie API key, so it can read your organization and report what it found, and the AI provider's key, so the session can start at all. The engine checks both whenever `ai.agent` is set, and the console shows the result in the AI agent card, in the organization's AI drafting settings (before and after you turn drafting on) and, when something is wrong, as a warning on the Pipeline tab.

| Check | `ok` | `missing` | `unknown` |
| --- | --- | --- | --- |
| Agent record | The `ai_agent` record exists. | There is no AI agent with that name. Both keys are then `missing`. | The engine could not read it. |
| LimaCharlie key | The record sets `lc_api_key_secret` (to a secret that exists, or a literal). | Not set, or naming a secret you do not have. "Its sessions cannot read this organization or report what they found." | The engine could not look. |
| AI provider key | Every secret the record names for its provider exists. | The record has none, or a secret it names does not exist. "Its sessions cannot start." | The engine could not look. |

The check reads the metadata of each secret, never its value. **Unknown** is never reported as a problem: it means the check was not allowed to look, for example because your account lacks `ai_agent.get` or `secret.get.mtd`, and the engine never guesses. While a CVE is **Stuck** or the AI review is stuck, the warning also says why the last session did not finish: it ended without reporting (`no_report`), or the agent reported that it failed (`agent_failed`).

Saving the configuration is never refused because of this check. A save of `ai.agent` with a missing key goes through with a warning, so Git Sync keeps working when the agent is created after the configuration.

## In the API

- `exposure_summary` gives each row an `ai` object: `state` (the states above), `attempts` (the unfinished rounds in a row), `last_outcome`, `summary` (the agent's words), `at` (when the state began), `agent`, `session` and `next_attempt_at`. A declined CVE also has `declined_by` (left out when the engine does not know who) and `declined_at`. Empty fields are left out. Request `ai_state` with one to nine distinct states to keep only those rows; an empty list, a repeat or an unknown state is `bad_request`. The filter ranks and pages like the rest of the list.
- `totals.ai_states` counts every known-exploited CVE of `totals.cves` by state, whatever filter you gave. Every state is present, 0 when none.
- `status` under `ai.queue` has the same counts as `ai_states`, plus `cves` and `exposed_hosts` (the exploited CVEs on hosts and the distinct hosts holding them) and `complete`. They are absent when the engine could not read the vulnerability data: never zero. `status` under `ai.agent_health` has `record`, `lc_key` and `provider_key` (`ok`, `missing` or `unknown`) and, while something is stuck, `last_unfinished_reason`. The Pipeline's org line (`pipeline`, `org.ai_states`) carries the same counts.
- `validate` of the extension's configuration answers with `warnings` and the `agent_health` when a check is `missing`. It is not an error.
- The events `mitigation.draft_outcome` and `mitigation.reviewed` carry the outcome, `attempts` and `next_attempt_at`: see [Events](events.md#coverage-and-ai-drafting).

## The trigger rule

While `ai.agent` is set and `ai.drafting.enabled` is `true`, the engine keeps a rule named `ext-mitigation-ai-draft` in your organization's service rules. It is listed with the extension's other rules. It matches `mitigation.draft_requested` events that name your agent, so a stale event for a previous agent starts nothing, and responds with `start ai agent` using your agent record, a session name that includes the CVE, and the CVE's facts as the session's data.

A configuration save rewrites the rule at once, and the engine's regular pass rewrites a stale one. Turning drafting off, clearing `ai.agent`, or unsubscribing, removes it. The rule that starts the [AI review](ai-review.md#events) is a separate rule, kept by its own switch.

The data the agent receives holds only public facts: the CVE, its KEV entry, EPSS and severity, the package names (at most 20), the platforms, and the number of hosts seen. It holds no hostnames, sensor IDs or addresses.

## What the agent can use

The agent works with the `limacharlie` CLI. Three extension requests help it write a valid record and report the result:

| Request | Needs | Returns |
| --- | --- | --- |
| `authoring_kit` | `mitigation.get` | The record's fields, each action type served on a platform with its arguments and limits, whether it can be monitored, up to three catalog records of each type as examples (a narrow one first), how to make each type narrow, the order to choose a mitigation in (`choosing`), the validator's problem codes and the stable reason codes. It is generated from the validator itself. |
| `validate` | `mitigation.get` | `{ok, hash, problems, warnings, request}` for a record you pass in. `warnings` lists broad patterns the record could narrow (`path`, `code`, `message`, `narrower`); they never change `ok`. It writes nothing. |
| `draft_outcome` | `mitigation.draft` or `mitigation.set` | Records the outcome of a round: `drafted` with `record_id`, `no_mitigation` or `failed`, with a summary of up to 2,000 characters. The engine itself records a fourth outcome, `no_result`, for a session that never reported. |

The template agent first reads the catalog and stops with `no_mitigation` if a catalog record already lists the CVE, because you can install catalog records from the web app. It writes one draft with `status: draft`, `references` to what it read, an honest `breakage`, `breaks`, `expires_after` of at most 90 days, and `remove_when_patched: true`. Its instructions tell it never to invent a mitigation: when the vendor publishes none and none is clearly safe, it reports `no_mitigation` and says why.

A `drafted` outcome is accepted only for a draft that lists the CVE and that the reporting credential wrote itself. A draft a person wrote for the same CVE is refused with `not_own_draft`.

## How you see AI work

Every record, proposal and decision shows who made it. Records written by an agent show "Drafted by AI" with the agent's name and a link to the AI session. The identity comes from the platform: LimaCharlie signs "this credential was minted for AI agent X, session Y" and carries it to the extension, so the agent cannot leave it off or claim another. It is never guessed from a key's name.

Events carry `actor_kind: ai_agent` and an `ai` object with the `agent` and `session`. See [Events](events.md#the-envelope).

## Limits

- Events are delivered at least once. The trigger rule's idempotent key makes a redelivered or resent `mitigation.draft_requested` start no second session for the same CVE round within a day. The daily allowance counts requests, not sessions.
- The agent can only draft a mitigation the record language can express. It reports `no_mitigation` otherwise.
