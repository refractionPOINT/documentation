# Fleet Billing

Fleet Billing is a page in the web app that adds up billing, metered usage and AI spend across every organization you manage. Use it to see which tenants cost the most, to notice a tenant whose usage jumped, and to export the line items you need to bill your own customers.

It only reads billing data. It does not change how an organization is billed. For that, see [Billing Options](options.md).

## Open Fleet Billing

Select **Billing** in the web app's top-level navigation, or go to `https://app.limacharlie.io/billing`. On a custom-branded site, the page is available only to the site's administrators.

An organization is included only if you hold the right permissions on it:

| Permission | What it gives you |
| --- | --- |
| `billing.ctrl` and `org.get` | The organization's invoice, usage signals and CSV export |
| `ai_agent.get` | The organization's AI spend and the budgets of its agents |
| `ai_cost_model.get` | The organization's cost profiles, used for the AI savings figures |

If you lack the billing permissions on some organizations, the **Tenants** tab says how many are hidden. Totals cover only the organizations you can read. To give a finance team access to many organizations at once, use an [Organization Group](../access/user-access.md#access-via-organization-groups).

The page loads each organization separately, so a large fleet takes a while. A **Syncing tenants** counter shows the progress, and the totals grow until it is done.

## Overview tab

The Overview tab shows the state of the current billing period.

| Section | What it shows |
| --- | --- |
| **Est. Fleet Spend** | The sum of every tenant's upcoming invoice |
| **Tenants** | How many organizations you have, and how many are past due |
| **vSensors** | Online sensors against the total quota |
| **AI Spend (7d)** | AI spend over the last 7 days |
| **Top Tenants by Spend** | The tenants with the largest upcoming invoices |
| **Fleet Spend by Product** | Upcoming invoice lines, after discounts, grouped by product |
| **Spend Signals** | Past-due tenants, and tenants whose metered usage spiked |

### Spend signals

A spend signal compares a tenant with itself. It appears when the latest day of usage for one metered item is at least 3 times that tenant's average over the previous 14 days. A tenant needs at least 7 days of earlier usage, and very small volumes are ignored. The tab lists the 10 largest usage spikes. The **Signals** column of the Tenants tab counts all of them.

Signals are computed when you open the page. Nothing is sent to you. To be alerted on a usage threshold, use [Usage Alerts](../../5-integrations/extensions/limacharlie/usage-alerts.md).

## Tenants tab

The Tenants tab has one row per organization, with its status (active, free or past due), online sensors and quota, estimated invoice, invoice date, AI spend over 7 days and number of signals. Select a tenant's name to open its own billing page.

### Export line items for re-billing

The **Export Reconciliation CSV** button downloads one row per invoice line per tenant. You can load the file in a spreadsheet or in the tool you use to invoice your customers.

1. Pick a billing period. **Upcoming invoice** is the current period, which is not invoiced yet, so its amounts still change. The 12 previous months are also listed.
2. Optionally, pick a **Re-bill markup**: 10, 15, 20, 25 or 30%.
3. Select **Export Reconciliation CSV**.

To export a single tenant, use **Export Tenant CSV** in that tenant's row menu.

A closed month contains what is invoiced once that month ends: the usage and mid-period changes of that month, plus the per-sensor fees billed in advance for the next one. Months are in UTC.

A closed month exports only when every tenant's invoice for it is final. If one is not ready or cannot be loaded, the page names the tenants and downloads nothing, so you never get a file with tenants missing. Stay on Fleet Billing while the export runs. Leaving the page cancels it.

The markup is saved in your browser only. It does not follow you to another computer, and your colleagues do not see it. It is added to the net amount of each line, credits included, and never changes what LimaCharlie charges you.

### CSV columns

| Column | Meaning |
| --- | --- |
| `tenant`, `oid` | The organization's name and ID |
| `period_start`, `period_end` | The invoice's period |
| `line_item`, `description` | The product, and the text of the invoice line |
| `quantity`, `unit_amount_usd` | Units billed and the price of one unit. A metered unit can cost less than a cent |
| `amount_usd` | The line amount before discounts |
| `discount_usd` | The discount applied to the line |
| `net_amount_usd` | The line amount after discounts and before tax. A credit is negative |
| `invoice_subtotal_usd`, `invoice_discount_usd`, `invoice_tax_usd`, `invoice_total_usd` | Amounts for the whole invoice |
| `invoice_number`, `invoice_date`, `invoice_status` | The invoice. An upcoming invoice has no number, and its status is `upcoming` |
| `markup_usd`, `billable_amount_usd` | The markup, and the net amount plus the markup. Present only when you picked a markup |

The four invoice amounts are repeated on every line of the same invoice. Count them once per invoice instead of adding up the column. To get what a tenant cost before tax, add up `net_amount_usd`.

A tenant can have more than one invoice in a closed month.

## AI Spend tab

The AI Spend tab covers the last 7 days across the tenants where you hold `ai_agent.get`.

- **Spend Forecast** projects the current daily rate forward. It is an estimate, not a charge.
- **AI Savings (7d)** estimates the analyst work your agents took on. It counts only tenants that have a cost profile. [Cost tracking](../../9-ai-sessions/cost-tracking.md#fleet-mssp-rollup) explains the calculation.
- **AI Spend Anomalies** lists tenants whose last complete day cost at least 3 times their earlier daily average. It appears only when there is one.
- **Daily AI Spend** charts the cost of each day.
- **AI Spend by Tenant** lists spend, tokens and **Budget Posture**, which is how many enabled agents have no per-session budget.

An agent without a budget can spend without limit. Set `max_budget_usd` on its `ai_agent` record to cap each session. See [D&R-driven sessions](../../9-ai-sessions/dr-sessions.md).

These costs are AI token charges. Session runtime is billed per minute and appears on each tenant's invoice.

## See also

- [Billing Options](options.md)
- [Pricing API](pricing-api.md)
- [Operations for MSSPs](../../1-getting-started/mssp-deployment/operations.md)
