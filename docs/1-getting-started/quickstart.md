# Quickstart

LimaCharlie is infrastructure to connect sources of security data, automate activity based on what's being observed, and forward data to where you need it. There's no *correct* way to use it - every environment is different.

That said, the majority of LimaCharlie users require basic endpoint detection and response (EDR) capabilities. This guide will cover:

1. Creating a new [Organization](#creating-an-organization)
2. Deploying a [Sensor](#deploying-a-sensor) to the Organization
3. Adding [detection rules](#adding-detection-rules) to detect suspicious activity
4. Forwarding detections to an external destination as an [Output](#output)

All of this can be done within our free tier, which offers full platform functionality for up to two (2) sensors. A sensor quota of 3 or more is billed for every endpoint, at [[price:edr]] per endpoint per month (list price). If you haven't already signed up for a free account, please do so at [app.limacharlie.io](https://app.limacharlie.io).

Prefer to have an AI assistant do this for you? See [Set up LimaCharlie with an AI assistant](../ai-setup.md).

Let's get started!

## Creating an Organization

LimaCharlie organizations are isolated tenants in the cloud, conceptually equivalent to "projects". They can be configured to suit the needs of each deployment.

After accepting the initial Terms of Service, you're asked what you want to protect first. For this guide, choose **Endpoints**. Then name your organization (the name must be globally unique) and select the region where its data is stored.

Region Selection

The region that you select for an organization is permanent. Please also consider regulatory requirements for you and/or your customers' data.

Once the organization is created, the sensor setup flow opens by itself, ready for the next step. If you close it, you land on the Sensors page, where you can open it again.

## Deploying a Sensor

If the setup flow is not already open, click `Install a sensor` on the Sensors page of your new organization. Once the organization has a sensor, the button is `Add Sensor`. Generally speaking, Sensors are executables that install on hosts and connect them to the LimaCharlie cloud to send telemetry, receive commands, and other capabilities.

Sensors Overview

For a full overview of types of sensors and their capabilities, check out Sensors.

The setup flow should make this process straightforward. For example's sake, let's say we're installing a sensor on a Windows 10 (64 bit) machine we have in front of us.

- Choose Windows, if the Windows instructions are not already shown
- In a new organization, the Installation Key is created for you and already filled into the install command. It ties the sensor to your organization. If your organization already has keys, you may be asked to select one
- Open PowerShell as an administrator and run the command shown. Or open the `installer` tab, download the `x86-64 (.exe)` installer and run it with the argument shown
- See immediate feedback when the sensor registers successfully with the cloud

Potential Issues

Since sensors are executables that talk to the cloud, antivirus software and networking layers may interfere with installation. If you run into an issue, take a look at troubleshooting.

With a Windows sensor connected to the cloud, you should gain a lot of visibility into the endpoint. If we view the new sensor inside the web application, we'll have access to views such as:

- `Timeline`: the viewer for telemetry events being collected from the endpoint
- `Processes`: the list of processes running on the endpoint, their level of network activity, and commands to manipulate processes (i.e. kill / pause / resume process, or view modules)
- `File System`: an explorer for the endpoint's file system, right in the browser
- `Console`: a safe shell-like environment for issuing commands
- `Live Feed`: a running view of the live output of all the sensor's events

With telemetry coming in from the cloud, let's add rules to detect potentially malicious activity.

## Adding Detection Rules

Writing security rules from scratch is a lot of work. For a baseline, subscribe to the Soteria EDR ruleset. It covers Windows, Linux and macOS endpoint telemetry. In the **Add-ons Marketplace**, search for Soteria and subscribe to `soteria-rules-edr`, or run `limacharlie extension subscribe --name soteria-rules-edr`. Check the marketplace listing for its terms. See [Soteria EDR Rules](../3-detection-response/managed-rulesets/soteria/edr.md) for the events it needs and its ATT&CK coverage.

Once subscribed, rules apply to your endpoint telemetry and matches appear under **Detections**.

For behavior that matters to you, or an ATT&CK technique you want covered, ask AI to draft a rule:

```bash
limacharlie ai generate-rule --prompt "Detect PowerShell running an encoded command (ATT&CK T1059.001)"
```

Check a generated rule before you enable it. Validate it with `limacharlie dr validate`, run it over sample events and replay it over past telemetry. [Writing and Testing Rules](../3-detection-response/tutorials/writing-testing-rules.md#using-ai-to-build-a-detection) walks through the whole procedure.

## Output

Security data generated from sensors is yours to do with as you wish. For example's sake, let's say we want to forward detections to an [Amazon S3 bucket](https://aws.amazon.com/s3/) for longer-lived storage of detections.

From the Outputs page in your organization, click `Add Output` to open the setup flow for new outputs. Again, the setup flow should make this process straightforward.

- Choose the Detections stream
- Choose the Amazon S3 destination
- Configure the Output and ensure it connects securely to the correct bucket:
  - Output Name
  - Bucket Name
  - Key ID
  - Secret Key
  - Region
- Optionally, you can view samples of the detection stream's data (assuming recent detections have occurred)

With this output in place you can extend the life of your detections beyond the 1 year LimaCharlie retains them by default, and stage them for any tool that can pull from S3.

---

## See Also

- [Core Concepts](core-concepts.md)
- [Upgrade to a Paid Plan](../7-administration/billing/upgrade.md): go beyond two sensors
- [Installation Keys](../2-sensors-deployment/installation-keys.md)
- [Your First Detection Rule](../3-detection-response/index.md)
