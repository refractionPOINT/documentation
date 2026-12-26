# Domain Details

Domain details tells you how old a domain is, who registered it and when it expires. Attackers often register a domain shortly before they use it, so a young domain in an event deserves a closer look.

## In the Web App

Click **Domain details** next to a domain in:

- An event or a detection, on fields that hold a domain or a URL.
- The results of a domain [IOC search](ioc-search.md#web-app).
- A message in [Email Security](../email-security/messages.md), for the sender and link domains.

The lookup runs only when you open the details, and only the domain name is sent.

The details cover the registered domain, not the full hostname. For `login.example.co.uk`, you see `example.co.uk`.

| Field | Meaning |
|-------|---------|
| **Age** | How old the domain is, and how that was worked out. See [How to read the age](#how-to-read-the-age) |
| **Registered** | The registration date given by the registry |
| **Registrar** | The company the domain was registered through |
| **Expires** | When the registration ends. A badge shows if it already has |
| **Registry record updated** | When the registry's record last changed |
| **Nameservers** | The servers that answer for the domain |
| **Zone status** | Whether the domain is in its top-level domain's zone file, which lists the domains that have nameservers |

A **Newly registered** badge shows when there is evidence that the domain is less than 30 days old.

## How to Read the Age

Not every registry publishes registration dates. When there is no date, the age is estimated from the zone files. The `source` tells you how much you can rely on it:

| `source` | What the age is based on | How to read it |
|----------|--------------------------|----------------|
| `rdap` | The registration date from the registry | Exact |
| `whois` | The registration date from the registry, for top-level domains that only offer WHOIS | Exact |
| `zone_first_seen` | The day the domain first appeared in the zone file | An estimate. The domain can be older |
| `zone_readded` | The domain left the zone file and came back | An estimate, counted from the day it came back. The domain may have expired and been registered again |
| `zone_baseline` | The domain was already in the zone file when LimaCharlie started tracking it | A minimum. The domain is at least this old, and can be much older |
| `absent_from_fresh_zone` | The domain is not in the latest zone file | Says nothing about the age. The domain may not be registered, or may have no nameservers |
| `unknown` | No data | Says nothing about the age. Don't treat it as a new domain |

A young domain is not proof of an attack, and an old domain is not proof that it is safe. Old domains are sold and compromised.

## API

```text
GET https://api.limacharlie.io/v1/orgs/{oid}/domain-intel/{name}
```

The API key needs any one of these permissions: `org.get`, `insight.evt.get`, `insight.det.get`, `insight.list` or `mailsec.get`.

=== "REST API"

    ```bash
    curl -s "https://api.limacharlie.io/v1/orgs/YOUR_OID/domain-intel/www.example.com" \
      -H "Authorization: Bearer $LC_JWT"
    ```

=== "CLI"

    ```bash
    limacharlie --oid YOUR_OID api "orgs/YOUR_OID/domain-intel/www.example.com"
    ```

Example response:

```json
{
  "domain": "example.com",
  "unicode": "example.com",
  "is_idn": false,
  "age": {
    "source": "rdap",
    "observed_at": "2026-11-06T20:26:46.911740176Z",
    "min_days": 11457,
    "max_days": 11457,
    "estimate_days": 11457,
    "registered_at": "1995-08-14T04:00:00Z"
  },
  "registration": {
    "state": "ok",
    "registrar_name": "RESERVED-Internet Assigned Numbers Authority",
    "created_at": "1995-08-14T04:00:00Z",
    "updated_at": "2026-08-14T08:01:43Z",
    "expires_at": "2027-08-13T04:00:00Z",
    "statuses": [
      "client delete prohibited",
      "client transfer prohibited",
      "client update prohibited"
    ],
    "name_servers": ["elliott.ns.cloudflare.com", "hera.ns.cloudflare.com"],
    "dnssec": true
  },
  "zone": {
    "first_seen": "2026-10-23T00:00:00Z",
    "first_seen_is_baseline": true,
    "removed_at": null,
    "delegated": true,
    "name_servers": ["elliott.ns.cloudflare.com", "hera.ns.cloudflare.com"]
  }
}
```

### Response Fields

| Field | Description |
|-------|-------------|
| `domain` | The registered domain that `{name}` belongs to |
| `unicode`, `is_idn` | The domain in readable form, and whether it uses international characters |
| `age.source` | See [How to read the age](#how-to-read-the-age) |
| `age.min_days`, `age.max_days` | The domain is at least and at most this old. `max_days` is `null` when there is no upper limit |
| `age.estimate_days` | The best single value, or `null` when there is none |
| `age.registered_at` | The registration date, when the registry gives one |
| `age.observed_at` | When the information behind the age was collected |
| `registration.state` | `ok`; `not_found` if the registry doesn't know the domain; `unsupported` if the top-level domain publishes no registration data; `none` if it was not looked up yet. The other `registration` fields only mean something with `ok` |
| `zone.first_seen` | When the domain was first seen in the zone file |
| `zone.first_seen_is_baseline` | `true` if `first_seen` is only the day tracking started |
| `zone.removed_at` | When the domain left the zone file |
| `zone.delegated` | Whether the domain is in the zone file now. `null` if that is not known |

Always read `age.source` before you use the number of days. With `absent_from_fresh_zone`, `estimate_days` can be `0` for a domain that is old or was never registered.

### Errors

| Status | `error_code` | Meaning |
|--------|--------------|---------|
| `400` | `invalid_name` | `{name}` is not a hostname. Send a name only, not a URL, an email address or a name with a port |
| `422` | `not_registrable` | The name can't be registered as a domain, such as an IP address, `localhost` or `co.uk` |
| `429` | | You are over a limit. See [API Rate Limits](../8-reference/api-rate-limits.md#endpoint-limits) |
| `503` | `unavailable` | Domain details are not available right now. Try again later |

## See Also

- [Cross-Tenant IOC Search](ioc-search.md)
- [API Rate Limits](../8-reference/api-rate-limits.md)
