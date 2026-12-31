# Cross-Tenant IOC Search

LimaCharlie indexes the indicators seen in an organization: domains, IP addresses, file hashes, file paths, file names, users, email addresses, services and packages. An IOC search answers one question from that index: which sensors have seen a given value, and when.

Each organization is a separate tenant with its own data. To search across tenants, you run the same search against every organization your credentials can reach. One login or one User API key covers all of them, so a hash, domain or IP address can be checked across a whole client base with one script.

This page covers the web app, the CLI, the Python SDK and the REST API, and ends with an automated monthly client report.

## How it works

- **Scope:** an IOC search runs against one organization. A cross-tenant search is the same call repeated for each organization.
- **History:** searches cover the last 12 months. Every organization keeps 12 months of telemetry by default, and [extended retention](../7-administration/extended-retention.md) does not lengthen the IOC search window.
- **Two answers:** `summary` returns hit counts in four time buckets (`last_1_days`, `last_7_days`, `last_30_days` and `last_365_days`). `locations` returns the sensors themselves, with sensor ID, hostname, first seen and last seen.
- **Batching:** a batch search checks many indicators in one API request. Prefer one batch per organization over one request per indicator.
- **Wildcards:** `%` matches anything, so `10.10.%` or `%.example.com` search for patterns.
- **Limits:** exact-match searches, and patterns with a single leading or trailing `%`, have no extra search limit. Other wildcard patterns are limited per organization. See [API rate limits](../8-reference/api-rate-limits.md#ioc-and-object-searches).

### Indicator types

| Type | Matches |
|---|---|
| `domain` | DNS domain name |
| `ip` | IPv4 or IPv6 address |
| `file_hash` | File hash: MD5, SHA-1 or SHA-256 |
| `file_path` | Full file path |
| `file_name` | File name without the directory |
| `user` | User or account name |
| `email` | Email address |
| `service_name` | Service or daemon name |
| `package_name` | Installed package name |

### Requirements

- Access to each organization you want to search, with the `insight.evt.get` or `insight.evt.get.simple` permission. [Organization Groups](../7-administration/access/user-access.md#access-via-organization-groups) are the usual way to grant one team the same permissions across many client organizations.
- For automation, a [User API key](../7-administration/access/api-keys.md#user-api-keys). It carries your access across all your organizations, so store it like a password.

The examples below report the organizations they could not search, so a gap in coverage is visible.

## Web app

The web app searches one organization at a time.

1. Open the organization and open its search dialog.
2. Enter the indicator in **Search for sensors or indicators**. Use `%` as a wildcard, for example `%gle.com`.
3. Choose the **Indicator type** and the **Time period**.
4. Click **Search**. The results list the sensors that saw the indicator. For a domain, [**Domain details**](domain-details.md) shows its age, registrar, registration and expiry dates, and nameservers, when the registry publishes them.

![The organization search dialog, with the indicator field, indicator type and time period](../assets/images/ioc-search-dialog.png)

To check many organizations at once, use the CLI, SDK or API.

## CLI

Search one organization. The default answer is the summary:

```bash
limacharlie --oid YOUR_OID ioc search --type domain --value evil.example.com
```

Add `--info locations` to list the sensors, and `--wildcards` to search for a pattern:

```bash
limacharlie --oid YOUR_OID ioc search --type ip --value 203.0.113.50 --info locations
limacharlie --oid YOUR_OID ioc search --type ip --value '10.10.%' --info locations --wildcards
```

Search every organization you can access. `auth list-orgs` returns them, and the loop runs the search in each:

```bash
#!/bin/bash
# ./ioc_sweep.sh domain evil.example.com
TYPE="$1"; VALUE="$2"
limacharlie --output json auth list-orgs | jq -r '.[] | [.oid, .name] | @tsv' |
while IFS=$'\t' read -r OID NAME; do
  limacharlie --oid "$OID" --output json ioc search --type "$TYPE" --value "$VALUE" --info locations |
    jq -r --arg org "$NAME" 'to_entries[] | select(.value | type == "object" and has("sid"))
      | [$org, (.value.hostname // ""), .value.sid, (.value.last_ts | todate)] | @tsv'
done
```

```text
Acme Manufacturing    ws-fin-0142     6a1f...   2026-11-18T22:55:23Z
Northwind Dental      srv-web-01      c4d2...   2026-11-17T09:10:48Z
```

To check a list of indicators, put them in a file and use `batch-search`:

```yaml
# iocs.yaml
domain:
  - evil.example.com
  - bad.example.org
ip:
  - 203.0.113.50
file_hash:
  - e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

```bash
limacharlie --oid YOUR_OID ioc batch-search --input-file iocs.yaml --info locations
```

## Python SDK

This script checks a list of indicators against every organization you can access, in parallel, with one batch search per organization.

```python
--8<-- "snippets/python/ioc_sweep.py"
```

The script uses the credentials the CLI is logged in with. To run it unattended, set the `LC_UID` and `LC_API_KEY` environment variables to a User API key.

## REST API

Exchange a User API key for a JWT, list your organizations, then search each one.

```bash
# 1. Get a JWT for your user
JWT=$(curl -s -X POST "https://jwt.limacharlie.io" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "uid=YOUR_USER_ID&secret=YOUR_API_KEY" | jq -r .jwt)

# 2. List the organizations the key can access
curl -s "https://api.limacharlie.io/v1/user/orgs?fields=oid,name&limit=1000" \
  -H "Authorization: Bearer $JWT"

# 3. Search one organization for one indicator
curl -s "https://api.limacharlie.io/v1/insight/YOUR_OID/objects/domain?name=evil.example.com&info=locations&case_sensitive=true&with_wildcards=false" \
  -H "Authorization: Bearer $JWT"

# 4. Or search one organization for many indicators in one request
curl -s -X POST "https://api.limacharlie.io/v1/insight/YOUR_OID/objects" \
  -H "Authorization: Bearer $JWT" \
  --data-urlencode 'objects={"domain": ["evil.example.com"], "ip": ["203.0.113.50"]}' \
  --data-urlencode 'case_sensitive=true' \
  --data-urlencode 'info=locations'
```

The organization list is paged. If the response has `has_more` set, request the next page.

With `info=locations`, a batch response groups results by type and indicator:

```json
{
  "domain": {
    "evil.example.com": {
      "locations": [
        {
          "sid": "cda57e54-3ae8-4074-9c3c-3f8dc04d2f12",
          "hostname": "ws-fin-0142",
          "first_ts": 1795042229,
          "last_ts": 1795042523
        }
      ]
    }
  },
  "ip": {
    "203.0.113.50": {
      "locations": []
    }
  }
}
```

If some indicator types could not be searched, the response also has a top-level `errors` key that maps each failed type to a message. A location can also be an external log source instead of a sensor; those entries have no `sid`.

If the JWT from a User API key is too large for the API gateway (`HTTP 413`), request a JWT per organization by adding `oid=YOUR_OID` to step 1.

## Automated monthly client report

This script produces one Markdown report per client organization, listing which of the month's indicators were observed, on which hosts, and when. Run it from cron on the first of the month.

```python
--8<-- "snippets/python/ioc_monthly_report.py"
```

Example output for one client:

```markdown
# Indicator exposure report: Acme Manufacturing

Period: 2026-11. Indicators checked: 3.

**2 of 3 indicators were observed in this environment.**

| Type | Indicator | Sensors | Hosts | Last seen | Seen in the last 30 days |
|---|---|---|---|---|---|
| domain | `evil.example.com` | 1 | ws-fin-0142 | 2026-11-18 | yes |
| ip | `203.0.113.50` | 2 | srv-web-01, ws-ops-0058 | 2026-11-17 | yes |
```

Keep `iocs.yaml` in version control and update it from your threat intelligence sources each month. The same report can be sent to a ticketing system or attached to a case from the script.

## Related searches

- **Full event detail:** an IOC search tells you which sensors saw an indicator. To see the events themselves, run an [LCQL query](lcql-examples.md) in the Query Console.
- **Indicators already attached to cases:** the [Cases cross-case entity search](../5-integrations/extensions/limacharlie/cases.md#cross-case-entity-search) finds every case that contains an indicator.
- **Detecting an indicator from now on:** add it to a [lookup](../7-administration/config-hive/lookups.md) and reference the lookup from a detection and response rule. A search covers the past; a rule covers what comes next.

## Frequently asked questions

**Can I search for an IOC across all my client organizations at once?**
Yes. Use the CLI loop, the Python script or the REST API on this page. They run the same IOC search in every organization your credentials can access and merge the results.

**How far back does an IOC search go?**
12 months. Extended retention does not lengthen the IOC search window.

**Does a cross-tenant search mix client data?**
No. Each organization stays a separate tenant. The search runs inside each organization with your own permissions, and the results are combined on your side.

**Which indicator types can I search for?**
Domains, IP addresses, file hashes, file paths, file names, users, email addresses, service names and package names.

**Can I search for many indicators at once?**
Yes. A batch search checks a list of indicators in one request per organization.

**Where is each organization's data stored?**
In the region chosen when the organization was created. Each client organization can have its own region. See [Data Residency](../7-administration/data-residency.md) for the list by country.
