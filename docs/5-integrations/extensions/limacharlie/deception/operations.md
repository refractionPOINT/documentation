# Deception: Operations

## The daily run

Once a day per organization, and on every configuration update, the extension repairs its rules and entries so a deleted rule or a missing adapter heals without anyone asking. The daily run also:

- verifies decoys and drops sensors that no longer exist,
- retires the decoys of a template that no enabled policy selects any more, for example because you removed the policy or the template. It also retires the decoys of a policy that is deleted, renamed or disabled, or that no longer selects their template, on every sensor that no other enabled policy selecting the same template targets. On the sensors another policy does target, it hands the decoys to that policy instead (see [When a policy is deleted or disabled](configuration.md#when-a-policy-is-deleted-or-disabled)). When any record of your configuration could not be read, nothing is retired or handed over, so a typo cannot remove decoys,
- retries placements that failed, and checks again the hosts where a template was skipped because its folder was missing (see [Failed decoys](decoys.md#failed-decoys)),
- continues the organization's [rollout](#rollouts), and starts a new round once a week to catch sensors that started matching a policy,
- applies your [declared tokens](drops.md#declare-tokens-in-the-configuration) again,
- puts back missing [template tags](decoys.md#per-host-watch-rules) and removes the ones no decoy accounts for,
- runs the [self-check](board.md#the-self-check) and recomputes coverage,
- reports the [covered-sensor numbers](#billing).

A failed step does not stop the others and is retried. Placing decoys on a large organization is not left to the daily run: a [rollout](#rollouts) reaches every targeted sensor, at about 1,000 sensors an hour.

Each step has a limit per day and continues the next day: up to 500 sensors with decoys checked, up to 50 decoys retired because their policy or template is gone, and failed placements retried on up to 10 sensors. On a large organization, use `verify`, `remove` or `deploy` when you do not want to wait.

## Rollouts

A **rollout round** visits every sensor your enabled policies target, once, and deploys to it: it puts on the missing template tags, collects the day's inventory and places the decoys that are missing. A round runs to its end on its own, so nobody needs to click **Deploy** again, whatever the size of the organization.

- **What starts a round**: a `deploy` (with or without a `policy`: the round covers every enabled policy), a change to your enabled policies or templates (a configuration push starts the first pass within seconds; if a round is already running, a new one goes on from where it stood and comes back around to the sensors before it, so every sensor is visited with the newest configuration), a change in what the organization sends (a newly subscribed extension or sign-in source), the organization's first deploy, and once a week the daily run's recheck.
- **Pace**: about 17 sensors a minute per organization, 8 at a time. 1,000 sensors take about an hour, and 20,000 about a day. Each organization's rollout runs on its own and never holds back another's.
- **Offline sensors** are not waited on, and they are not a problem: sensors come and go. They are counted `offline` and get their decoys as soon as they next connect, whatever `setup_on_new_sensors` says, without waiting for another round. The same goes for a sensor whose inventory got no answer within 30 minutes (it probably went offline before answering): its next connection starts it again. An offline host stays listed with when it was last seen; nothing is retired because a host has been away for a while.
- **Failures**: a sensor whose deploy fails is counted `failed` and retried when it next connects, or by the next round. Between rounds, the daily run retries a failed placement on its own (see [Failed decoys](decoys.md#failed-decoys)). No sensor can hold a round open.
- **What a round records.** For each sensor it visits, the round keeps what it did there (offline, blocked and why, inventory started, decoys planned, nothing could be placed, or the deploy failed), when, and when the platform last saw the sensor, for 30 days. Once a sensor's inventory answers, the record says what came of it (decoys planned, or blocked and why), not "inventory started". That is the **Last rollout visit** of the Hosts view and of `list_hosts`, which lists every targeted host, decoy or not (see [Host status](decoys.md#host-status)).
- **No round runs** while the organization is not subscribed, an uninstall is in progress, or the configuration record is disabled, unreadable or invalid. An uninstall that starts during a round stops it.

Progress is in `rollout_status` (`deploy.rollout`, cheap enough to poll), in `plan` (`plan.deploy.rollout`), in the answer of `deploy` (`ops.rollout`, with `ops.more` true while the round runs) and on the [Deception board](board.md#the-deception-board):

| Field | Meaning |
| --- | --- |
| `state` | `running` or `done`. |
| `trigger` | What started the round: `deploy`, `config`, `sources`, `first` or `recheck`. |
| `done`, `total`, `remaining` | Sensors handled so far, sensors targeted, and the difference. When the platform could not resolve the targets, the round walks the sensor list instead: `total` is then what it has seen (`total_exact` false) and `remaining` is `-1` (unknown). |
| `started`, `offline`, `skipped`, `failed` | What happened to the sensors handled: work started, offline, nothing to do, failed. They need not add up to `done` when targeting changes mid-round. |
| `restricted` | Sensors the extension may not access because of their `acl:` tags. They are not failures, and are in none of the counts above. The next round checks them again. |
| `round_started`, `passes`, `last_pass`, `finished` | When the round began, how many passes it took, the latest pass, and when it finished. |
| `next_pass_by` | When the next pass is expected. |

A sensor that starts matching after the round passed its position waits for the next round, or gets its decoys when it next connects.

## Permissions

### For you

| To | You need |
| --- | --- |
| Send requests (`plan`, `deploy`, `uninstall` and the rest) | `ext.request` |
| Read or write the extension's configuration record | `ext.conf.get`, `ext.conf.set` |
| Subscribe to the extension from the web app | `billing.ctrl` and `user.ctrl` |
| Place, verify, rotate, remove or test decoys from the web app | `ext.request` and `sensor.task`, with the configuration record enabled |
| Start an uninstall from the web app | `ext.request` and `sensor.task`, with the configuration record enabled. From the CLI or API, `uninstall` works even when the record is disabled. |
| Read hits, test runs, readers and the uninstall status | `ext.request` |
| Create, edit, rotate, delete or test tokens | `ext.request` |
| Place decoys on one host now (**Place on this host now**) | `ext.request` and `sensor.task` |
| See an organization on the [Deception board](board.md#the-deception-board) | `ext.request` in that organization |
| Re-key the extension's subscription (`limacharlie extension rekey`) | `billing.ctrl` and `user.ctrl` |

### For the extension

The extension acts in your organization through an API key that needs these 20 permissions. It uses them only for what this page describes.

| Permission | Why |
| --- | --- |
| `sensor.list`, `sensor.get` | List sensors and their liveness, read one sensor and its tags. |
| `sensor.task` | Task sensors: place, verify and remove decoy files with the sensor's [file placement commands](../../../../8-reference/endpoint-commands.md#file-placement-commands-file_place-file_verify-file_remove), and read the sensor's inventory. The extension never isolates a sensor, and it needs no payload permission. |
| `sensor.tag` | Add and remove the [template tags](decoys.md#per-host-watch-rules) (`deception-t-*`). |
| `dr.list.service`, `dr.set.service`, `dr.del.service` | Its own rules in `dr-service`. |
| `dr.list`, `dr.set`, `dr.del` | The default detection rules in `dr-general`. |
| `ikey.list`, `ikey.set`, `ikey.del` | The installation key of its webhook adapter. |
| `cloudsensor.get`, `cloudsensor.set`, `cloudsensor.del` | The adapter's record, and listing your connected cloud sources. |
| `externaladapter.get` | Listing your external adapters, the other half of the connected-sources view. Without it `coverage` fails. |
| `ext.conf.get`, `ext.conf.set` | Add and remove its own `ext-deception-` entries in the `ext-exfil` and `ext-integrity` configurations. This also lets it read your extension subscriptions. |
| `lookup.get` | Read the [Lookups](configuration.md#share-one-list-across-organizations-lookups) your reader allowlists reference. |

The platform copies these permissions into an organization's key when it subscribes. A subscription made before the extension asked for `lookup.get` keeps its old key, so its referenced Lookups read as `unreadable` and approve nothing until you re-key it once: `limacharlie extension rekey --name ext-deception --oid "$OID"`.

In other extensions' configurations it changes only entries whose name starts with `ext-deception-`, and refuses any other change. It never writes its own `ext-deception` configuration record (that is yours), and never subscribes your organization to another extension.

## What the extension writes in your organization

| Where | What |
| --- | --- |
| `dr-service` | The extension's own rules, named `ext-deception-*`. They forward the events that may be decoy hits to the extension and run its scheduled work. Do not edit them: the extension reinstalls one that goes missing. |
| `dr-general` | The `deception-*` [default detection rules](detections.md#default-detection-rules). Yours once installed. |
| `ext-exfil` | Watch rules, one per file-name pattern of each template, filtered by the template's tag, so they reach only the sensors holding a decoy of it. See [Per-host watch rules](decoys.md#per-host-watch-rules) and the [watch-rule budget](decoys.md#watch-rule-budget). |
| `ext-integrity` | One FIM rule per template, on the generated file name (never per-host paths), filtered the same way. |
| Sensors | The decoy files, the folders it made for templates with a generated folder name (removed again with the last decoy in them), and one `deception-t-*` tag per template the sensor holds a decoy of. Uninstalling the sensor from a host does not remove the decoy files or those folders: remove a host's decoys while its sensor is still running. |
| Adapters | One webhook adapter, `ext-deception`, with its installation key. |

These rules contain no secret, token or per-host value. They do carry the generated file and folder names your templates use, because the rules watch for them. Those names are the same on every host of the organization.

## Uninstalling before you unsubscribe

Unsubscribing is best-effort cleanup only. The platform deletes the subscription, and every credential the extension holds for your organization, right after the unsubscribe event, whether or not each cleanup step worked, and never retries. Sensors that are offline cannot be reached inside that event. **Run `uninstall` first**, and run it again until `safe_to_unsubscribe` is true, then unsubscribe. Once every decoy is removed, the last check of their paths runs at the first `uninstall` call made at least 30 minutes after the last command to a host (the daily run also does it), so one call is not enough. If the answer has `state: done` and `safe_to_unsubscribe` is still false, some decoys could not be proven removed, for example on hosts that stayed offline. Run `uninstall` with `force: true` (`--force` in the CLI) to accept that their files stay, then unsubscribe.

```bash
limacharlie deception uninstall --confirm --oid "$OID"
```

1. **The first call starts it.** From that moment nothing new is placed or reinstalled: `deploy`, `rotate` and `test_fire` are refused with a clear message, a new sensor's first connection places nothing, and configuration updates and the daily run do not reconcile. Detection keeps working for decoys still in place.
2. **Every decoy is removed**, with the same hash check as `remove`, and so is every folder the extension made for a decoy, once nothing else is in it. Online sensors get the removal immediately. Offline sensors get a queued removal that runs when they connect.
3. **When every decoy is proven removed, or 24 hours after the uninstall started**, it deletes its own rules, the unmodified shipped detection rules, its entries in other extensions' configurations, the template tags (`deception-t-*`) and the adapter. The 24 hours are a limit, not a wait: an uninstall with no offline host finishes much sooner. When the limit passes, the next `uninstall` call or the daily run finishes the work, and lists the decoys it could not prove removed, for example on hosts that stayed offline, in `paths.left_behind`. Their files can stay on those hosts and raise no alert any more. To give offline hosts more time, disable the policies that target them, then remove their decoys with `remove`, and start the uninstall once those hosts have reconnected. While a policy stays enabled, the next rollout round places decoys again. Template tags left once the rules are gone are inert, never hold the uninstall back, and are listed in `tags_left` with the command that removes them in bulk, for example:

    ```bash
    limacharlie tag mass-remove --selector '`deception-t-0123456789abcdef` in tags' --tag deception-t-0123456789abcdef --oid "$OID"
    ```

    A step that fails is retried. Entries the platform refuses to remove, because your organization left that extension, are named in `leftovers`. They hold the uninstall unless you use `force`.
4. **Call it again at any time.** It moves the work along and returns the status. To only look, send `uninstall_status`: it changes nothing, and answers `not_started` when there is no uninstall. The web app shows the same status under **Uninstall Deception** and a banner while one is running.

The status:

| Field | Meaning |
| --- | --- |
| `state` | `removing_decoys`, `removing_rules`, `done` or `cancelled`. `engine_unavailable` means this deployment cannot remove decoys and nothing was uninstalled: run uninstall with `force=true` to remove only the rules, entries and adapter. |
| `safe_to_unsubscribe` | True when the uninstall is `done` and no live decoy or leftover entry is on record, or when you finished it with `force: true`. It can be false with `state: done`: the 24 hours ended with decoys still on offline hosts. Run `uninstall` with `force: true` to accept that those files stay, then unsubscribe. Read this field, not the message text. |
| `paths` | Where the decoys' paths stand: the counts `clean`, `left_in_place` (the file there is not the decoy), `pending`, `observing` and `sensor_deleted`, the paths still being worked on (`working`), the paths given up on after 24 hours or by a forced finish (`left_behind`, each with `sid`, `path` and `reason`), the `folders` that stay, and `budget_ends`. Lists hold at most 200 entries. `more` marks a cut list, and `capped` counts that do not cover every path yet. |
| `started_at`, `finished_at` | When the uninstall started and finished. |
| `decoys` | Counts: `at_start`, `removed`, `in_progress` (online, removal sent), `pending_offline` (queued), `failed`, `sensor_gone`, with sensor ids. Lists are bounded. `more` marks a cut list, `counts_capped` a scan that hit its per-call bound. |
| `rules_kept` | Detection rules you edited, left in place. |
| `leftovers` | Entries in other extensions' configurations the platform would not let it remove. |
| `tags_left` | Template tags still on some sensors once it finished. Inert; remove them in bulk with the command the message names. |
| `issues` | Steps that failed this call, retried by the next call and the daily run. |

Parameters:

- `force: true` finishes the uninstall although decoys remain on offline or unconfirmed sensors. Rules, entries and the adapter are removed, but the decoy files stay on those hosts. Once unsubscribed they raise no alert, and the files remain until someone removes them. A forced finish keeps naming `leftovers`.
- `cancel: true` abandons the uninstall. It puts back the extension's rules, the adapter and the entries, and a later `deploy` places the decoys again. It is refused while the final cleanup is running.

**Tokens are not removed.** They are on no sensor: the uninstall removes the rules and the adapter, so they go silent, but each one stays wherever you put it (a wiki page, a ticket, a file share) until you take it out there. See [Tokens](drops.md#uninstall-and-billing).

If you unsubscribe without uninstalling, the same cleanup runs inside the unsubscribe event as a fallback, with the limits above: offline sensors keep their decoys (inert), and a failed step is not retried. The extension's stored data for your organization (the decoy registry and hit records) is deleted once cleanup completes, or after 30 days at the latest.

## Billing

Deception costs [[price:deception]] per endpoint per month, billed on the organization's sensor quota once subscribed. That is the standard list price; the [Pricing API](../../../../7-administration/billing/pricing-api.md) returns the price that applies to you as the `deception` product. The number of hosts that hold decoys does not change the price, and [tokens](drops.md) are included.

The extension also reports how much of your fleet is covered, so you can compare it with what you pay for.

A **covered sensor** is a sensor with at least one verified decoy that has a working alert path. A host whose decoys are all broken or retired is not covered. A path whose latest test produced no detection (shown as not proven in `coverage`, and as a warning on the host in `list_hosts`) does not count toward covering a host either. That is the only count a template's test changes: it never changes a status or the verdict (see [The self-check](board.md#the-self-check)).

Once a day the extension reports two numbers for the last completed UTC day, counted once per organization and day:

| Metric | Meaning |
| --- | --- |
| `covered_sensors` | The day's high-water mark: the most sensors covered at the same time. |
| `covered_sensors_distinct` | Distinct sensors covered at any point that day. For autoscaled fleets the two differ a lot: a 200-node pool replaced four times a day has a peak of 200 and 800 distinct nodes. |

They are recorded as `ext-deception:covered_sensors` and `ext-deception:covered_sensors_distinct` (in the usage API, with the `extension_` prefix). A day with nothing covered reports zero. `coverage` returns the same numbers.

The same daily report carries `active_drops` (`ext-deception:active_drops`), the number of active tokens, test tokens excluded.

## Upgrading

A new release of the extension takes effect for every subscribed organization at once. What it never does on its own:

- **It never replaces a detection rule it installed earlier.** Rules in `dr-general` are yours once installed. A shipped rule that is missing (for example a new one) is installed automatically, but an existing one stays as it is, whether you edited it or it is simply the older shipped version. `plan` lists each shipped rule as `missing`, `current` or `modified` (its content differs; enabling, tags and expiry are not compared), with the current shipped copy, and `coverage` reads an older or edited rule as `unverified (rule edited: <rule>)`. Review the difference, then apply the shipped version when you choose. Applying a rule also enables it, so do not name a rule you keep switched off on purpose (and do not send `apply_all_pack`):

    ```bash
    limacharlie deception deploy --apply-pack deception-alert --apply-pack deception-alert-observe \
      --apply-pack deception-alert-sanctioned-agent --oid "$OID"
    ```

    Some behavior depends on the current rules. Observe mode, for example, needs the current `deception-alert`, `deception-alert-observe` and `deception-alert-sanctioned-agent`, which leave observe-mode hits out: with older copies, an observe-mode read alerts at priority 10, and `plan` warns about it while a policy observes.
- **It never rewrites your configuration record.** A field a new release adds is off until you set it.
- **It never re-keys a subscription.** A new permission the extension asks for (such as `lookup.get`) reaches an existing organization only when you run `limacharlie extension rekey`.

What it does on its own: it rewrites its own rules in `dr-service` and its entries in other extensions' configurations at the next `deploy`, configuration update or daily run, and decoys keep their contents (a decoy is never rewritten; `rotate` replaces one).
