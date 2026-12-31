# Config Hive

The Config Hive is LimaCharlie's hierarchical configuration store. It provides a centralized way to manage configurations that can be referenced across the platform.

## Hive Types

Each kind of configuration has its own hive. Use the hive name wherever a hive is asked for: in the API path, in `--hive-name` on the CLI, in the SDKs, and under `hives:` in infrastructure as code.

### Detection and Response

| Hive name | What it stores |
|-----------|----------------|
| `dr-general` | [D&R rules](dr-rules.md) your organization writes |
| `dr-managed` | [D&R rules](dr-rules.md) in the managed namespace, which has its own permissions. Extensions and service providers often use it |
| `dr-mail` | [Email Security rules](../../email-security/custom-rules.md) |
| `fp` | [False positive rules](../../3-detection-response/false-positives.md) |
| `lookup` | [Lookups](lookups.md): lists of values, with metadata, that rules check events against |
| `yara` | [YARA rules](yara.md) |
| `query` | [Saved queries](../../4-data-queries/index.md) |
| `playbook` | [Playbooks](../../5-integrations/extensions/limacharlie/playbook.md): Python automation |

### Credentials, Collection and Access

| Hive name | What it stores |
|-----------|----------------|
| `secret` | [Secrets](secrets.md): credentials that other configuration refers to |
| `cloud_sensor` | [Cloud Sensors](cloud-sensors.md): adapters that run in the LimaCharlie cloud |
| `external_adapter` | [Cloud-managed adapters](../../2-sensors-deployment/adapters/cloud-managed.md): adapters you run, configured from the cloud |
| `extension_config` | [Extension settings](../../5-integrations/extensions/using-extensions.md), one record per extension |
| `acl` | [Resource ACL scopes](../access/resource-acls.md): who may see restricted data |

### Endpoint Protection

| Hive name | What it stores |
|-----------|----------------|
| `app_control_policy` | [Application Control policies](app-control-policy.md): which sensors are covered, and in which mode |
| `app_control_rule` | [Application Control rules](app-control-rule.md): allow and deny rules |
| `network_control_policy` | [Network Control policies](network-control-policy.md): which sensors are covered, in which mode, and the default for traffic no rule mentions |
| `network_control_rule` | [Network Control rules](network-control-rule.md): ordered allow, deny and monitor rules for the host firewall |
| `host_posture_rule` | [Host Posture rules](host-posture-rule.md): misconfiguration checks that run on your sensors |
| `mitigation` | [Mitigations](../../5-integrations/extensions/limacharlie/mitigations/records.md) |

### Cloud Security and Email Security

| Hive name | What it stores |
|-----------|----------------|
| `cloudsec_provider` | [Cloud Security connections](../../cloud-security/configuration.md#cloudsec_provider): what to collect, and with which credential |
| `cloudsec_policy` | [Cloud Security policies](../../cloud-security/configuration.md#cloudsec_policy) |
| `cloudsec_query` | [Saved graph queries](../../cloud-security/configuration.md#cloudsec_query) |
| `cloudsec_code_rule` | [Code scanning rules](../../cloud-security/code-security/code-rules.md) |
| `mailsec_provider` | [Email Security connections](../../email-security/providers.md) |
| `mailsec_policy` | [Email Security policies](../../email-security/policy.md) |

### AI and Apps

| Hive name | What it stores |
|-----------|----------------|
| `ai_agent` | [AI agents](../../9-ai-sessions/dr-sessions.md#definition-mode) that rules and people can start |
| `ai_skill` | [Skills](../../9-ai-sessions/skills.md): instructions an AI agent loads when it needs them |
| `ai_memory` | [Memory](../../9-ai-sessions/memory.md) that AI agents keep between sessions |
| `ai_cost_model` | [Model prices](../../9-ai-sessions/cost-tracking.md) used to work out the cost of AI Sessions |
| `sop` | [SOPs](../../9-ai-sessions/sops.md): Standard Operating Procedures that AI agents read and follow |
| `org_notes` | [Organization notes](../../9-ai-sessions/org-notes.md): reference documents about the organization, read by analysts and AI agents |
| `app` | [Apps](apps.md): mini web applications generated with AI |

`limacharlie hive list-types` prints the most common hive names.

[Workflows](../../3-detection-response/workflows/index.md) (experimental) has its own hives, described on its pages.

## Restricting Records

Tag a record `acl:<scope>` to restrict its `data` to members of that scope. Other users still see the record's name and metadata. See [Resource ACLs](../access/resource-acls.md).

## Usage

Hive records can be:

- Referenced in D&R rules using the `hive://` prefix
- Managed via the web interface, CLI, or API
- Version controlled using the Git Sync extension

!!! warning "Most new records are disabled by default"
    Most new Hive records (D&R rules, FP rules, secrets, lookups, YARA sources, cloud sensors, AI skills, playbooks and others) are created **disabled** unless the request explicitly sets `usr_mtd.enabled: true`. A disabled record is stored normally but is skipped by every consumer that respects the flag (rules don't fire, lookups aren't queried, AI skills aren't enumerated). When debugging "the record exists but nothing happens", check `usr_mtd.enabled` first.

    Some hives do the opposite: a new record sent without any `usr_mtd` is created **enabled**. These include Application Control and Network Control policies and rules, Host Posture rules, ACL scopes and extension configurations. If you send `usr_mtd` without `enabled`, the new record is disabled in every hive, so always set `enabled` explicitly.

    Enable a record at creation time by either:

    1. Passing `--enabled` on the CLI `set` command (e.g. `limacharlie secret set --key … --input-file … --enabled`).
    2. Including `usr_mtd.enabled: true` in the request body / input file.
    3. Setting `enabled=True` (Python SDK) or `Enabled: &enabled` (Go SDK) on the record before calling `set` / `Add`.

    Or call the matching `enable` subcommand after creation (`limacharlie <hive> enable --key …`).

## Listing Records

`GET /v1/hive/{hive}/{oid}` lists the records of a hive. `{hive}` is the hive name (for example `dr-general`, `lookup` or `secret`) and `{oid}` is your organization ID.

Without any parameter, the call returns the whole hive as one map of record name to record. Add `limit` or `cursor` to read it one page at a time instead.

| Parameter | Description |
|-----------|-------------|
| `limit` | Page size. Sending `limit` or `cursor` selects the paged response. Default `50`, maximum `500`. |
| `cursor` | The `next_cursor` of the previous page. Omit it for the first page. |
| `mtd_only` | `true` returns metadata only: the record `data` is not loaded or returned. It works with or without paging. |
| `tag_prefix` | Only return records with at least one tag starting with this prefix. |
| `max_bytes` | Paged form only. Soft cap on the size of a page, in bytes. A page stops before exceeding it but always holds at least one record. The server applies its own default and maximum. |

A paged response has this shape:

```json
{
  "records": {
    "record-a": { "data": {}, "usr_mtd": {}, "sys_mtd": {} },
    "record-b": { "data": {}, "usr_mtd": {}, "sys_mtd": {} }
  },
  "next_cursor": "opaque-cursor"
}
```

Records come in record name order. `next_cursor` is empty on the last page. A page can hold fewer records than `limit`, because a page is also bounded by size, so always continue until `next_cursor` is empty rather than stopping at a short page. With `mtd_only=true`, records have no `data`.

### Page Through a Hive

=== "REST API"

    ```bash
    OID=YOUR_OID
    CURSOR=""
    while :; do
      PAGE=$(curl -s -G "https://api.limacharlie.io/v1/hive/lookup/$OID" \
        -H "Authorization: Bearer $LC_JWT" \
        --data-urlencode "limit=100" \
        --data-urlencode "cursor=$CURSOR")
      echo "$PAGE" | jq -r '.records | keys[]'
      CURSOR=$(echo "$PAGE" | jq -r '.next_cursor // empty')
      [ -z "$CURSOR" ] && break
    done
    ```

=== "Python"

    ```python
    --8<-- "snippets/python/hive_pages.py"
    ```

=== "Go"

    ```go
    --8<-- "snippets/golang/hive_pages/main.go"
    ```

### List Names Only

Metadata-only listing returns each record's name, tags, enabled state and system metadata without loading its data. It is much cheaper than a full listing, and the right way to get an index of a large hive.

=== "REST API"

    ```bash
    curl -s -G "https://api.limacharlie.io/v1/hive/lookup/YOUR_OID" \
      -H "Authorization: Bearer $LC_JWT" \
      --data-urlencode "mtd_only=true" | jq -r 'keys[]'
    ```

=== "Python"

    ```python
    --8<-- "snippets/python/hive_names.py"
    ```

=== "Go"

    ```go
    --8<-- "snippets/golang/hive_names/main.go"
    ```

=== "CLI"

    ```bash
    limacharlie hive list --hive-name lookup --metadata-only
    ```

    The `list` command of every hive shortcut (`secret`, `lookup`, `playbook`, `fp`, `sop`, ...) and `limacharlie dr list` accept `--metadata-only` too.

    To read a hive one page at a time, add `--limit` (page size), `--cursor` (the `next_cursor` of the previous page), `--max-bytes` and `--tag-prefix`. With `--output json` the result is `{"records": {...}, "next_cursor": "..."}`; with `table`, `csv` or `jsonl` the records print as usual and `next_cursor: ...` goes to stderr. Page flags need `python-limacharlie` 5.10.0 or later.

    ```bash
    limacharlie hive list --hive-name lookup --limit 100 --output json
    limacharlie hive list --hive-name lookup --limit 100 --cursor "NEXT_CURSOR" --output json
    limacharlie lookup list --limit 100 --metadata-only --tag-prefix prod
    ```

### Large Hives

A whole-hive listing (no `limit` or `cursor`) has a size limit. A hive whose stored records add up to more than about 8 MiB is refused with HTTP `413` and the error code `HIVE_LISTING_TOO_LARGE`. The limit applies to the stored, compressed size, so the JSON you would receive is considerably larger. A metadata-only whole-hive listing is refused the same way past roughly 100,000 records. The exact limits are server settings and can change.

Retrying the same request does not help. Do one of these instead:

- Page through the hive with `limit` and `cursor`. Each page is bounded in size, whatever the hive holds.
- Use `mtd_only=true` if you only need names and metadata, then fetch the records you need one by one.

The Python and Go SDKs and the `limacharlie` CLI do this for you. See the [Python SDK](../../6-developer-guide/sdks/python-sdk.md#hive-operations) and the [Go SDK](../../6-developer-guide/sdks/go-sdk.md#list-hive-records) pages. For what each error means, how it looks in the CLI and the web app, and what to do, see [Large and Incomplete Results](../../8-reference/faq/large-and-incomplete-results.md).

### Errors

| Status | Error code | Meaning |
|--------|------------|---------|
| `400` | `INVALID_CURSOR` | The `cursor` is not one returned by a previous page of this listing. Restart from the first page. |
| `400` | none | `limit` or `max_bytes` is not a positive integer, or `mtd_only` is not `true` or `false`. |
| `413` | `HIVE_LISTING_TOO_LARGE` | A whole-hive listing is over the size limit. Page through the hive or use `mtd_only=true`. Not retriable. |
| `504` | none | The hive did not answer in time. Retry a paged call shortly. For a whole-hive listing, page or use `mtd_only=true` instead of retrying. |

Answers built from several hives (Stories, access-control resources) use `INCOMPLETE_RESULT` with HTTP `503` or `413` and an `allow_partial=true` option. See [Large and Incomplete Results](../../8-reference/faq/large-and-incomplete-results.md#incomplete_result).

---

## See Also

- [D&R Rules](dr-rules.md)
- [Secrets Manager](secrets.md)
- [Lookups](lookups.md)
- [Application Control Policies](app-control-policy.md)
- [Application Control Rules](app-control-rule.md)
- [Network Control Policies](network-control-policy.md)
- [Network Control Rules](network-control-rule.md)
- [Host Posture Rules](host-posture-rule.md)
