# IP Geolocation

> No Subscription Required
>
> LimaCharlie provides access to this integration free of charge for all users, so no additional subscription is required.

LimaCharlie can tell you where an IP address is in two ways:

- [In a D&R rule](#in-a-dr-rule), as a lookup on an event.
- [Through the REST API](#through-the-rest-api), for your own tools and scripts, up to 500 addresses at a time.

The two use different databases and answer in different formats, so they can disagree on an address, mostly on the city.

A location is an estimate. It is reliable for the country, and less so for the city. The address of a VPN, a proxy or a cloud provider tells you where that service is, not where the person is.

## In a D&R rule

With the `ip-geo` [add-on](https://app.limacharlie.io/add-ons/detail/ip-geo) subscribed, it can be used as an API-based lookup.

```yaml
event: CONNECTED
op: lookup
resource: lcr://api/ip-geo
path: routing/ext_ip
metadata_rules:
  op: is
  value: true
  path: country/is_in_european_union
```

Step-by-step, this rule will do the following:

- Upon seeing a `CONNECTED` event, retrieve the `routing/ext_ip` value and look it up via the `api/ip-geo` resource. LimaCharlie uses its own copy of the MaxMind database, so the IP is not sent to MaxMind
- Upon receiving a response from `api/ip-geo`, evaluate it using `metadata_rules` to see if the country associated with the IP is located in the EU

The format of the metadata returned is documented in the [MaxMind DB Reader (Python) repository](https://github.com/maxmind/MaxMind-DB-Reader-python) and looks like this:

```json
{
  "country": {
    "geoname_id": 2750405,
    "iso_code": "NL",
    "is_in_european_union": true,
    "names": {
      "ru": "\u041d\u0438\u0434\u0435\u0440\u043b\u0430\u043d\u0434\u044b",
      "fr": "Pays-Bas",
      "en": "Netherlands",
      "de": "Niederlande",
      "zh-CN": "\u8377\u5170",
      "pt-BR": "Holanda",
      "ja": "\u30aa\u30e9\u30f3\u30c0\u738b\u56fd",
      "es": "Holanda"
    }
  },
  "location": {
    "latitude": 52.3824,
    "accuracy_radius": 100,
    "time_zone": "Europe/Amsterdam",
    "longitude": 4.8995
  },
  "continent": {
    "geoname_id": 6255148,
    "code": "EU",
    "names": {
      "ru": "\u0415\u0432\u0440\u043e\u043f\u0430",
      "fr": "Europe",
      "en": "Europe",
      "de": "Europa",
      "zh-CN": "\u6b27\u6d32",
      "pt-BR": "Europa",
      "ja": "\u30e8\u30fc\u30ed\u30c3\u30d1",
      "es": "Europa"
    }
  },
  "registered_country": {
    "geoname_id": 2750405,
    "iso_code": "NL",
    "is_in_european_union": true,
    "names": {
      "ru": "\u041d\u0438\u0434\u0435\u0440\u043b\u0430\u043d\u0434\u044b",
      "fr": "Pays-Bas",
      "en": "Netherlands",
      "de": "Niederlande",
      "zh-CN": "\u8377\u5170",
      "pt-BR": "Holanda",
      "ja": "\u30aa\u30e9\u30f3\u30c0\u738b\u56fd",
      "es": "Holanda"
    }
  }
}
```

The geolocation data of this lookup comes from the MaxMind GeoLite2 database. For more information, visit [maxmind.com](https://www.maxmind.com).

## Through the REST API

`POST /v1/orgs/{oid}/ip-geo` takes 1 to 500 IPv4 or IPv6 addresses and returns their country, region, city, approximate coordinates and network. You don't need the add-on.

```bash
curl -s -X POST "https://api.limacharlie.io/v1/orgs/YOUR_OID/ip-geo" \
  -H "Authorization: Bearer $LC_JWT" \
  -H "Content-Type: application/json" \
  -d '{"ips": ["8.8.8.8", "10.1.2.3"]}'
```

```json
{
  "results": [
    {
      "ip": "8.8.8.8",
      "scope": "public",
      "country_code": "US",
      "country": "United States",
      "continent_code": "NA",
      "is_eu": false,
      "region": "California",
      "city": "Mountain View",
      "latitude": 37.422,
      "longitude": -122.085,
      "asn": 15169,
      "as_org": "Google LLC"
    },
    {
      "ip": "10.1.2.3",
      "scope": "private",
      "country_code": null,
      "country": null,
      "continent_code": null,
      "is_eu": null,
      "region": null,
      "city": null,
      "latitude": null,
      "longitude": null,
      "asn": null,
      "as_org": null
    }
  ],
  "data_version": "2026-12",
  "attribution": {
    "text": "IP Geolocation by DB-IP",
    "url": "https://db-ip.com"
  }
}
```

`results` has one entry per address, in the order of your request.

| Field | Description |
|-------|-------------|
| `ip` | The address in its canonical form |
| `scope` | `public`, `private` (a private network, including carrier-grade NAT), `reserved` (loopback, link-local, multicast, documentation) or `invalid` (not an IP address) |
| `country_code`, `country` | Two-letter ISO 3166-1 code and English name |
| `continent_code` | `AF`, `AN`, `AS`, `EU`, `NA`, `OC` or `SA` |
| `is_eu` | Whether the country is in the European Union |
| `region`, `city` | English names |
| `latitude`, `longitude` | Approximate coordinates |
| `asn`, `as_org` | Number and name of the network (autonomous system) that announces the address |

- Only a `public` address has a location. A field that is not known is `null`, for a public address too.
- An invalid address does not fail the request: its entry has the scope `invalid`.
- `data_version` is the month of the data, which is updated every month.
- When you show a location to someone, also show `attribution`, as a link. The license of the data requires it.
- LimaCharlie does not store the addresses you look up.
- A workflow reads the same data with [`ip.locate@1`](../../3-detection-response/workflows/actions.md#where-ip-addresses-are).

**Permissions**: any one of `org.get`, `insight.evt.get`, `insight.det.get`, `insight.list` or `mailsec.get`. See [API Keys](../../7-administration/access/api-keys.md) to get a key and a JWT.

**Rate limit**: 3,000 requests per hour for each user or API key, in each organization.

**Errors**: `400` with the `error_code` `invalid_request` when the body is not a list of 1 to 500 addresses, `429` when the rate limit is reached, and `503` with the `error_code` `unavailable` when locations are temporarily not available: try again later.

The data of the API comes from [DB-IP](https://db-ip.com), under the [Creative Commons Attribution 4.0 license](https://creativecommons.org/licenses/by/4.0/).
