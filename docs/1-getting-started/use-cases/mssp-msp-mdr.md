# Security Service Providers (MSSP, MSP, MDR)

!!! tip "Looking for a hands-on, opinionated walkthrough?"
    This page is the high-level platform-fit overview. If you're starting an MSSP today and want a step-by-step playbook — what to connect, starter rules, alerting and case management, multi-tenant access, AI assistance, and Infrastructure-as-Code from day 1 — read [So You Want to Start an MSSP — A Walkthrough](../mssp-walkthrough.md), and follow the [Git Sync tutorial](../mssp-iac-tutorial.md) to run it all from a Git repository.

The LimaCharlie Agentic SecOps Workspace (ASW) is a unified platform for modern cybersecurity operations.

The ASW delivers core cybersecurity capabilities and infrastructure via a public cloud model: on-demand, pay-per-use, and API-first. For the cybersecurity industry, this is a paradigm shift comparable to how the IT public cloud revolutionized IT.

For managed security services providers (MSSPs), managed detection and response (MDR) firms, and all those involved in digital forensics and incident response (DFIR), the Agentic SecOps Workspace is a powerful way to improve security operations and compete more effectively. With the ASW, service providers can deliver security services at scale, control costs, consolidate and customize security tooling, take on new businesses with confidence, and much more.

The platform's public cloud-like delivery model also helps service providers integrate the ASW into their operations gradually and safely. Flexible pay-as-you-go pricing means you only pay for the capabilities you need, and only for as long as you use them—without long-term contracts, complex licensing, capacity planning, price modeling, or termination fees.

## Implementation strategies for quick wins

The Agentic SecOps Workspace contains numerous capabilities and is designed to be highly flexible and customizable. Nevertheless, there are some common implementation strategies that MSSP users have found to be good starting points with the platform. Here are three easy ways that the ASW can help service providers improve security operations and expand their businesses immediately:

### Gain greater visibility into client environments

The ASW can help service providers gain greater visibility into client environments—and bring telemetry data under a single plane for a more unified view. This is one of the first realizations of value for service providers using the ASW platform. Here's an outline of what this looks like:

**Decide what telemetry data you need to support security operations.** Your options here are extensive. In the ASW, there are two main sources of telemetry:

First, there are the platform's endpoint detection and response (EDR)-type sensors, which can be deployed directly on Windows, Mac, and Linux endpoints with full feature parity across these OSes to capture system events and other telemetry data. There are also browser-based sensors for Chrome and Edge. Sensors stream telemetry data and artifacts into the ASW in real time (and can also be used to take response actions on endpoints). Importing event data from third-party EDR tools such as VMWare Carbon Black, CrowdStrike, SentinelOne, and Microsoft Defender is also possible. See [Use LimaCharlie With an Existing EDR](../../2-sensors-deployment/adapters/bring-your-own-edr.md).

The second source of telemetry data can be classed as log-type data. This data can be brought into the ASW using a system of adapters or via webhook. The options are too numerous to list here in full, but supported log data sources include O365, 1Password, AWS CloudTrail, Google Cloud Platform (GCP), Slack Audit logs, and more. For a more comprehensive list, refer to the ASW documentation.

**Configure client organizations to provide the required visibility.** The ASW web interface makes this as simple as making a few clicks to set up the required installation keys. More advanced configuration management options using a REST API or a command-line interface (CLI) are also available. After setup, your client organizations' configurations—including what telemetry you want to bring into the Agentic SecOps Workspace—will be stored as simple YAML files. Note here that it's possible to use the ASW's multitenancy and organization management features to make configuration changes to multiple organizations at the same time. For a more detailed example of what this might look like, see this demo MSSP setup.

**Bring your data under a single plane.** All telemetry data brought into the ASW is normalized to a common JSON format and explorable through a single interface. In itself, this represents a huge step forward for many service providers because they will no longer have to deal with a fragmented jumble of UIs or competing data formats in order to view and act on their telemetry data.

**Operationalize your telemetry data.** Seeing into your clients' environments is an essential first step—but this is only the beginning of what is possible with the Agentic SecOps Workspace. The ASW's advanced detection and response engine can act on every piece of telemetry brought into the platform, making it possible to apply sophisticated detection and response () logic to telemetry data. Applying D&R logic can be as tailored or as simple as you choose, from using custom detections that you write yourself to leveraging managed rulesets like Soteria and rules that AI generates for your clients' priorities, or a combination of these approaches.

It's impossible to protect what you can't see. The ASW makes it possible to gain full visibility into a client environment, visualize that telemetry in a single interface and data format, and take action on telemetry data via a powerful detection, automation, and response engine.

### Implement scalable SecOps and simplified client management

The Agentic SecOps Workspace is multitenant by design, offers fine-grained role-based access control (RBAC), and supports an Infrastructure-as-Code (IaC) approach to configuration management. These core aspects of the ASW enable service providers to practice modern cybersecurity operations at scale.

**Separate client environments intelligently.** The multitenancy of the ASW allows service providers to create a logical boundary between their client organizations' data while still being able to view and manage everything from a single platform. Multitenancy makes it easier to avoid commingling client data—and comply with regional regulatory requirements such as data residency rules.

**Manage access and permissions more effectively.** RBAC allows you to grant users the access to organizations and the permissions that they need. You can give individual users permissions on a per-organization basis if you choose. But for more efficient access management, you can use Organization Groups, which are groupings of client organizations, permissions, and users.

Organization Groups give the same permissions and organizational access to any user added to the group. Typically, Organization Groups are set up by job function. For example, you might create an Organization Group for security engineers that allows members to edit telemetry ingestion configurations for all of your client organizations, and a separate Organization Group for non-technical roles that provides read-only access or the ability to view general organizational information.

**Build SecOps workflows that scale.** The Agentic SecOps Workspace enables service providers to take an infrastructure-as-code approach to security operations. All of your client organizations' security configurations—from D&R rules to data forwarding and output settings—can be stored and managed as simple YAML files.

Create new organizations quickly by cloning an existing organization's configurations or using a configuration template. Maintain a global set of configuration settings for all client organizations and then add per-client config files as needed. If you need to make changes to multiple client organizations, this is as simple as editing a global configuration file via CLI or web UI and pushing out the change to all of your organizations at scale.

The Agentic SecOps Workspace helps service providers adopt a truly modern and scalable approach to cybersecurity operations. For a more detailed look at how these ASW concepts work in practice, watch  Setting Up an MSSP with LimaCharlie.

### Improve incident response times and offer unbeatable service-level agreements

The Agentic SecOps Workspace can be tremendously valuable for service providers doing incident response (IR) work. Here are some of the most significant capabilities for IR teams:

**Begin IR engagements without delay.** The on-demand nature of the Agentic SecOps Workspace means you will never need to talk to a vendor sales representative or renegotiate a contract before starting an IR engagement. With the ASW, you log into your account, use a credit card or increase your existing sensor quota, and begin.

In addition, it's possible to preconfigure tenants ahead of an IR engagement. Set up your desired ASW IR configuration using custom D&R rulesets, curated rulesets, memory dump capabilities, YARA scanning, and more. Then, export the configuration files for your IR tenant and reuse them whenever you have a new IR engagement to hit the ground running.

**Take the fight to the adversary.** During IR engagements with an active attacker in the environment, the Agentic SecOps Workspace gives you a robust response capability on your client's endpoints.

Mass-deploy ASW sensors using an enterprise deployment tool. Then, use those sensors to gather real-time event data, run shell commands and executables on endpoints, deploy security tools and remediation packages at scale, or isolate compromised machines from the network—all with minimal impact on the client's operations and mission-critical IT infrastructure.

**Use security intelligence as soon as you have it.** The ASW's IaC approach means you don't have to rely on a vendor to update a tool or publish an indicator of compromise (IoC) in an emergency. For example, imagine a scenario in which you're dealing with a 0-day compromise. If you have early access to an IoC via an information-sharing network or a colleague, you can literally copy-paste the relevant IoC data from a Slack message into a new ASW D&R rule, update the relevant config file, and push out the change to your client's environment—while the all of the vendor-dependent service providers are still waiting on someone else to act.

**Build a true rapid-response capability.** LimaCharlie sensors can be pre-deployed to client environments in "sleeper" mode: i.e., with the telemetry collection settings tuned down to a bare minimum to keep costs to just pennies per month ([[price:sleeper]] per sensor per 30 days at list price). If an incident occurs, the sensors are already there, ready and waiting on the endpoints, and can turned on for an immediate response. This use case has allowed ASW service provider partners to offer service-level agreements of as little as 20 minutes—a considerable advantage when it comes to pitching (and closing) new MDR or MSSP clients.

IR work is high-stakes and high-pressure—and, unfortunately, is far too often complicated by the cumbersome sales processes and technical limitations of legacy cybersecurity vendors. The ASW allows incident responders to take action quickly and independently during an incident. It also lets cybersecurity service providers improve their overall response capabilities, enabling attractive service-level agreements that can help win over prospective clients.
