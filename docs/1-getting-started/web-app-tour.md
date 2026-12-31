# Web app tour

This page shows how the LimaCharlie web app is laid out, so you know where to look for something. It covers the sidebar, the Dashboard, the Detections page and a sensor's page.

Sign in at [app.limacharlie.io](https://app.limacharlie.io) and select an organization. Everything below is inside one organization, unless noted.

To look around without setting anything up, open the [live demo](https://demo.limacharlie.io).

## The top bar

The top bar holds what is not tied to one organization, such as the list of your organizations, [Cases](../5-integrations/extensions/limacharlie/cases.md) and billing across organizations ([Fleet Billing](../7-administration/billing/fleet-billing.md)). Your profile menu, at the right end, has your account settings, the theme and the sign-out link.

## The sidebar

The sidebar lists the pages of the organization. What you see depends on your [permissions](../8-reference/permissions.md) and on the extensions the organization subscribes to. If a page in this table is missing for you, one of those two is the usual reason. You may also see entries that are not listed here.

| Entry | What it is for | Learn more |
| --- | --- | --- |
| **Overview** | A diagram of the organization: its sensors, adapters, outputs and AI agents | [Core Concepts](core-concepts.md) |
| **Cloud Security** | Risks, inventory and compliance of your cloud accounts | [Cloud Security](../cloud-security/index.md) |
| **Code Security** | Findings in your code repositories and container images | [Code Security](../cloud-security/code-security/index.md) |
| **Email Security** | Messages, campaigns, user reports and mail policies | [Email Security](../email-security/index.md) |
| **Dashboard** | Charts of detections, outputs and online sensors | [Dashboard](#dashboard) |
| **Query Console** | Search your telemetry with LCQL | [Query Console](../4-data-queries/query-console-ui.md) |
| **Sensors** | The sensors list, installation keys, adapters, payloads, and settings for what sensors collect | [Sensor page](#a-sensors-page), [Installation Keys](../2-sensors-deployment/installation-keys.md), [Adapters](../2-sensors-deployment/adapters/index.md) |
| **Artifacts** | Files and logs collected from your sensors | [Artifacts](../5-integrations/extensions/limacharlie/artifact.md) |
| **Detections** | What your rules found | [Detections](#detections) |
| **Crypto Readiness** | Where you still use cryptography that a quantum computer could break | [Post-quantum readiness](post-quantum-readiness.md) |
| **Automation** | D&R rules, false positive rules, lookups, playbooks, and the pages of extensions such as YARA and integrity monitoring | [Detection and Response](../3-detection-response/index.md), [Playbook](../5-integrations/extensions/limacharlie/playbook.md) |
| **AI** | AI agents, skills, memories, sessions and usage | [AI Sessions](../9-ai-sessions/index.md) |
| **Extensions** | The extensions the organization uses and their settings | [Extensions](../5-integrations/extensions/index.md) |
| **Outputs** | Where your data is forwarded | [Outputs](../5-integrations/outputs/index.md) |
| **Organization Settings** | General settings, Infrastructure as Code, secrets, integrations, SOPs and organization notes | [Config Hive](../7-administration/config-hive/index.md), [Secrets](../7-administration/config-hive/secrets.md) |
| **Access Management** | Users and API keys | [User Access](../7-administration/access/user-access.md), [API Keys](../7-administration/access/api-keys.md) |
| **Billing** | Usage, invoices and subscriptions of this organization | [Billing Options](../7-administration/billing/options.md) |
| **Platform Logs** | The audit log and the errors of the organization | [Platform Events](../8-reference/platform-events.md) |

**Customize menu** lets you hide the sections you do not use. You can also pin the pages you open most.

## Dashboard

The Dashboard gives a quick view of activity in the organization. You need the `insight.stat` permission. It has charts and tables for:

- detections over time, and by platform, category and sensor
- D&R rules with the most hits
- events and data volume sent to your outputs
- online sensors

Pick a time range at the top right, from the last hour to the last 90 days. It applies to every chart. If a chart does not support a range that long, it says so.

An organization with nothing connected shows a setup guide instead.

## Detections

The Detections page lists what your rules found, newest first. You need the `insight.det.get` permission.

Narrow the list with these controls:

- **Source** limits the list to one sensor.
- The time picker goes to a point in time, or limits the list to a range.
- **Quick Search** and **Add Filter** filter the detections already loaded in the page. To look further back, keep loading older detections, or use a [query](../4-data-queries/index.md).

Select a detection to open it. The **Detection** tab shows its content and the **Routing** tab shows where it came from. **AI Explain** writes a summary of it when you ask for one.

From an open detection you can:

| Button | What it does |
| --- | --- |
| **View Timeline** | Opens the sensor's timeline at the event that caused the detection |
| **Copy Source** | Copies the detection as JSON |
| **Mark False Positive** | Drafts a [false positive rule](../3-detection-response/false-positives.md) from the detection. Needs `fp.ctrl` |
| **View Rule** | Opens the D&R rule that made the detection |
| **Test Rule** | Opens the rule with this detection's event loaded, so you can change the rule and test it |
| **Actions** | Starts one of your own AI agents or playbooks on the detection. Shown when you have a [UI Action](../9-ai-sessions/ui-actions.md) for detections |

## A sensor's page

Select a sensor in **Sensors** > **Sensors List** to open its page. The sidebar changes to the sensor's own menu. **Org Menu** takes you back to the organization's menu.

The menu depends on the type of sensor. A Windows endpoint has the most entries. An adapter has only the overview, analytics, detections, timeline and live feed, because adapters collect data and cannot act on a host.

| Entry | What it shows | Sensor must be online |
| --- | --- | --- |
| **Overview** | Hostname, addresses, version and tags, with the controls to isolate or delete the sensor | No |
| **Analytics** | Events received and latency over time | No |
| **Artifacts** | Files and logs collected from the endpoint | No |
| **Detections** | Detections from this sensor | No |
| **Timeline** | The events stored for this sensor | No |
| **Event Collection** | Which events the sensor sends, and the rules that decide it | No |
| **Integrity Monitoring** | The file and registry integrity rules that apply | No |
| **Console** | A prompt to send [commands](../8-reference/endpoint-commands.md) to the sensor | Yes |
| **Live Feed** | Events as they arrive | Yes |
| **Processes** | Running processes | Yes |
| **Network** | Current network connections | Yes |
| **File System** | A browser for the endpoint's files | Yes |
| **Services** | Services (Windows, Linux, macOS) | Yes |
| **Autoruns** | Programs that start by themselves (Windows, macOS) | Yes |
| **Drivers** | Installed drivers (Windows) | Yes |
| **Packages** | Installed software (Windows, Chrome) | Yes |
| **Users** | Local users (Windows) | Yes |
| **EPP** | Microsoft Defender status (Windows). See [Endpoint Protection](../5-integrations/extensions/limacharlie/epp.md) | Yes |
| **Extensions** | Browser extensions (Chrome) | Yes |

The entries that need an online sensor ask it for the data when you open them. They need the `sensor.task` permission, `output.set` or `live_stream.ctrl` to appear in the menu.

The operating system pages, such as Services and Packages, need the matching reply event to be collected, for example `OS_SERVICES_REP`. If it is not, the page names the event to turn on in [Event Collection](../5-integrations/extensions/limacharlie/exfil.md).

### Delete or restore a sensor

**Delete Sensor** is at the bottom of the sensor's Overview. You need the `sensor.del` permission. Deleting removes the sensor from LimaCharlie but does not uninstall it from the host. The cloud refuses its connection from then on.

If you deleted a sensor by mistake, open its page and select **Restore Deleted Sensor**. You can restore it for 30 days. After that the deletion is permanent, the sensor's tags are removed, and the host must be enrolled again. A restored sensor shows as offline at first, and the change can take a few minutes.

A deleted adapter sensor comes back by itself if the adapter still sends its data. To remove it for good, stop the source in the adapter first.

## See also

- [Quickstart](quickstart.md)
- [Core Concepts](core-concepts.md)
- [Command Line Interface](../6-developer-guide/sdk-overview.md)
