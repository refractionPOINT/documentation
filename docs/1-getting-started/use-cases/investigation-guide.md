# Investigation Guide

This guide shows how to document an investigation in [Cases](../../5-integrations/extensions/limacharlie/cases.md), the LimaCharlie case management extension. It gives conventions for statuses, evidence, tags and notes, so that anyone on the team can pick up a case, and so that you can find and compare past cases.

The conventions are suggestions. Change the tag names and templates to fit your team, then keep them the same for everyone.

You need the [Cases extension](../../5-integrations/extensions/limacharlie/cases.md#enabling-the-extension), and the `investigation.get` and `investigation.set` permissions. Everything here can be done on the case page in the web app. The examples use the CLI.

## Where Each Fact Goes

| What you found | Where to record it |
|---|---|
| The alerts that belong to the incident | [Detections](../../5-integrations/extensions/limacharlie/cases.md#detections) linked to the case |
| The events that prove what happened | [Telemetry](../../5-integrations/extensions/limacharlie/cases.md#telemetry-references), each with a verdict and a note |
| IP addresses, domains, hashes, accounts | [Entities](../../5-integrations/extensions/limacharlie/cases.md#entities-iocs), each with a verdict and a note |
| Files, memory dumps, packet captures | [Artifacts](../../5-integrations/extensions/limacharlie/cases.md#artifacts) |
| Your reasoning, handoffs, messages to the customer | [Notes](../../5-integrations/extensions/limacharlie/cases.md#notes), by type |
| What kind of incident it is | [Tags](../../5-integrations/extensions/limacharlie/cases.md#tags) on the case |
| What happened, for a manager | The summary |
| The final determination | The classification and the conclusion |

## Work the Case

### 1. Take the case

Assign the case to yourself and move it to `in_progress`. This stops the time-to-acknowledge clock.

```bash
limacharlie case update --case-number 42 --status in_progress --assignees analyst@example.com
```

### 2. Collect the evidence

Link the events that matter, not every event you looked at. Give each one a verdict, and start its note with the MITRE ATT&CK tactic and technique. Read in time order, the notes then tell the story of the attack.

```bash
limacharlie case telemetry add --case 42 --event '<full event JSON>' \
    --verdict malicious \
    --note "execution T1059.001: encoded PowerShell started by Word"
```

Add each indicator as an entity, and write in the note where you found it:

```bash
limacharlie case entity add --case 42 --type ip --value 203.0.113.50 \
    --verdict malicious \
    --note "Provenance: NETWORK_CONNECTIONS on DESKTOP-001. Validation: beacon every 60 seconds."
```

### 3. Look for the same indicators elsewhere

Search the other cases for each malicious entity:

```bash
limacharlie case entity search --type ip --value 203.0.113.50
```

If another case is part of the same incident, [merge](../../5-integrations/extensions/limacharlie/cases.md#case-merging) it into the main one:

```bash
limacharlie case merge --target 42 --sources 45,47
```

### 4. Tag the case

```bash
limacharlie case tag add --case-number 42 \
    --tag phase:execution --tag mitre:T1059.001 --tag root-cause:phishing
```

### 5. Close the case

Write the summary and the conclusion, set the classification, and resolve the case:

```bash
limacharlie case update --case-number 42 --status resolved \
    --classification true_positive \
    --summary "A phishing email compromised one Finance workstation. No data left the network." \
    --conclusion "ROOT CAUSE: macro in a phishing attachment. CONTAINMENT: host isolated and rebuilt."
```

## Statuses and Classification

The status says where the work is. The classification says what the case turned out to be. They are separate fields: a false positive is a `resolved` or `closed` case with the classification `false_positive`.

| Status | When to use it |
|---|---|
| `new` | Nobody has looked at it yet |
| `in_progress` | An analyst is working on it |
| `resolved` | The investigation is finished and documented. Resolved cases close by themselves after 7 days, unless you [change the setting](../../5-integrations/extensions/limacharlie/cases.md#configuration-options). |
| `closed` | Nothing is left to do |

There is no status for a case that waits for a review or that was escalated. Keep it `in_progress`, assign it to the next person, and add an `escalation` or `handoff` note that says what you need from them. If your team wants a list of these cases, add a tag such as `needs:review`, and remove it once the review is done.

**Before you resolve a false positive:**

- [ ] The conclusion says why the activity is benign
- [ ] The classification is `false_positive`
- [ ] If it will happen again, you wrote a [false positive rule](../../3-detection-response/false-positives.md)

**Before you resolve a true positive:**

- [ ] The threat is contained and removed, with a `remediation` note that says how you checked
- [ ] The root cause is known, or the conclusion says that it is not
- [ ] Every entity has a verdict
- [ ] The summary and the conclusion are written
- [ ] The classification is `true_positive`

## Verdicts

Telemetry, entities and artifacts all take a verdict:

| Verdict | When to use it |
|---|---|
| `malicious` | Confirmed bad: a validated indicator or known-bad behavior |
| `suspicious` | Unusual, but not proven bad |
| `benign` | Checked and legitimate |
| `informational` | Useful context that is neither good nor bad, such as the name of an affected server |
| `unknown` | Not looked at yet, or not enough information |

## Tags

Tags are set on the case, not on its events or entities. A case holds up to 50 tags of up to 128 characters. Use the form `category:value`.

| Category | What it records | Examples |
|---|---|---|
| `phase` | MITRE ATT&CK tactics that were seen | `phase:initial-access`, `phase:lateral-movement` |
| `mitre` | MITRE ATT&CK techniques that were seen | `mitre:T1566`, `mitre:T1059.001` |
| `root-cause` | How the attacker got in | `root-cause:phishing`, `root-cause:vuln-exploit`, `root-cause:credential-reuse` |
| `impact` | What the attack did, or could have done | `impact:data-exfiltration`, `impact:ransomware`, `impact:credential-compromise` |
| `scope` | How far it went | `scope:single-host`, `scope:domain-wide` |
| `tool` | Attack tools that were identified | `tool:cobalt-strike`, `tool:mimikatz` |
| `actor` | Who did it, if known | `actor:lockbit` |
| `confidence` | How sure you are of the conclusion | `confidence:high`, `confidence:low` |
| `gap` | The control that failed or was missing | `gap:no-mfa`, `gap:missing-detection` |
| `asset` | The business value of what was affected | `asset:crown-jewels`, `asset:pci-scope` |

Take the tactic and technique names from [MITRE ATT&CK](https://attack.mitre.org/). To check them in a script, MITRE publishes the full list as [STIX data](https://github.com/mitre-attack/attack-stix-data): a tactic's name is in `x_mitre_shortname`, and a technique's ID is in the `external_references` entry whose `source_name` is `mitre-attack`.

A tag for the customer is not needed when each customer has its own organization: every case already belongs to one.

### Find Cases by Tag

The filter finds cases that have all the tags you give. It matches whole tags, so `actor:apt` does not find `actor:apt-29`.

```bash
# Phishing cases that led to stolen credentials
limacharlie case list --tag root-cause:phishing --tag impact:credential-compromise

# Open cases on critical assets
limacharlie case list --tag asset:crown-jewels --status new --status in_progress
```

## Notes

Pick the [type](../../5-integrations/extensions/limacharlie/cases.md#notes) that says who the note is for:

| Type | Use it for |
|---|---|
| `analysis` | What you saw, what you think happened, what you confirmed |
| `remediation` | What was done to contain and fix it |
| `recommendation` | What should be done next. The CLI does not offer this type: use the web app or the API. |
| `escalation` | Why a senior analyst or a manager is needed |
| `handoff` | What the next shift needs to know |
| `to_stakeholder`, `from_stakeholder` | Messages to and from the customer or management |
| `general` | Everything else |

Notes support Markdown. For a long one, write it in a file and send it to the command:

```bash
limacharlie case add-note --case-number 42 --type analysis < finding.md
```

These templates are for `analysis` notes.

**Hypothesis**, while you are still working it out:

```text
HYPOTHESIS: [statement]

Evidence for it:
- [evidence]

To confirm or rule out:
1. [query or action]

Other explanations:
- [alternative]
```

**Finding**, once it is confirmed:

```text
FINDING: [statement]

Evidence:
- [event, entity or artifact in this case]

Affected systems: [list]
Data at risk: [description]
Confidence: [high/medium/low]
```

**Attack chain**, before you close the case:

```text
ATTACK CHAIN
1. [time] initial-access T1566: [what happened, on which host]
2. [time] execution T1059.001: [what happened, on which host]
3. [time] credential-access T1003: [what happened, on which host]

Dwell time: [from first access to detection]
Root cause: [how the attacker got in]
Gaps: [controls that failed or were missing]
```

## Entity Notes

Say where the indicator comes from and how you checked it. A reader should be able to trust the verdict without doing the work again.

| Entity | Template |
|---|---|
| IP address | `Provenance: [event type and host]. Network: [country, ASN]. Threat intel: [match]. Seen before: [yes/no].` |
| Domain | `Provenance: [event type and host]. Registered: [age, registrar]. Threat intel: [match]. Resolves to: [addresses].` |
| Hash | `Provenance: [file path and host]. Signed: [signer]. Threat intel: [match]. First seen: [date].` |
| User | `Provenance: [event type and host]. Role: [role]. Privileges: [level]. Status: [disabled, reset, active].` |

## Summary and Conclusion

Both fields hold up to 8192 characters and support Markdown.

Write the **summary** for people who are not technical:

```text
On [date], [type of attack] was detected on [target]. The attacker [what they did].
Impact: [what was affected]. Status: [contained, under investigation, closed].
```

For example:

```text
On November 15, a phishing email compromised a workstation in the Finance department.
The attacker stole one user's password and reached two file servers.
Impact: no sign that data left the network. Status: contained, and the password was reset.
```

Write the **conclusion** for the next analyst:

```text
TYPE: [incident type]
ROOT CAUSE: [how the attacker got in]
ATTRIBUTION: [actor or campaign] ([confidence])
IMPACT: [data and systems affected]
DWELL TIME: [from first access to detection]
CONTAINMENT: [what was done, and when]
```

## Share and Keep the Case

Export the case with its timeline, detections, entities, telemetry and artifacts. With `--with-data`, the export includes the events and files themselves:

```bash
limacharlie case export --case-number 42 --with-data ./case-42
```

Cases are deleted at the end of their [retention](../../5-integrations/extensions/limacharlie/cases.md#data-retention), 90 days by default. Export the ones you must keep longer, or raise the retention.

To measure the team over time, use the [summary report](../../5-integrations/extensions/limacharlie/cases.md#summary-report): time to acknowledge, time to resolve, and the share of false positives.

## See Also

- [Cases](../../5-integrations/extensions/limacharlie/cases.md)
- [False Positive Rules](../../3-detection-response/false-positives.md)
- [Incident Response](incident-response.md)
