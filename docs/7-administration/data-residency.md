---
title: "Data Residency: Where LimaCharlie Stores Your Data, by Country"
description: "LimaCharlie stores and processes an organization's data in the region you choose: USA, Canada, Netherlands, UK, India or Australia. Country list, how to choose, and FAQ."
---

# Data Residency: Where LimaCharlie Stores Your Data

LimaCharlie stores and processes an organization's telemetry in the region you choose when you create the organization. There are six regions: the United States, Canada, Europe (Netherlands), the United Kingdom, India and Australia. All of them run on Google Cloud. An organization's region can't be changed later, but each organization can have a different one.

## Regions by country

| Country | Region code | Cloud provider | Primary Google Cloud region |
| --- | --- | --- | --- |
| United States | `usa` | Google Cloud | `us-central1` (Iowa) |
| Canada | `canada` | Google Cloud | `northamerica-northeast1` (Montréal) |
| Netherlands | `europe` | Google Cloud | `europe-west4` (Eemshaven) |
| United Kingdom | `uk` | Google Cloud | `europe-west2` (London) |
| India | `india` | Google Cloud | `asia-south1` (Mumbai) |
| Australia | `australia` | Google Cloud | `australia-southeast1` (Sydney) |

These are the only regions live today. If a country isn't in the table, LimaCharlie doesn't have a region there.

## Choosing a region

You choose the region when you create the organization, and it is permanent. To use another region, create a new organization there.

=== "CLI"

    ```bash
    limacharlie org create --name my-new-org --location europe
    ```

=== "REST API"

    ```bash
    curl -s -X POST "https://api.limacharlie.io/v1/orgs/new" \
      -H "Authorization: Bearer $LC_JWT" \
      -d "name=my-new-org&loc=europe"
    ```

=== "Web app"

    Select the Data Residency Region in the form that creates the organization.

!!! warning "Name the region if you have residency requirements"
    The CLI defaults to `auto`, which picks a region for you. Pass an explicit region code in scripts and Infrastructure as Code. See [Regions](org-lifecycle.md#regions).

## What can leave the region

Data leaves the region when you send it somewhere. Check these against your own requirements:

- **[Outputs](../5-integrations/outputs/index.md)** send telemetry, detections or audit logs to the destination you configure, wherever that is.
- **D&R rules and extensions** that call another service send it the data you configured them to send.
- **AI agents and AI rules** send what they read to the AI provider you configure. With Amazon Bedrock or Google Vertex AI you can [choose the provider region](../9-ai-sessions/alternative-providers.md).
- **Email Security** documents its own storage and data flows in [Data Residency, Encryption and Data Flows](../email-security/data-residency.md).

This page covers the data in an organization. If your review also needs the location of account and billing records, or of [AI Sessions](../9-ai-sessions/architecture.md), [contact us](https://limacharlie.io/contact).

## FAQ

### Can an MSSP put each client in a different region?

Yes. Create one organization per client and choose each one's region. A client in London can be in `uk` and a client in Toronto in `canada`, and your team works with both from the same account.

### Does LimaCharlie have a data center in Saudi Arabia?

No. LimaCharlie has no region in Saudi Arabia today. See [how to request a region](#can-i-request-a-region-in-another-country).

### Can my data stay in the UAE, Bahrain or another GCC country?

Not today. LimaCharlie has no region in the United Arab Emirates, Bahrain, Kuwait, Oman, Qatar or Saudi Arabia. If your data must stay inside one of those countries, the current regions don't meet that requirement.

### Can I keep data in the European Union?

Yes. Choose `europe`, which is in the Netherlands. The `uk` region is in London, outside the EU.

### Can I change an organization's region later?

No. The region is fixed when the organization is created.

### Can I request a region in another country?

Yes. LimaCharlie runs on Google Cloud, so a new region can only be added where Google Cloud has one. [Contact us](https://limacharlie.io/contact) with the country and your requirements before you plan around it.

### How long is data kept in the region?

Telemetry is searchable for 12 months by default, and you can extend that to 18, 24 or 36 months. See [Extended data retention](extended-retention.md).

## See also

- [Organization Lifecycle](org-lifecycle.md)
- [Is my data secure with LimaCharlie?](../8-reference/faq/general.md#is-my-data-secure-with-limacharlie)
- [Hostnames and IPs for each region](../8-reference/faq/sensor-installation.md#what-hostnames-and-ips-does-limacharlie-use-for-each-region)
- [MSSP walkthrough: pick a region](../1-getting-started/mssp-walkthrough.md#pick-one-region-and-stick-with-it-for-now)
