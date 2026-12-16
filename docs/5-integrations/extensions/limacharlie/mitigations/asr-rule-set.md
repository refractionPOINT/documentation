# Defender Attack Surface Reduction Rules

The `asr_rule_set` action sets named Microsoft Defender attack surface reduction (ASR) rules to **block** on a Windows host. Use it where Microsoft names an ASR rule as the mitigation for a flaw and Defender Antivirus is the active antivirus.

It works on Windows only. It is the one action that changes a Defender setting, and it only ever tightens: it never turns a rule off, weakens one, or switches any Defender protection off. It needs sensor version 5.6.0 or later. How a mitigation is proposed, approved and removed is on the [Mitigations](../mitigations.md) page.

## A record

```yaml
platforms: [windows]
action:
  type: asr_rule_set
  args:
    rules: [d4f940ab-401b-4efc-aadc-ad5f3c50688a]   # 1 to 8 distinct rule GUIDs
    allow_remote_access_loss: false                  # default false
```

A rule is one of the 19 rules of Microsoft's [attack surface reduction rules reference](https://learn.microsoft.com/en-us/defender-endpoint/attack-surface-reduction-rules-reference), by its lowercase GUID. Another GUID, a duplicate, or an object with an `action` is refused. A record sets each rule to block. There is no `off`, and no `warn`: `warn` needs a person at the screen to click through, two rules do not support it, and on Windows Server it acted as block. [Monitor mode](#monitor-mode-and-blocks) writes `audit`.

### Rules a record may not name

- `d1e49aac-8f56-4280-b9ba-993a6d77406c` (block process creations originating from PsExec and WMI commands) needs `allow_remote_access_loss: true`, because configuration managers, RMM tools and WMI remote administration use them. Without it, the record is refused (`remote_access_loss_not_allowed`), whatever its enforcement.
- `01443614-cd74-433a-b99e-2ecdc07bfc25` (block executable files unless they meet a prevalence, age or trusted-list criterion) and `c1db55ab-c21a-4637-bb3f-a12568109d35` (advanced protection against ransomware) are refused. Both judge a program by how new or rare it is, which a freshly released sensor or its updater is. They are general hardening, not CVE mitigations: set them through your own Defender management. The sensor adds no Defender exclusion for itself.

## When the sensor applies it

Each answer below writes nothing.

- **Defender must be the active antivirus.** Defender not installed, not running, in passive, EDR block or SxS passive mode, or with real-time protection off is `unsupported` with `defender_inactive`: ASR rules do not run there. The sensor asks again after 7 days. A host that later turns passive is shown as applied but not confirmed.
- **A policy that manages the rule is respected.** When Group Policy or an MDM policy sets the rule, the answer is `unsupported` with `defender_policy_managed`, naming the source. On a policy-managed host, Defender follows the policy after an unpredictable delay, so no read-back proves what it enforces, and the sensor does not fight a policy. (MDM policy is honored on Windows 11 and ignored on Windows Server.)
- **A rule that is already stricter is not changed.** When the rule's effective action is already stricter than the request's, the answer is `refused` with `enforcement_downgrade` ("Defender already blocks with this rule"). A rule a person set to `warn` is left alone by a monitor request, and taken to block by an enforce one.
- **Defender must take the setting.** When a rule does not read back as written, the sensor undoes the others and answers `unsupported` with `defender_setting_refused`. The detail names Tamper Protection when Defender reports it on. A rule held by another entry is refused (`target_exists`). At most 32 entries per sensor.

## How the sensor applies it

The sensor calls Defender's own management provider (the same one `Add-MpPreference` uses) for one rule at a time, after journaling the rule's prior local setting: absent, or its action number. It adds rules and never replaces the list, so your other rules are untouched. It then reads the setting back. Defender's local store refuses writes from administrators, so this provider is the only way, and no PowerShell is started. A policy key under `Policies\Microsoft\Windows Defender` stays closed to the `registry_set` action as well.

## How the sensor verifies it

Verification reads each rule's action back, checks Defender is active, checks that no policy sets the rule, and, in monitor mode, that the event subscription is live. There is no self-probe: an ASR rule judges an application's behavior (Office starting a child process), which the sensor must not stage on your host.

## Monitor mode and blocks

The action can run in [monitor mode](monitor.md). It then writes `audit` for each rule, which is Defender's own audit mode: the operation goes ahead and Defender logs it.

- A would-block is a Defender event 1122 for one of the rules. An enforced block is event 1121. The sensor reads them from the `Microsoft-Windows-Windows Defender/Operational` log with a bookmark it keeps, so it picks up where it left off.
- Defender de-duplicates repeated identical hits: several within a minute can write one event. The count is a lower bound, and "clean" means no event at all.
- If the log wrapped since the bookmark, the window is incomplete (`event_log_gap`).
- Promoting a monitor host to enforce changes the rule from `audit` to block in place.

A block or would-block is a [`mitigation.blocked` or `mitigation.would_block` event](events.md) with `kind: asr`, the `rule` and `rule_name`, the `action` (`block` or `audit`), the `image` Defender names, the `target_path` it acted on, the `user` and a count. No command line is reported. Repeated ones fold per rule and image.

## Drift and removal

Drift is read on every regular check, and also from Defender's configuration-changed event (5007), which reports every change. A rule whose setting no longer reads ours, or a policy that appears for the rule, is reported as drift. The sensor does not overwrite it.

Removal restores each rule's prior local setting: the rule is removed when there was none, and set back to its prior action otherwise. It then reads it back. The mitigation survives a reboot and is removed when the sensor is uninstalled. It is described under `HKLM\SOFTWARE\LimaCharlie\Mitigation\<id>`, with the manual undo:

```powershell
Remove-MpPreference -AttackSurfaceReductionRules_Ids <guid>
# or, when the rule had a prior action:
Add-MpPreference -AttackSurfaceReductionRules_Ids <guid> -AttackSurfaceReductionRules_Actions <prior>
```

## Limits

- The rules work only where Defender Antivirus is the active antivirus.
- A policy that manages a rule wins: the sensor refuses rather than fights it.
- ASR's own exclusions, which are yours, apply.
- The in-use check is `none`.
- Defender's own warning that a rule can block legitimate software holds here. Run a record in monitor mode first and read the window before you enforce.

## Related pages

- [Mitigations](../mitigations.md)
- [Monitor mode](monitor.md)
- [Events](events.md)
