# Compliance evidence

The web console can export what an auditor needs to see about program control: your policies and rules, the machines they reach, what was blocked, and who changed what. Open **Sensors > Endpoint Control**, choose to export compliance evidence, and pick a start and end time in UTC. You get a ZIP archive.

The export only reads. It changes no policy, rule, sensor or observation.

## What is in it

| File | What it has |
| --- | --- |
| `report.pdf`, `report.html` | The report: coverage of the requirements below, policies, a summary of the rules, the state of the fleet, observations and changes. Use the HTML file to select text. |
| `evidence.json` | The same evidence with its raw values, and which parts were available. |
| `rules.csv` | Every rule, disabled and expired ones included. |
| `fleet.csv` | Every sensor, with the state it last reported. |
| `observations.csv` | The programs that were seen in the time you picked. |

Know what the numbers mean:

- **Policies, rules and the fleet are as they are at the time of the export.** They don't prove that the same was true for the whole period.
- **Observations are not exact counts.** They are programs last seen in the period, with at least the given number of runs. A program that was seen again after the period can be missing.
- **Changes** come from the audit log that is kept for your organization. An entry may not say what the value was before.

If a part changes while it is read, or can't be read completely, it is marked as not available, with the reason. It is never shown as zero. Try again at a quieter time.

## Permissions

Without a permission, its part of the report says so, and the rest is still exported.

| Part | Needs |
| --- | --- |
| Policies and rules | `app_control.get` |
| Fleet | `sensor.list` |
| Observations | `app_control.get` and `ext.request` |
| Changes | `audit.get` |

## What Endpoint Control covers

The report is evidence and no certificate. An auditor still has to look at which machines are covered, how software is approved, and the exceptions.

Only an `enforcing` policy with `default: block` allows by exception. A policy with `default: allow`, or in `audit` or `rehearsal`, doesn't.

| Requirement | Covered | Why |
| --- | --- | --- |
| CIS Controls v8 2.5, allowlist authorized software | Partly | Programs on Windows, macOS and Linux. Scripts and libraries aren't controlled. |
| CIS Controls v8 2.7, allowlist authorized scripts | No | Only programs are controlled. On Linux that includes a script file that is started directly. Allowing an interpreter allows every script it runs. |
| NIST SP 800-53 CM-7(5), authorized software, allow by exception | Partly | Block by default with exceptions. Your inventory and your review process aren't part of it. |
| Australian Essential Eight, application control | Partly | See the next table. No maturity level is claimed. |

For the Essential Eight, by type of file:

| Type | Covered |
| --- | --- |
| Executables | Yes, on supported sensors |
| Software libraries (DLLs) | No |
| Scripts | No |
| Installers (MSI) | No |
| Compiled HTML, HTML applications | No |
| Control panel applets | No |

[Trusted installers](rules.md#trusted-installers), `trust_os_vendor`, and rules by signer or path all allow more than one program. Count them as broad exceptions.

The requirements are in the [CIS Controls v8](https://www.cisecurity.org/controls/v8), the [ASD guidance on application control](https://www.cyber.gov.au/business-government/protecting-devices-systems/hardening-systems-applications/system-hardening/implementing-application-control) and [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
