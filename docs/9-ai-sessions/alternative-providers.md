# Alternative AI Providers

By default, AI Sessions connects to Claude through Anthropic's API using your Anthropic API key. You can also route Claude requests through **Amazon Bedrock** or **Google Cloud Vertex AI**.

This is useful when:

- Your organization already has an AWS or GCP agreement that includes Claude access
- You want to choose the cloud region used for AI requests (check the model's inference routing separately)
- You want to consolidate billing through your existing cloud account

This page is about running **Claude** through your cloud agreement. To run user sessions on other vendors' models (OpenAI, Google Gemini, OpenRouter), see [AI Providers](providers.md).

## Where to configure

Both providers can be configured at two scopes:

- **Org-scoped (D&R rules and integrations).** The `bedrock:` / `vertex:` blocks on an `ai_agent` Hive record, or directly in the body of [`POST /v1/api/sessions`](api-reference.md#create-organization-session). This page is primarily about that path.
- **User-scoped (per-user BYOK sessions).** The same provider blocks, posted to `POST /v1/auth/claude/bedrock` and `POST /v1/auth/claude/vertex`. See [User AI Sessions, Step 2: Store AI Provider Credentials](user-sessions.md#step-2-store-ai-provider-credentials) for the user-side flow. The IAM, region, and model ID guidance in the rest of this page applies to that path as well. Only the credential entry mechanism differs.

## Two configuration formats

There are two ways to point a session at Bedrock or Vertex:

1. **Structured provider blocks** — a top-level `bedrock:` or `vertex:` block. The block is validated and applied on every launch path: a direct call to [`POST /v1/api/sessions`](api-reference.md#create-organization-session), and sessions launched from an `ai_agent` Hive record (D&R rules, [UI actions](ui-actions.md), `ai start-session --definition`). The runner translates it into the correct environment variables for the Claude subprocess. **This is the recommended form.**
2. **Manual environment variables** — set `CLAUDE_CODE_USE_BEDROCK` / `CLAUDE_CODE_USE_VERTEX` and the corresponding cloud-provider variables under the profile's `environment:` map. This is the original mechanism and still works, but the structured blocks above supersede it.

Pick exactly one credential source per session: `anthropic_secret`, the `bedrock:` block, or the `vertex:` block. They are mutually exclusive — a session cannot mix providers, and the schema rejects a record that sets more than one.

!!! warning "Records created before the mutual-exclusion rule"
    Older `ai_agent` records could be saved with `anthropic_secret` **and** a `bedrock:` or `vertex:` block at the same time. On those records `anthropic_secret` takes precedence and the session runs against Anthropic's API — with no error to tell you it happened. The precedence is deliberate: it keeps an existing record from silently changing provider. If you have records predating the rule that are meant to run on Bedrock or Vertex, remove `anthropic_secret` from any record that also carries a provider block.

## Amazon Bedrock

[Amazon Bedrock](https://aws.amazon.com/bedrock/) provides access to Claude models through AWS infrastructure.

### Required AWS setup

#### IAM permissions

The AWS credentials must have permissions to invoke Claude models via Bedrock. This example permits direct foundation-model invocation; restrict the region and model to those you intend to use:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": "arn:aws:bedrock:*::foundation-model/anthropic.*"
    }
  ]
}
```

If you use an inference profile, this foundation-model policy alone is insufficient. Also authorize the selected `inference-profile` or `application-inference-profile` ARN and the foundation model in every destination region. Follow AWS's [inference-profile IAM prerequisites](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-prereq.html); organization policies must also permit the required regions.

Complete the [Bedrock model-access prerequisites](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html), including Anthropic's first-time use-case submission, and confirm that the model is available to your AWS account in the selected region.

#### Model IDs

Use the exact Bedrock model ID or inference-profile ID/ARN available in your AWS account and source region. Set it in the session profile's **Model** field (or `model` on an `ai_agent` record). Do not assume an Anthropic API ID or a short alias such as `sonnet` selects the intended Bedrock routing.

- **In-region model ID**, for a model supporting direct invocation in that region: for example, `anthropic.claude-sonnet-5-5` in London (`eu-west-2`).
- **Geographic cross-region inference profile**: for example, `eu.anthropic.claude-sonnet-5-5`. Requests can be processed in multiple regions in the profile's geography.
- **Global cross-region inference profile**: a `global.` profile can route outside your geography.
- **Application inference profile ARN**: use the ARN provided by AWS and check its underlying model or cross-region profile.

Not every model has the same suffix or inference options. Check the current [Bedrock model catalog](https://docs.aws.amazon.com/bedrock/latest/userguide/models-supported.html) and the selected model's regional availability instead of constructing an ID from a pattern.

#### Default Opus model on Bedrock

Claude Opus 5.6 is not offered on Bedrock in every region, and your AWS account must have data retention turned on to use it. On Bedrock, the Opus defaults therefore differ from Anthropic's API:

| Model setting | AWS Region | Model that runs |
|---|---|---|
| SOC Bot with no model | Any | Claude Opus 5.5 |
| `opus`, or no model outside SOC Bots | `eu-*` and `ap-*` | Claude Opus 5.5 |
| `opus`, or no model outside SOC Bots | All others | Claude Opus 5.6, or an older Opus if your account cannot use it |

To run one specific model, set its exact Bedrock ID. An exact ID never falls back to another model: if your account cannot use it, the session fails.

### UK / London setup

Use `eu-west-2` for **AWS Region**. LimaCharlie accepts this region for both user credentials and organization agent configuration; no separate UK provider or endpoint field is needed.

For example, AWS lists `anthropic.claude-sonnet-5-5` for direct in-region inference through Bedrock Runtime in London. See the [AWS model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-5.html) for current availability and account prerequisites.

**For SOC Bots**, use the [Bedrock routing selector](soc-bots.md#bedrock-routing) in **Advanced configuration**. For example, select **In-region (eu-west-2)** for Opus 5.5 and check that **Model** shows `anthropic.claude-opus-5-5`. A plain name such as `claude-opus-5-5` can select a cross-region profile even when your environment overrides name in-region models.

For **AI Terminal sessions**, choose the model in a profile.

1. In AI Sessions' Claude credential setup, choose **AWS Bedrock**. Enter `eu-west-2` and either an access-key pair (plus a session token for temporary credentials) or a Bedrock API key.
2. Create or edit an AI Sessions profile. Keep the provider as **Anthropic (default)** and set **Model** to the exact Bedrock ID, for example `anthropic.claude-sonnet-5-5` for the London in-region option.
3. Select that profile when starting a new session. Saving credentials alone does not change an existing profile's model or a running session.

For an organization agent, choose **Anthropic Claude** as the provider and **AWS Bedrock** as the authentication method, then enter the same region and model. Use secret references for credentials. The structured Hive example below also works with `region: eu-west-2` and `model: anthropic.claude-sonnet-5-5`.

!!! warning "London endpoint is not a UK-only residency guarantee"
    `region: eu-west-2` chooses the AWS endpoint. An `eu.` or `global.` inference profile can still process requests outside the UK. For UK-only inference, choose a model supporting in-region invocation in London, pin its exact ID, review any profile environment overrides and auxiliary-model routing, and enforce the permitted models and regions in AWS IAM. See [Claude Code's Bedrock model configuration](https://code.claude.com/docs/en/amazon-bedrock#4-pin-model-versions). This configures AI inference; it does not move LimaCharlie session execution, transcripts, or organization data to the UK.

Stored temporary credentials are not an interactive AWS SSO login. Replace them before they expire; a successful credential save validates the configuration's shape, not AWS access or model availability. Start a short session with the chosen profile to verify access.

### Configuration via the `bedrock:` block

The `bedrock` block lives at the top of an `ai_agent` Hive record, alongside `prompt`. All credential fields end with `_secret` and accept either a literal value or a `hive://secret/<name>` reference.

```yaml
ai_agent:
  bedrock-investigator:
    data:
      prompt: "Investigate this detection..."
      lc_api_key_secret: hive://secret/lc-api-key
      model: us.anthropic.claude-sonnet-4-5-20250929-v1:0

      bedrock:
        region: us-east-1
        access_key_id_secret: hive://secret/aws-access-key-id
        secret_access_key_secret: hive://secret/aws-secret-access-key
        # Optional — only when using STS / SSO temporary credentials:
        session_token_secret: hive://secret/aws-session-token
    usr_mtd:
      enabled: true
```

#### `bedrock` field reference

| Field | Required | Description |
|---|---|---|
| `region` | Yes | AWS region where Bedrock is available (for example `us-east-1`, `us-west-2`, `eu-west-2` (London), `eu-central-1`, `ap-southeast-2`). Sets `AWS_REGION` on the runner. |
| `access_key_id_secret` | Conditional | AWS access key ID, or a `hive://secret/<name>` reference. Sets `AWS_ACCESS_KEY_ID`. Must be paired with `secret_access_key_secret`. |
| `secret_access_key_secret` | Conditional | AWS secret access key, or a `hive://secret/<name>` reference. Sets `AWS_SECRET_ACCESS_KEY`. Must be paired with `access_key_id_secret`. |
| `session_token_secret` | No | Temporary session token from STS or SSO, or a `hive://secret/<name>` reference. Sets `AWS_SESSION_TOKEN`. Requires the access-key pair. |
| `bearer_token_secret` | Conditional | Bedrock API bearer token, or a `hive://secret/<name>` reference. Sets `AWS_BEARER_TOKEN_BEDROCK`. Used as an alternative to the access-key pair. |

You must supply **either** `(access_key_id_secret + secret_access_key_secret)` **or** `bearer_token_secret`. The schema rejects records that set neither, and rejects setting only one of the access-key pair.

When a session launches with a `bedrock` provider block, the runner sets `CLAUDE_CODE_USE_BEDROCK=1` automatically — you do not need to add it yourself.

### Direct `SessionRequest` (API and integrations)

The same provider block is exposed on the AI Sessions `SessionRequest` type used by the org-scoped API and by integrations that build sessions programmatically. The field names drop the `_secret` suffix because the values are already-resolved literals at that point:

```json
{
  "prompt": "Investigate this detection...",
  "bedrock": {
    "region": "us-east-1",
    "access_key_id": "AKIA…",
    "secret_access_key": "…"
  },
  "profile": {
    "model": "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    "allowed_tools": ["Bash", "Read", "Grep", "Glob", "WebFetch"]
  }
}
```

For temporary credentials, also include `session_token`. To use a Bedrock API key instead, replace the access-key pair with `bearer_token`; do not copy both authentication methods into the same request.

Validation enforces exactly one of `anthropic_key`, `bedrock`, or `vertex` per request, plus the same per-block rules listed above.

### Configuration via environment variables (manual mode)

The original mechanism — setting AWS variables under the profile's `environment:` map — still works. The runner forwards every entry of `environment:` to the Claude subprocess as-is, so the cloud-provider variables get picked up there.

Prefer the structured `bedrock:` block above, including on `ai_agent` Hive records. Reach for this mode only for existing configurations that already depend on it.

```yaml
ai_agent:
  bedrock-investigator:
    data:
      prompt: "Investigate this detection..."
      anthropic_secret: hive://secret/anthropic-key  # placeholder, see note below
      lc_api_key_secret: hive://secret/lc-api-key
      model: us.anthropic.claude-sonnet-4-5-20250929-v1:0
      environment:
        CLAUDE_CODE_USE_BEDROCK: "1"
        AWS_ACCESS_KEY_ID: hive://secret/aws-access-key-id
        AWS_SECRET_ACCESS_KEY: hive://secret/aws-secret-access-key
        AWS_REGION: us-east-1
    usr_mtd:
      enabled: true
```

| Variable | Description |
|---|---|
| `CLAUDE_CODE_USE_BEDROCK` | Must be set to `1` to enable Bedrock. |
| `AWS_ACCESS_KEY_ID` | AWS access key ID with Bedrock permissions. |
| `AWS_SECRET_ACCESS_KEY` | AWS secret access key. |
| `AWS_REGION` | AWS source region where the chosen model or inference profile can be invoked. |
| `AWS_SESSION_TOKEN` | *(optional)* STS/SSO temporary session token. |
| `AWS_BEARER_TOKEN_BEDROCK` | *(optional)* Bedrock API bearer token, alternative to access keys. |

> When using the manual environment-variable form, you must still set `anthropic_secret` on the record. The record saves without it, but its sessions do not start (`no credentials configured`). Point it at a `hive://secret/<name>` containing any non-empty placeholder — the runner ignores it once `CLAUDE_CODE_USE_BEDROCK=1` is in the environment.

## Google Cloud Vertex AI

[Google Cloud Vertex AI](https://cloud.google.com/vertex-ai) provides access to Claude models through GCP. Authentication uses a service-account JSON key with the appropriate Vertex AI permissions.

### Required GCP setup

1. Enable the Vertex AI API in your project.
2. Subscribe to the Claude models you intend to use in [Vertex AI Model Garden](https://console.cloud.google.com/vertex-ai/model-garden).
3. Create a service account with at least the `roles/aiplatform.user` role (or a custom role permitting `aiplatform.endpoints.predict`).
4. Generate and download a JSON key for that service account.

### Model IDs and region

Vertex uses Claude model IDs in the form Anthropic ships them on the platform — typically `claude-<model>@<version>`, for example `claude-sonnet-4-5@20250929`. Confirm the IDs available in your project against the [Vertex Model Garden listings](https://console.cloud.google.com/vertex-ai/model-garden).

The region you set must be one that Anthropic publishes models to (commonly `global`, `us-east5`, or `europe-west1`). Cross-check with the [Anthropic on Vertex AI documentation](https://docs.anthropic.com/en/api/claude-on-vertex-ai) for current region availability.

### Configuration via the `vertex:` block

```yaml
ai_agent:
  vertex-investigator:
    data:
      prompt: "Investigate this detection..."
      lc_api_key_secret: hive://secret/lc-api-key
      model: claude-sonnet-4-5@20250929

      vertex:
        project_id: my-gcp-project
        region: us-east5
        service_account_json_secret: hive://secret/vertex-service-account
    usr_mtd:
      enabled: true
```

#### `vertex` field reference

| Field | Required | Description |
|---|---|---|
| `project_id` | Yes | GCP project ID hosting the Vertex AI subscription. Sets `ANTHROPIC_VERTEX_PROJECT_ID`. |
| `region` | Yes | Vertex region (`global`, `us-east5`, `europe-west1`, …). Sets `CLOUD_ML_REGION`. |
| `service_account_json_secret` | Yes | Full service-account JSON key contents, or a `hive://secret/<name>` reference to a secret holding the JSON. |

The runner writes the resolved service-account JSON to a per-session temporary file (mode `0600`, removed when the process exits) and points `GOOGLE_APPLICATION_CREDENTIALS` at it. It also sets `CLAUDE_CODE_USE_VERTEX=1` automatically.

> Store the entire service-account JSON in a single Hive Secret and reference it via `hive://secret/<name>`. The JSON contains a private key — never paste it as a literal into a record or D&R rule.

### Direct `SessionRequest` (API and integrations)

```json
{
  "prompt": "Investigate this detection...",
  "vertex": {
    "project_id": "my-gcp-project",
    "region": "us-east5",
    "service_account_json": "{\"type\":\"service_account\",\"project_id\":\"…\",\"private_key\":\"…\"}"
  },
  "profile": {
    "model": "claude-sonnet-4-5@20250929"
  }
}
```

`service_account_json` is the literal JSON document for the service-account key — typically the entire contents of the file you downloaded from GCP, embedded as a JSON string.

### Configuration via environment variables (manual mode)

If you must configure Vertex through the profile `environment:` map instead of the structured `vertex:` block, set the variables the runner would otherwise set on your behalf. Note that you cannot inline the service-account JSON as an environment variable — you have to mount it as a file at a known path inside the runner image and point `GOOGLE_APPLICATION_CREDENTIALS` at that path. Most users do not have a way to do that, which is why the structured `vertex:` block is the supported path — on `ai_agent` Hive records as well as on a direct `SessionRequest`.

| Variable | Description |
|---|---|
| `CLAUDE_CODE_USE_VERTEX` | Must be set to `1` to enable Vertex. |
| `ANTHROPIC_VERTEX_PROJECT_ID` | GCP project ID for the Vertex subscription. |
| `CLOUD_ML_REGION` | Vertex region. |
| `GOOGLE_APPLICATION_CREDENTIALS` | Filesystem path to the service-account JSON key. |

## Storing credentials securely

Always store cloud-provider credentials in [Hive Secrets](../7-administration/config-hive/secrets.md) and reference them via `hive://secret/<name>`. Treat the Vertex service-account JSON as a single secret (don't try to split it into multiple fields). For Bedrock, store the access key, secret key, and any session token as separate secrets.

The endpoint resolves `hive://secret/<name>` references just before sending the request to AI Sessions, so secret contents never appear in D&R rules, `argv`, or session metadata.

## Notes

- With a `bedrock` or `vertex` block you do **not** supply `anthropic_key` (direct `SessionRequest`) or `anthropic_secret` (`ai_agent` record) — the block is the credential source. A placeholder `anthropic_secret` is needed only for the manual environment-variable mode.
- Claude model availability varies by AWS region and Vertex region. Check the [Bedrock model availability page](https://docs.aws.amazon.com/bedrock/latest/userguide/models-regions.html) and [Vertex AI Model Garden](https://console.cloud.google.com/vertex-ai/model-garden) before picking a region.
- Billing for Claude usage goes through your AWS or GCP account when using these providers, not through Anthropic directly.
- The provider you choose only affects the Claude API path. LimaCharlie data, MCP servers, the LC CLI, tool execution, and session storage are unaffected.
