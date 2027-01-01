# Detection Logic Operators

Operators are used in the Detection part of a Detection & Response rule. Operators may also be accompanied by other available parameters, such as transforms, times, and others, referenced later in this page.

> For more information on how to use operators, read [Detection & Response Rules](../3-detection-response/index.md).

## Operators

### and, or

The standard logical boolean operations to combine other logical operations. Takes a single `rules:` parameter that contains a list of other operators to "AND" or "OR" together.

Example:

```yaml
op: or
rules:
  - ...rule1...
  - ...rule2...
  - ...
```

### is

Tests for equality between the value of the `"value": <>` parameter and the value found in the event at the `"path": <>` parameter.

Supports the [file name](#file-name) and [sub domain](#sub-domain) transforms, [lookbacks](#lookbacks), and [sensor variables](../3-detection-response/sensor-variables.md).

Example rule:

```yaml
event: NEW_PROCESS
op: is
path: event/PARENT/PROCESS_ID
value: 9999
```

### exists

Tests if any elements exist at the given path (regardless of its value).

Example rule:

```yaml
event: NEW_PROCESS
op: exists
path: event/PARENT
```

The `exists` operator also supports an optional `truthy` parameter. When `true`, this parameter indicates the `exists` should treat `null` and `""` (empty string) values as if they were non-existent like:

The rule:

```yaml
op: exists
path: some/path
truthy: true
```

applied to:

```json
{
  "some": {
    "path": ""
  }
}
```

would NOT match.

### contains

The `contains` checks if a substring can be found in the value at the path.

An optional parameter `count: 3` can be specified to only match if the given
 substring is found *at least* 3 times in path.

An optional parameter `case sensitive: false` can be specified to perform case-insensitive matching (defaults to `true`).

Supports the [file name](#file-name) and [sub domain](#sub-domain) transforms.

Example rule:

```yaml
event: NEW_PROCESS
op: contains
path: event/COMMAND_LINE
value: reg
count: 2
```

### ends with, starts with

The `starts with` checks for a prefix match and `ends with` checks for a suffix match.

They both check if the value found at `path` matches the given `value`, based on the operator.

Supports the [file name](#file-name) and [sub domain](#sub-domain) transforms.

### is greater than, is lower than

Check to see if a value is greater or lower (numerically) than a value in the event.

They both use the `path` and `value` parameters. They also both support the `length of` parameter as a boolean (true or false). If set to true, instead of comparing
 the value at the specified path, it compares the length of the value at that path.

### matches

The `matches` op compares the value at `path` with a regular expression supplied in the `re` parameter. Under the hood, this uses the Golang's `regexp` [package](https://golang.org/pkg/regexp/), which also enables you to apply the regexp to log files.

**Note**: Unlike other operators, `matches` defaults to **case-insensitive** matching unless `case sensitive: true` is explicitly set.

Supports the [file name](#file-name) and [sub domain](#sub-domain) transforms.

Example:

```yaml
event: FILE_TYPE_ACCESSED
op: matches
path: event/FILE_PATH
re: .*\\system32\\.*\.scr
case sensitive: false
```

### not

The `not` operator inverts the result of its rule. For example, when applied to an `is` operator, it changes the logic from "equals" to "does not equal". When applied to an or operator, it changes the logic from "any of these conditions are true" to "none of these conditions are true"

Example:

```yaml
event: NEW_PROCESS
op: is
not: true
path: event/PARENT/PROCESS_ID
value: 9999
```

### string distance

The `string distance` op looks up the [Levenshtein Distance](https://en.wikipedia.org/wiki/Levenshtein_distance) between two strings. In other words it generates the minimum number of character changes required for one string to become equal to another.

For example, the Levenshtein Distance between `google.com` and `googlr.com` (`r` instead of `e`) is 1.

This can be used to find variations of file names or domain names that could be used for phishing, for example.

Suppose your company is `onephoton.com`. Looking for the Levenshtein Distance between all `DOMAIN_NAME` in `DNS_REQUEST` events, compared to `onephoton.com` it could detect an attacker using `onephot0n.com` in a phishing email domain.

The operator takes a `path` parameter indicating which field to compare, a `max` parameter indicating the maximum Levenshtein Distance to match and a `value` parameter that is either a string or a list of strings that represent the value(s) to compare to. Note that although `string distance` supports the `value` to be a list, most other operators do not.

Supports the [file name](#file-name) and [sub domain](#sub-domain) transforms.

Example:

```yaml
event: DNS_REQUEST
op: string distance
path: event/DOMAIN_NAME
value:
  - onephoton.com
  - www.onephoton.com
max: 2
```

This would match `onephotom.com` and `0nephotom.com` but NOT `0neph0tom.com`.

Using the [file name](#file-name) transform to apply to a file name in a path:

```yaml
event: NEW_PROCESS
op: string distance
path: event/FILE_PATH
file name: true
value:
  - svchost.exe
  - csrss.exe
max: 2
```

This would match `svhost.exe` and `csrss32.exe` but NOT `csrsswin32.exe`.

### is 32 bit, is 64 bit, is arm

All of these operators take no additional arguments, they simply match if the relevant Sensor characteristic is correct.

Example:

```yaml
op: is 64 bit
```

### is windows, is linux, is mac, is chrome and other shorthands

These operators take no additional arguments. `is windows`, `is linux`, `is mac`, `is net` (the `vpn` platform), `is text`, `is json`, `is gcp` and `is carbon_black` match if the Sensor is of that platform. `is chrome` matches the Chrome browser sensor on every operating system. For any other platform, use [`is platform`](#is-platform).

Example:

```yaml
op: is windows
```

### is platform

Checks if the event under evaluation is from a sensor of the given platform.

Takes a `name` parameter for the platform name. The current platforms are:

**Endpoint Platforms:**

- `windows`
- `linux`
- `macos`
- `ios`
- `android`
- `chrome`

!!! note "Chrome sensors and Chromebooks"
    The Chrome browser sensor reports the platform of the operating system it runs on, with the `chromium` architecture: `chrome` on ChromeOS, and `linux`, `macos` or `windows` on those systems. So `is platform` with `name: chrome` (and the `plat == chrome` selector) matches the browser sensor on ChromeOS only, while the `is chrome` operator checks the architecture and matches the browser sensor on every operating system.

    A Linux sensor installed in a Chromebook's Linux development environment is a regular Linux sensor (platform `linux`), so `is linux` matches it. To keep a rule to a specific population, scope it with `is tagged` rather than a platform check.

**Cloud & Service Platforms:**

- `gcp` (Google Cloud Platform)
- `aws` (Amazon Web Services)
- `azure_ad` (Azure Active Directory)
- `azure_event_hub_namespace`
- `azure_key_vault`
- `azure_kubernetes_service`
- `azure_monitor`
- `azure_network_security_group`
- `azure_sql_audit`
- `guard_duty` (AWS GuardDuty)
- `k8s_pods` (Kubernetes)

**Identity & Access Management:**

- `1password`
- `bitwarden`
- `duo`
- `entraid` (Microsoft Entra ID)
- `okta`
- `sublime`

**Security Products:**

- `carbon_black`
- `cortex_xdr` (Palo Alto Cortex XDR)
- `crowdstrike`
- `cylance`
- `falconcloud`
- `harmony` (Check Point Harmony)
- `msdefender` (Microsoft Defender)
- `prisma_saas` (Palo Alto SaaS Security, formerly Prisma SaaS)
- `sentinel_one`
- `sophos`
- `threatlocker`
- `trend_micro`
- `trend_worryfree`
- `wiz`

**Communication & Collaboration:**

- `box`
- `github`
- `office365`
- `slack`
- `email`
- `gmail`

**IT & Business Services:**

- `halopsa` (HaloPSA)
- `hubspot`
- `itglue`
- `mimecast`
- `pandadoc`
- `proofpoint`
- `zendesk`

**Network & Infrastructure:**

- `canary_token`
- `cato` (Cato Networks)
- `fortigate`
- `iis` (Internet Information Services)
- `netscaler`
- `paloalto_fw` (Palo Alto Firewall)
- `zeek`

**Data Formats:**

- `vpn`
- `text`
- `json`
- `xml`
- `cef` (Common Event Format)
- `wel` (Windows Event Log)
- `mac_unified_logging`
- `otel` (OpenTelemetry)

**Other:**

- `lc_event` (LimaCharlie internal events)

Example:

```yaml
op: is platform
name: 1password
```

Note: The case of the platform name does not matter. A rule with an unknown name is rejected when you save it.

### is tagged

Determines if the Tag supplied in the `tag` parameter is already associated with the sensor that the event under evaluation is from.

### lookup

Looks up a value against a [lookup add-on](https://app.limacharlie.io/add-ons/category/lookup) (a.k.a. resource) such as a threat feed.

```yaml
event: DNS_REQUEST
op: lookup
path: event/DOMAIN_NAME
resource: hive://lookup/malwaredomains
case sensitive: false
```

This rule will get the `event/DOMAIN_NAME` of a `DNS_REQUEST` event and check if it's a member of the `lookup` named `malwaredomains`. If it is, then the rule is a match.

The value is supplied via the `path` parameter and the lookup is defined in the `resource` parameter. Resources are of the form `hive://lookup/RESOURCE_NAME`. In order to access a lookup, your Organization must be subscribed to it.

Supports the [file name](#file-name) and [sub domain](#sub-domain) transforms.

When a rule is run with [Replay](../5-integrations/services/replay.md), you supply its `hive://lookup/` lookups inline in the Replay request, with sample indicators or empty to only validate the rule. Inline lookups are the recommended way to test and replay lookup rules, because the results are reproducible. A Replay request can also opt in to reading the Organization's own lookups. See [Lookups in Replay](../5-integrations/services/replay.md#lookups-in-replay).

> API-based lookups, like VirusTotal and IP Geolocation, work a little bit differently. For more information, see [Using API-based lookups](../5-integrations/api-integrations/index.md).
>
> You can create your own lookups and optionally publish them in the add-on marketplace. To learn more, see [Lookups](../7-administration/config-hive/lookups.md) and [Lookup Manager](../5-integrations/extensions/limacharlie/lookup-manager.md).

#### Metadata of the match

On a match, the detection's `mtd` has the metadata of the matching entry under the lookup's name, for example `"mtd": {"malwaredomains": {"category": "c2"}}`. The name is the resource without its `hive://lookup/` or `lcr://` prefix, and with `/` replaced by `_`, so `lcr://api/ip-geo` gives `api_ip-geo`. To use it in a template, see [Metadata Key Naming](../3-detection-response/behavioral-detection.md#metadata-key-naming).

#### Paths with several values

When `path` gives several values, such as `event/NETWORK_ACTIVITY/?/DESTINATION/IP_ADDRESS`, they are checked in turn and the operator stops at the first match:

- `mtd` has the metadata of that one entry. It has neither the value that matched nor any other matches. In your own lookups, you can repeat the value in the entry's metadata to see it in the detection.
- `?` over a list checks the values in the order of the list. With `*` in the path, or `?` over an object, the order is not stable: if several of the values are in the lookup, which one `mtd` describes can change from one evaluation to the next.

#### Filtering on the metadata

The optional `metadata_rules` parameter holds detection logic that is evaluated against the metadata of the entry. The operator then matches only if that logic matches too. Paths are relative to the metadata, so write `score`, not `mtd/...`.

```yaml
event: NETWORK_CONNECTIONS
op: lookup
path: event/NETWORK_ACTIVITY/?/DESTINATION/IP_ADDRESS
resource: hive://lookup/ip-reputation
metadata_rules:
  op: is greater than
  path: score
  value: 7
```

When `path` gives several values, `metadata_rules` is tested on each value that is in the lookup, in turn, until one passes:

- The operator matches if any value passes, and `mtd` has the metadata of the first one that did.
- With `not: true`, it matches only if no value passes.
- With an API-based lookup, each distinct value tested can use one request of your quota with that service.

### has cve

Matches when a known vulnerability (CVE) affects a product at a given version.

```yaml
event: OS_PACKAGES_REP
op: scope
path: event/PACKAGES/
rule:
  op: and
  rules:
    - op: is
      path: event/PACKAGE_NAME
      value: openssl
    - op: has cve
      product: event/PACKAGE_NAME
      version: event/PACKAGE_VERSION
```

- `product` and `version` are required. Each is a path in the event or a [template string](../4-data-queries/template-strings.md).
- `vendor` and `platform` are optional and narrow the search.
- `metadata_rules` is optional and holds detection logic about the CVEs that were found, see below.

On a match, the detection's `mtd` has the details of every CVE found, by product. For a product with many CVEs this is a lot of data, so check the name of the product first, as in the example.

#### Filtering on the CVEs

The `metadata_rules` are evaluated against an object with one key per CVE. This one matches only for a CVSS 3.1 base score above 9:

```yaml
op: has cve
product: event/PACKAGE_NAME
version: event/PACKAGE_VERSION
metadata_rules:
  op: is greater than
  path: ?/metrics/cvssMetricV31/?/cvssData/baseScore
  value: 9
```

To look for one CVE, test that its key exists:

```yaml
metadata_rules:
  op: exists
  path: CVE-2022-0778
```

#### Things to know

- **Fixes from Linux distributions:** a distribution often fixes a CVE without changing the main version number of the package. The operator compares version numbers, so it can match a package that is already fixed. To follow the vulnerabilities of your hosts, use [Vulnerability Reporting](../5-integrations/extensions/limacharlie/vulnerability-reporting.md).
- **Several products:** when the paths give several values, as `event/PACKAGES/?/PACKAGE_NAME` does, the first product goes with the first version, and so on. The rule reports an error when there are not as many versions as products, for example because one package has no version. With `scope`, each package is tested on its own.
- **No product or version in the event:** the operator does not match. With `not: true`, the rule reports an error and does not match either.
- **A lookup that fails:** the products that could be looked up still match, and the rule reports an error that says a match may be missing. With `not: true`, the operator does not match when nothing could be proven.

### ask ai

Makes one synchronous LLM request using an enabled `ai_agent` Hive record, then evaluates the returned answer with `metadata_rules`. Use it to classify events that have already passed inexpensive checks.

```yaml
detect:
  event: NEW_PROCESS
  op: and
  rules:
    - op: is windows
    - op: contains
      path: event/COMMAND_LINE
      value: -enc
    - op: ask ai
      definition: hive://ai_agent/cmdline-triage
      prompt: "Is the command line in the event data malicious?"
      data:
        cmd: "{{ .event.COMMAND_LINE }}"
        parent: "{{ .event.PARENT.FILE_PATH }}"
      response_schema:
        type: object
        properties:
          verdict: {type: string, enum: [malicious, suspicious, benign]}
          confidence: {type: number}
          reason: {type: string}
        required: [verdict, confidence, reason]
      max_tokens: 512
      timeout: 20
      cache_ttl: 3600
      metadata_rules:
        op: is
        path: verdict
        value: malicious
respond:
  - action: report
    name: ai-flagged-encoded-powershell
```

Create an enabled `ai_agent` record named `cmdline-triage` with a system `prompt`, a provider/model and credentials, for example an `anthropic_secret: hive://secret/llm-key` reference. Never put an API key in a detection rule. See [AI agent definitions](../9-ai-sessions/dr-sessions.md#ai-agent-record-fields).

A record whose Anthropic credentials use [Workload Identity Federation](../9-ai-sessions/workload-identity-federation.md#use-wif-with-the-ask-ai-operator) (`auth: federation`) works too, with no API key at all. LimaCharlie exchanges the organization's identity for a short-lived Anthropic access token, keeps it, and renews it in the background before it expires, so an `ask ai` evaluation does not wait for a token exchange. Only the first evaluation after a record is first used (or after a long idle period) waits for one exchange, within the rule's `timeout`.

When the record sets no `model`, `ask ai` uses a small default for the provider: `claude-haiku-4-5-20251001` for Anthropic, with an API key or federation (the Bedrock and Vertex equivalents when the record routes through them), `gpt-4.1-mini` for OpenAI, `gemini-3.5-flash-lite` for Google and `openai/gpt-4.1-mini` for OpenRouter. Decision questions have their own default, described below. The record does not need `lc_api_key_secret`, because `ask ai` makes no tool calls.

For a complete walkthrough on email, see [AI Triage with `ask ai`](../email-security/ask-ai-triage.md).

| Parameter | Required | Meaning |
|-----------|----------|---------|
| `definition` | Yes | Literal `hive://ai_agent/<name>` reference. The name uses ASCII letters, digits, underscores, hyphens or dots; paths, percent encoding, `..` and a standalone `.` are rejected. Inline credentials and templated definitions are unsupported. |
| `prompt` | No | User prompt, evaluated as a template against the event. |
| `data` | No | Dictionary of event extraction mappings, with the same semantics as `start ai agent`. A value with `{{ }}` is a template. A plain string is a [GJSON](https://github.com/tidwall/gjson/blob/master/SYNTAX.md) path into the event, which keeps lists and objects intact: `event.auth` passes an object, and `event.links.#.href_url.raw` passes one value per list element. Fields the event does not have are left out. Templates are less forgiving: a template on a missing field renders as the text `<no value>`, and a template that reaches through a list, such as `{{ .event.items.name }}` when `items` is a list, fails the whole mapping and the operator produces an error. Rule keys override the record's extracted keys. This is where event fields belong: the platform marks `data` as untrusted for the model and does not mark `prompt`. |
| `questions` | No | List of typed decision questions. Mutually exclusive with `response_schema` and rule-level `max_tokens`; see [Decision questions](#decision-questions). |
| `response_schema` | No | JSON Schema dictionary for structured output, passed through the provider's native structured-output API. Use a schema supported by your selected model/provider. |
| `max_tokens` | No | Integer output token limit, 1–32768. Overrides the record's `max_tokens`; otherwise the record or service default (512) applies. |
| `timeout` | No | Integer seconds, 1–60. Default: 20. Bounds the request, including a wait for an identical in-flight request. |
| `cache_ttl` | No | Integer seconds, 0–86400. Default: 3600. Set 0 to disable response caching. |
| `metadata_rules` | No | Detection logic evaluated against the response metadata. Omit to match any successful call. |

Schemas must be self-contained and are limited to 16 KiB, 256 JSON nodes and 16 levels of nesting. External references cannot fetch network or file resources. Responses are validated against the original schema even when provider-specific structured-output grammars need a transformed version. A schema outside these limits is not rejected when the rule is saved; it produces an operator error when `ask ai` is evaluated.

The model writes a structured answer one field at a time, and the order of the fields affects the answer. Rule dictionaries do not keep key order, so the order you write `properties` in is ignored. Properties are sent in the order of the schema's `required` list, then any optional properties in alphabetical order. Nested objects follow their own `required` list the same way. List `required` in the order you want the fields written, for example a summary or explanation before a list of supporting details.

For calls without `questions`, the record's `prompt` supplies the system message. The rule's rendered `prompt` and the merged extracted data supply the user message. The data is appended as a block marked as untrusted, with random BEGIN and END markers and an instruction not to follow what is inside. See [Untrusted event data](../9-ai-sessions/dr-sessions.md#untrusted-event-data). The model is instructed to return a single JSON object. The operator makes no tool calls and starts no agent session.

For calls without `questions`, if the answer parses as a JSON object, that object is the metadata. Without `response_schema`, other answers become `{"text": "<answer>"}`, which you can inspect at `path: text`. With a schema, non-object or schema-invalid answers produce an operator error and no match. Metadata paths are relative to this object, so use `verdict`, rather than `event/verdict`. On a match, the answer is attached to the detection's `mtd` under `ai_agent_<name>`, like lookup metadata. Answers are bounded to 64 KiB; oversized replies produce an operator error. A reply that the provider cuts off at the output token limit, or that the model refuses, is treated as incomplete and also produces an operator error, so set `max_tokens` high enough for the complete answer. A nested metadata operator can contribute its own metadata using the same behavior as `lookup`.

With `metadata_rules`, the operator matches only when the call succeeds **and** the metadata rule matches. Without it, any successful call matches; that does not itself establish whether an event is malicious. `not: true` reverses a successful match decision. A timeout, provider/authentication error, unavailable definition, saturation or resource ACL refusal produces an operator error and no match, including with `not: true`.

Records that use federation add three errors. `ask ai: federation denied (HTTP 403)` (or 400/422) means LimaCharlie or Anthropic refused the token exchange: the organization is not eligible, or the Anthropic federation rule does not match (the Claude Console's authentication history shows why). `ask ai: federation unavailable` means the exchange could not be completed at that moment. `ask ai: federation pending` means the rule's `timeout` passed while the first exchange for the record was still running; the exchange finishes in the background and later evaluations use its token. A refusal is remembered for 60 seconds and an unavailability for 10 seconds, so a misconfigured record produces errors without an exchange per event. Three provider, authentication or federation failures in a row (refusals or unavailabilities included) pause that record's `ask ai` calls in the organization for 30 seconds, and those calls fail with `ask ai: circuit open` meanwhile; `federation pending` never counts toward that pause.

Treat event fields as untrusted input: they can contain instructions designed to influence the model. Put them in `data`, which the platform marks as untrusted, and not in `prompt` with `{{ }}`, which it does not. This lowers the risk of prompt injection and does not remove it. Keep classification instructions in the system prompt, combine model decisions with deterministic predicates, and validate behavior before using AI verdicts to trigger automated response actions.

**Latency and cost:** `and` evaluates rules in order and short-circuits. Put `ask ai` last, after event type, platform and literal-field filters. An uncached evaluation waits for the model and consumes provider tokens. Keep the output limit as small as the complete answer allows and extract only the data the model needs. Response caching is bounded and scoped to the organization and the effective request, including the agent definition; it is an optimization, so even within the TTL an evicted entry or another service instance can make a new call. Setting `cache_ttl: 0` increases calls and cost. In-flight limits fail fast instead of queueing excess calls.

Event data is sent to the configured provider. The same resource ACL egress restrictions as `start ai agent` apply, including data in the prompt and extraction mappings. On an event from a sensor tagged `acl:<scope>`, the operator produces an error and no match unless the rule's `acl_scopes` lists every scope on the sensor; see [Resource ACLs: D&R rules](../7-administration/access/resource-acls.md#dr-rules). Keep API credentials in [Hive Secrets](../7-administration/config-hive/secrets.md).

**Testing and supported contexts:** saving a valid rule does not call the model. Save-time `tests:` and historical replay have no AI callback; when evaluation reaches `ask ai`, they report `ask ai is not supported in this context`. A test that short-circuits before `ask ai` can still validate earlier filters. Test the AI verdict on live events in a controlled organization. Mail signal and cloud posture policy rules reject this operator when saved.

#### Using the answer in the response

The answer is attached to the detection under `mtd.ai_agent_<name>`. Response templates read it from there:

- In a `report` action's `detect_data` and `metadata`, the template context is the detection, so write `{{ .mtd.ai_agent_<name>.<field> }}`. The original event is at `.detect.event`.
- An `extension request` is built from the event unless it sets `based on report: true`. With it, the request is built from the detection the preceding `report` made, so the same `.mtd.ai_agent_<name>.<field>` paths work.
- The report's `name` is templated against the event, so it cannot include the answer.

Name the `ai_agent` record with letters, digits and underscores. Go templates cannot read a field name that contains a hyphen, so `{{ .mtd.ai_agent_cmdline-triage.verdict }}` fails. A record named `cmdline_triage` gives `{{ .mtd.ai_agent_cmdline_triage.verdict }}`.

```yaml
respond:
  - action: report
    name: ai-classified-command
    detect_data:
      ai_verdict: '{{ .mtd.ai_agent_cmdline_triage.verdict }}'
      ai_reason: '{{ .mtd.ai_agent_cmdline_triage.reason }}'
  - action: extension request
    based on report: true
    extension name: ext-example
    extension action: record_verdict
    extension request:
      sid: '{{ .detect.routing.sid }}'
      verdict: '{{ .mtd.ai_agent_cmdline_triage.verdict }}'
```

#### Decision questions

Use `questions` when you need a probability that a condition holds, a choice from a fixed set, or a score against ordered levels. Use `response_schema` when you need a custom JSON object, such as extracted fields or a written explanation. All questions evaluate the same input: the record prompt, rendered rule prompt and extracted event data.

Today, only OpenAI API-key agents support questions. Set `provider: openai` with API-key credentials in the enabled `ai_agent` record; Azure OpenAI is unsupported. The default model for questions is `gpt-6-luna`; an explicit model in the record takes precedence and is sent to the decision API as-is, so leave `model` unset (or set a decision-capable model) on agents used with questions. A model the decision API does not accept fails the evaluation with a provider request error. Other providers fail the evaluation before making a provider request and produce no match, including with `not: true`. The question format is provider-neutral, so support for other providers can be added without changing rules.

```yaml
detect:
  event: NEW_PROCESS
  op: and
  rules:
    - op: contains
      path: event/COMMAND_LINE
      value: https://
    - op: ask ai
      definition: hive://ai_agent/cmdline-triage
      prompt: "Assess the command in the event data."
      data:
        command: "{{ .event.COMMAND_LINE }}"
      questions:
        - name: malicious
          type: predicate
          instructions: The command downloads and executes a remote payload.
        - name: category
          type: choice
          instructions: The most likely intent of the command.
          choices:
            - benign
            - value: remote access
              description: Installs or opens remote control of the host.
        - name: severity
          type: score
          instructions: The impact if the command is malicious.
          levels: [low, medium, high]
      metadata_rules:
        op: and
        rules:
          - op: is greater than
            path: malicious/probability
            value: 0.8
          - op: is greater than
            path: category/probabilities/remote access
            value: 0.7
respond:
  - action: report
    name: ai-flagged-remote-payload
```

| Parameter | Meaning and limits |
|-----------|--------------------|
| `questions` | 1–32 questions. Cannot be combined with `response_schema` or rule-level `max_tokens`. The record's `max_tokens` is not sent to the decision API. |
| `name` | Required, unique within the rule: 1–64 ASCII letters, digits, underscores or hyphens. Identifies the answer in metadata. |
| `type` | Required: `predicate`, `choice` or `score`. |
| `instructions` | Required, non-empty text, at most 4 KiB per question. Describes the condition, category or rating to evaluate. |
| `choices` | Required for `choice` only: 2–64 unique values, each a string or a dictionary with `value` and an optional `description`. |
| `levels` | Required for `score` only: 2–16 unique labels ordered lowest first, each a string or a dictionary with `label` and an optional `description`. |
| `value` / `label` | 1–128 ASCII letters, digits, underscores, dots, colons, hyphens or single spaces between words, starting with a letter or digit. Leading, trailing and consecutive spaces are rejected. |
| `description` | Optional text for a choice or level, at most 1 KiB. |

Quote YAML values such as `"yes"`, `"no"` and `"1"` so they remain strings rather than booleans or numbers. A predicate has no `choices` or `levels`. Invalid question definitions are rejected when saving the rule.

The normalized metadata has one entry per question name. For example:

```yaml
malicious: {type: predicate, probability: 0.93}
category:
  type: choice
  choice: remote access
  confidence: 0.81
  probabilities: {benign: 0.19, remote access: 0.81}
severity:
  type: score
  score: 1.6
  confidence: 0.67
  probabilities: {low: 0.07, medium: 0.26, high: 0.67}
```

Probabilities and confidence range from 0 to 1. A score is the probability-weighted average of 0-based level indices, so it can fall between levels. Metadata paths are relative to this object, including values containing spaces, as in `category/probabilities/remote access`. On a match, the object appears in the detection's `mtd` under `ai_agent_<name>`, where `<name>` is the agent record name. If the model refuses any question, or an answer is missing or has an invalid type or field value, the entire evaluation errors and produces no match, including with `not: true`.

### pivot

Asks the organization's [Entities](../cloud-security/entity-pivot.md) for one value about an identifier in the event, and matches when at least one value is found. Requires Cloud Security.

```yaml
op: pivot
path: routing/sid
from: sensor_id
to: owner.email
name: owner
metadata_rules:
  op: matches
  re: '@example\.com$'
  path: values/?
```

| Parameter | Required | Meaning |
|-----------|----------|---------|
| `path` | Yes | Where the identifier is read in the event. If it yields several values, each is pivoted and the answers are merged. More than 16 distinct values cannot be answered. |
| `from` | Yes | Literal identifier type of the value at `path`, such as `sensor_id`, `hostname`, `email` or `ip`. `username` is not accepted. |
| `to` | Yes | Literal value to return, such as `entity`, `name`, an identifier type, `owner.<identifier type>` or `owned.<identifier type>`. |
| `name` | No | Names the result in the detection's metadata: 1 to 64 letters, digits or underscores. |
| `metadata_rules` | No | Detection logic evaluated against the result. Omit to match on any answer. |

The operator does not match when no value is found. On a match, the result is attached to the detection's `mtd` under `pivot_<from>_<to>`, or `pivot_<name>` when `name` is set, with non-alphanumeric characters replaced by `_`. The result is `{values: [...], count: n, truncated: bool, approximate: bool}`, and `metadata_rules` paths are relative to it, for example `count` or `values/?`. Two `pivot` operators in one rule that would write the same key are refused when the rule is saved; give each a distinct `name`.

`from: ip` is an address pivot: it answers which sensors reported an address in about the last two hours, and the answer is always `approximate`. It cannot be placed under `not: true`, on itself or on an enclosing operator.

Saving a rule that contains a pivot needs `cloudsec.get` in addition to `dr.set`. Put `pivot` after cheaper conditions in an `and`, because each new lookup counts against an organization budget. In Replay, an event whose evaluation reaches a pivot is counted as not evaluated. A rule's own `tests` cannot reach a pivot: such a rule is refused when it is saved.

See [Pivots in Rules and Outputs](../cloud-security/rule-pivots.md) for the vocabulary, address pivots, permissions, behavior when a pivot cannot be answered, and examples.

### domain age

Matches when a domain found in the event was registered recently. The age comes from LimaCharlie's domain intelligence: the registry's registration date when it is known, otherwise an estimate from the day the domain first appeared in its top-level domain's zone.

```yaml
event: DNS_REQUEST
op: domain age
path: event/DOMAIN_NAME
younger than: 14
```

| Parameter | Required | Meaning |
|-----------|----------|---------|
| `path` | Yes | Where the domain is read in the event. It can hold a hostname, a URL or an email address, and may be a string or a list of strings. Values that are not strings are ignored. |
| `younger than` | Yes | Whole number of days, from 1 to 36500. |

Each value is reduced to its registered domain (for example `login.example.co.uk` becomes `example.co.uk`). Only the first 16 distinct values at `path` are looked up (sorted alphabetically when there are more), so a value past that limit never matches.

The operator matches when at least one value has a known age that is below `younger than`, using the best estimate of the age:

| Evidence (`age_source`) | Used for the age | Can match |
|-------------------------|------------------|-----------|
| `rdap` | Exact registration date from the registry. | Yes |
| `zone_first_seen` | Estimate from the day the domain first appeared in its zone. | Yes |
| `zone_readded` | Estimate from the day the domain re-appeared in its zone after being removed. | Yes |
| `zone_baseline` | The domain was already in the zone when tracking began, so only a minimum age is known. | No |
| `absent_from_fresh_zone` | The domain is missing from the latest zone file. This does not prove the domain is unregistered: a registered domain with no name servers is also missing. | No |

An unknown age never matches. If the domain cannot be placed (not a domain, no evidence yet, or the lookup timed out or failed), the operator does not match, and with `not: true` it matches: the rule means "not known to be young", never "old". Do not use `not: true` to mean "known to be old".

The operator accepts no `case sensitive`, `file name` or `sub domain` modifier.

[Replay](../5-integrations/services/replay.md) does not look up domain ages. An event whose evaluation reaches the operator is not a match there, also under `not: true`, and the response stats count it in `events_domain_age_not_evaluated`.

On a match, the result for the youngest matching value is attached to the detection's `mtd` under `domain_age`, where `mtd` is available to report templates:

| Field | Meaning |
|-------|---------|
| `domain` | The registered domain. |
| `age_source` | The evidence kind, from the table above. |
| `age_days` | The best estimate of the age, in days. |
| `min_days` | The minimum known age, in days. |
| `registered_at` | The registration time (RFC 3339), only present for `rdap`. |

Two `domain age` operators matching in the same rule write the same key, and the later one wins.

Example: detect a Windows host that looks up a domain registered in the last week, and report how young the domain is.

```yaml
detect:
  event: DNS_REQUEST
  op: and
  rules:
    - op: is windows
    - op: domain age
      path: event/DOMAIN_NAME
      younger than: 7
respond:
  - action: report
    name: Recently registered domain
    metadata:
      domain: '{{ .mtd.domain_age.domain }}'
      age_days: '{{ .mtd.domain_age.age_days }}'
```

### scope

In some cases, you may want to limit the scope of the matching and the `path` you use to be within a specific part of the event. The `scope` operator allows you to do just that, reset the root of the `event/` in paths to be a sub-path of the event.

This comes in as very useful for example when you want to test multiple values of a connection in a `NETWORK_CONNECTIONS` event but always on a per-connection. If you  were to do a rule like:

```yaml
event: NETWORK_CONNECTIONS
op: and
rules:
  - op: starts with
    path: event/NETWORK_ACTIVITY/?/SOURCE/IP_ADDRESS
    value: '10.'
  - op: is
    path: event/NETWORK_ACTIVITY/?/DESTINATION/PORT
    value: 445
```

you would hit on events where *any* connection has a source IP prefix of `10.` and *any* connection has a destination port of `445`. Obviously this is not what we had in mind, we wanted to know if a *single* connection has those two characteristics.

The solution is to use the `scope` operator. The `path` in the operator will become the new `event/` root path in all operators found under the `rule`. So the above would become

Example:

```yaml
event: NETWORK_CONNECTIONS
op: scope
path: event/NETWORK_ACTIVITY/
rule:
  op: and
  rules:
    - op: starts with
      path: event/SOURCE/IP_ADDRESS
      value: '10.'
    - op: is
      path: event/DESTINATION/PORT
      value: 445
```

`scope` stops at the first element that matches. The detection still contains the whole event, not only that element, and does not say which element matched. Templates in the response also see the whole event.

### cidr

The `cidr` checks if an IP address at the path is contained within a given
[CIDR network mask](https://en.wikipedia.org/wiki/Classless_Inter-Domain_Routing).

Example rule:

```yaml
event: NETWORK_CONNECTIONS
op: cidr
path: event/NETWORK_ACTIVITY/SOURCE/IP_ADDRESS
cidr: 10.16.1.0/24
```

### is private address

The `is private address` operator checks if an IP address at the path is a private/non-routable address. Supports both IPv4 and IPv6.

**IPv4 ranges matched:**

| Range | Description | RFC |
|-------|-------------|-----|
| `10.0.0.0/8` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `172.16.0.0/12` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `192.168.0.0/16` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `100.64.0.0/10` | CGNAT/Shared Address Space | [RFC 6598](https://datatracker.ietf.org/doc/html/rfc6598) |

**IPv6 ranges matched:**

| Range | Description | RFC |
|-------|-------------|-----|
| `fc00::/7` | Unique Local Address (ULA) | [RFC 4193](https://datatracker.ietf.org/doc/html/rfc4193) |

Note: This operator does **not** match loopback (`127.0.0.0/8`, `::1`) or link-local (`169.254.0.0/16`, `fe80::/10`) addresses. Use `cidr` if you need to match those specifically.

Example rule:

```yaml
event: NETWORK_CONNECTIONS
op: is private address
path: event/NETWORK_ACTIVITY/SOURCE/IP_ADDRESS
```

### is private ipv4 address

The `is private ipv4 address` operator checks if an IP address at the path is a private IPv4 address. Returns false for IPv6 addresses.

**Ranges matched:**

| Range | Description | RFC |
|-------|-------------|-----|
| `10.0.0.0/8` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `172.16.0.0/12` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `192.168.0.0/16` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `100.64.0.0/10` | CGNAT/Shared Address Space | [RFC 6598](https://datatracker.ietf.org/doc/html/rfc6598) |

Example rule:

```yaml
event: NETWORK_CONNECTIONS
op: is private ipv4 address
path: event/NETWORK_ACTIVITY/SOURCE/IP_ADDRESS
```

### is private ipv6 address

The `is private ipv6 address` operator checks if an IP address at the path is a private IPv6 address (ULA). Returns false for IPv4 addresses.

**Ranges matched:**

| Range | Description | RFC |
|-------|-------------|-----|
| `fc00::/7` | Unique Local Address (ULA) | [RFC 4193](https://datatracker.ietf.org/doc/html/rfc4193) |

Example rule:

```yaml
event: NETWORK_CONNECTIONS
op: is private ipv6 address
path: event/NETWORK_ACTIVITY/SOURCE/IP_ADDRESS
```

### is public address

The `is public address` operator checks if an IP address at the path is a publicly routable unicast address. Supports both IPv4 and IPv6.

**IPv4 ranges excluded (will NOT match as public):**

| Range | Description | RFC |
|-------|-------------|-----|
| `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `100.64.0.0/10` | CGNAT/Shared Address Space | [RFC 6598](https://datatracker.ietf.org/doc/html/rfc6598) |
| `127.0.0.0/8` | Loopback | [RFC 1122](https://datatracker.ietf.org/doc/html/rfc1122) |
| `169.254.0.0/16` | Link-Local | [RFC 3927](https://datatracker.ietf.org/doc/html/rfc3927) |
| `224.0.0.0/4` | Multicast | [RFC 5771](https://datatracker.ietf.org/doc/html/rfc5771) |
| `0.0.0.0` | Unspecified | [RFC 1122](https://datatracker.ietf.org/doc/html/rfc1122) |

**IPv6 ranges excluded (will NOT match as public):**

| Range | Description | RFC |
|-------|-------------|-----|
| `fc00::/7` | Unique Local Address (ULA) | [RFC 4193](https://datatracker.ietf.org/doc/html/rfc4193) |
| `::1` | Loopback | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |
| `fe80::/10` | Link-Local | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |
| `ff00::/8` | Multicast | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |
| `fec0::/10` | Site-Local (deprecated) | [RFC 3879](https://datatracker.ietf.org/doc/html/rfc3879) |
| `::` | Unspecified | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |

Example rule:

```yaml
event: NETWORK_CONNECTIONS
op: is public address
path: event/NETWORK_ACTIVITY/SOURCE/IP_ADDRESS
```

### is public ipv4 address

The `is public ipv4 address` operator checks if an IP address at the path is a publicly routable IPv4 address. Returns false for IPv6 addresses.

**Ranges excluded (will NOT match as public):**

| Range | Description | RFC |
|-------|-------------|-----|
| `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Private | [RFC 1918](https://datatracker.ietf.org/doc/html/rfc1918) |
| `100.64.0.0/10` | CGNAT/Shared Address Space | [RFC 6598](https://datatracker.ietf.org/doc/html/rfc6598) |
| `127.0.0.0/8` | Loopback | [RFC 1122](https://datatracker.ietf.org/doc/html/rfc1122) |
| `169.254.0.0/16` | Link-Local | [RFC 3927](https://datatracker.ietf.org/doc/html/rfc3927) |
| `224.0.0.0/4` | Multicast | [RFC 5771](https://datatracker.ietf.org/doc/html/rfc5771) |
| `0.0.0.0` | Unspecified | [RFC 1122](https://datatracker.ietf.org/doc/html/rfc1122) |

Example rule:

```yaml
event: NETWORK_CONNECTIONS
op: is public ipv4 address
path: event/NETWORK_ACTIVITY/SOURCE/IP_ADDRESS
```

### is public ipv6 address

The `is public ipv6 address` operator checks if an IP address at the path is a publicly routable IPv6 address. Returns false for IPv4 addresses.

**Ranges excluded (will NOT match as public):**

| Range | Description | RFC |
|-------|-------------|-----|
| `fc00::/7` | Unique Local Address (ULA) | [RFC 4193](https://datatracker.ietf.org/doc/html/rfc4193) |
| `::1` | Loopback | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |
| `fe80::/10` | Link-Local | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |
| `ff00::/8` | Multicast | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |
| `fec0::/10` | Site-Local (deprecated) | [RFC 3879](https://datatracker.ietf.org/doc/html/rfc3879) |
| `::` | Unspecified | [RFC 4291](https://datatracker.ietf.org/doc/html/rfc4291) |

Example rule:

```yaml
event: NETWORK_CONNECTIONS
op: is public ipv6 address
path: event/NETWORK_ACTIVITY/SOURCE/IP_ADDRESS
```

## Transforms

Transforms are transformations applied to the value being evaluated in an event, prior to the evaluation.

### file name

Sample: `file name: true`

The `file name` transform takes a `path` and replaces it with the file name component of the `path`. This means that a `path` of `c:\windows\system32\wininet.dll` will become `wininet.dll`.

### sub domain

Sample: `sub domain: "-2:"`

The `sub domain` extracts specific components from a domain name. The value of `sub domain` is in [slice notation](https://stackoverflow.com/questions/509211/understanding-slice-notation). It looks like `startIndex:endIndex`, where the index is 0-based and indicates which parts of the domain to keep.

Some examples:

- `0:2` means the first 2 components of the domain: `aa.bb` for `aa.bb.cc.dd`.
- `-1` means the last component of the domain: `cc` for `aa.bb.cc`.
- `1:` means all components starting at 1: `bb.cc` for `aa.bb.cc`.
- `:` means to test the operator to every component individually.

### is older than

Test if a value in event at the `"path": <>` parameter, assumed to be either a second-based epoch or a millisecond-based epoch is older than a number of seconds as specified by the `seconds` parameter, centered in time at "now" during evaluation.

Example rule:

```yaml
event: login-attempt
op: is older than
path: routing/event_time
seconds: 3600
```

where the example above would match on a `login-attempt` event that occurred more than 1h ago.

## Times

All operators support an optional parameter named `times`. When specified, it must contain a list of Time Descriptors when the accompanying operator is valid. Your rule can mix-and-match multiple Time Descriptors as part of a single rule on per-operator basis.

Here's an example rule that matches a Chrome process starting between 11PM and 5AM, Monday through Friday, Pacific Time:

```yaml
event: NEW_PROCESS
op: ends with
path: event/FILE_PATH
value: chrome.exe
case sensitive: false
times:
  - day_of_week_start: 2     # 1 - 7 (1 = Sunday, 7 = Saturday)
    day_of_week_end: 6       # 1 - 7 (1 = Sunday, 7 = Saturday)
    time_of_day_start: 2200  # 0 - 2359
    time_of_day_end: 2359    # 0 - 2359
    tz: America/Los_Angeles  # time zone
  - day_of_week_start: 2
    day_of_week_end: 6
    time_of_day_start: 0
    time_of_day_end: 500
    tz: America/Los_Angeles
```

### Time Zone

The `tz` should match a TZ database name from the [Time Zones Database](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones).

## Value Modifiers

Several operators (`is`, `contains`, `starts with`, `ends with`, `is greater than`, `is lower than`) support special syntax in the `value` parameter to dynamically resolve values at evaluation time.

### Lookbacks

Use `<<path>>` to compare against a value from elsewhere in the same event:

```yaml
op: is
path: event/DESTINATION/IP_ADDRESS
value: <<event/SOURCE/IP_ADDRESS>>
```

### Sensor Variables

Use `[[variable_name]]` to compare against values stored in a [sensor variable](../3-detection-response/sensor-variables.md). Variables are set using the [`add var` response action](response-actions.md#add-var-del-var) and can hold multiple values. The operator checks if the value at `path` matches **any** value in the variable.

```yaml
op: is
path: event/FILE_PATH
value: '[[known-good-processes]]'
```

If the variable is empty or does not exist, the operator returns `false`. Combined with `not: true`, this allows rules to fire only when a variable is not set. See [Sensor Variables](../3-detection-response/sensor-variables.md) for detailed usage and examples.

---

## See Also

- [D&R Rules Overview](../3-detection-response/index.md)
- [Response Actions](response-actions.md)
- [Sensor Variables](../3-detection-response/sensor-variables.md)
- [Writing Rules](../3-detection-response/tutorials/writing-testing-rules.md)
