# Command Line Interface

The LimaCharlie CLI is installed as part of the [Python SDK](sdks/python-sdk.md) package.

```bash
pip install limacharlie
```

On Python 3.10 to 3.13, install `'limacharlie[zstd]'` instead for smaller API responses (see [Compressed Responses](#compressed-responses)).

The CLI uses a `limacharlie <noun> <verb>` command pattern. Every command supports `--help` for detailed usage and `--ai-help` for AI-optimized explanations. Run `limacharlie --help` to see all available commands.

## Authentication

Authenticating the CLI can be done in a few ways.

### Option 1 - Logging In

The simplest is to login to an Organization using an [API key](../7-administration/access/api-keys.md).

Use `limacharlie auth login` to store credentials locally. You will need an `OID` (Organization ID) and an API key, and (optionally) a `UID` (User ID), all of which you can get from the Access Management --> REST API section of the web interface.

The login interface supports named environments, or a default one used when no environment is selected.

To list available organizations:

```bash
limacharlie auth list-orgs
```

To set the default organization, pass its ID. It is saved in your credentials file, so it applies to every session:

```bash
limacharlie auth use-org YOUR_ORG_ID
```

You can also specify a `UID` (User ID) during login to use a *user* API key representing the total set of permissions that user has (see User Profile in the web interface).

### Option 2 - Environment Variables

You can use the `LC_OID` and `LC_API_KEY` and `LC_UID` environment variables to replace the values used logging in. The environment variables take priority over the credentials saved by `limacharlie auth login`.

## Compressed Responses

In `limacharlie` releases after 5.12.2, the CLI asks the API for compressed responses and decodes them transparently, so command output is unchanged. Large responses such as `limacharlie search run` result pages typically arrive several times to more than ten times smaller.

- zstd gives the smallest responses. It is used on Python 3.14 and newer, and on Python 3.10 to 3.13 when installed with `pip install 'limacharlie[zstd]'` (or `pipx install 'limacharlie[zstd]'`). Otherwise gzip is used.
- Set `LC_NO_RESPONSE_COMPRESSION=1` to turn compression off.
- A compressed response may decode to at most 1 GiB. Set `LC_MAX_DECODED_RESPONSE_BYTES=<bytes>` to change the limit, or `0` to remove it.

See [Compressed Responses](sdks/python-sdk.md#compressed-responses) in the Python SDK documentation for details.

## Docker Image

The CLI is also available as a Docker image on DockerHub (<https://hub.docker.com/r/refractionpoint/limacharlie>). Use the tag `5` for the newest version 5, or a full version such as `5.38.0`. The tag `latest` is still version 4.11.3, which takes the [v4 commands](sdks/python-sdk-v4.md), not the commands on this page.

```bash
docker run --rm -e LC_OID -e LC_API_KEY refractionpoint/limacharlie:5 auth whoami

# Using a specific version (the Docker image tag matches the CLI version)
docker run --rm -e LC_OID -e LC_API_KEY refractionpoint/limacharlie:5.38.0 auth whoami

# If you already have a credential file locally, you can mount it inside the Docker container
docker run --rm -v ${HOME}/.limacharlie.d/config.yaml:/root/.limacharlie.d/config.yaml:ro refractionpoint/limacharlie:5 auth whoami
```

## Find a command

The CLI has a command for most of what you can do in LimaCharlie. Start from the job you want to do:

```bash
# List the use cases, such as threat_response or detection_engineering
limacharlie help discover

# List the commands of one use case
limacharlie help discover --profile threat_response

# Read a concept guide. Without a name, it lists the topics
limacharlie help topic

# Read a cheat sheet. Without a name, it lists them
limacharlie help cheatsheet
```

When you know the group, add `--help` to it to list its commands, for example `limacharlie sensor --help`.

## Command index

These are the main command groups, as of version 5.38.0. Run `limacharlie --version` to see which version you have, and `limacharlie --help` for the full list.

### Account and setup

| Group | What it does | Learn more |
|-------|--------------|------------|
| `auth` | Sign in, choose an organization or environment, check who you are, and get a token | [Authentication](#authentication) |
| `config` | Show and migrate the CLI's own configuration files | `limacharlie config --help` |
| `completion` | Set up tab completion in your shell | `limacharlie completion --help` |
| `help` | Find commands, concept guides and cheat sheets | [Find a command](#find-a-command) |
| `api` | Call any API endpoint that has no command of its own | `limacharlie api --ai-help` |

### Sensors

| Group | What it does | Learn more |
|-------|--------------|------------|
| `sensor` | List, inspect, export, upgrade and delete sensors | [Selectors](../8-reference/sensor-selector-expressions.md) |
| `tag` | Add, remove and find sensor tags, on one sensor or many | [Sensor tags](../2-sensors-deployment/sensor-tags.md) |
| `task` | Send commands to endpoint agents, now or when they come back online | [Endpoint commands](../8-reference/endpoint-commands.md), [Reliable Tasking](../5-integrations/extensions/limacharlie/reliable-tasking.md) |
| `endpoint-policy` | Isolate an endpoint from the network, and seal the agent | [Endpoint commands](../8-reference/endpoint-commands.md) |
| `installation-key` | Manage the keys that enroll sensors | [Installation keys](../2-sensors-deployment/installation-keys.md) |
| `download` | Download sensor installers and adapter binaries | [Adapter deployment](../2-sensors-deployment/adapters/deployment.md) |
| `payload` | Upload, list, download and delete payloads | [Payload Manager](../5-integrations/extensions/limacharlie/payload-manager.md) |

### Data sources and outputs

| Group | What it does | Learn more |
|-------|--------------|------------|
| `cloud-adapter` | Manage the adapters that LimaCharlie runs for you | [Cloud Sensors](../7-administration/config-hive/cloud-sensors.md) |
| `external-adapter` | Manage the configuration of adapters you run yourself | [Cloud-managed adapters](../2-sensors-deployment/adapters/cloud-managed.md) |
| `usp` | Test the parsing of an adapter configuration before you deploy it | [Adapters](../2-sensors-deployment/adapters/index.md) |
| `ingestion-key` | Manage the keys that external sources use to push data | `limacharlie ingestion-key --help` |
| `output` | Manage where LimaCharlie sends your data | [Outputs](../5-integrations/outputs/index.md) |

### Search and history

| Group | What it does | Learn more |
|-------|--------------|------------|
| `search` | Validate, estimate and run LCQL queries, and manage saved queries | [Query with the CLI](../4-data-queries/query-cli.md) |
| `event` | Read the events of a sensor and walk the event tree | [Event schemas](../8-reference/event-schemas.md) |
| `detection` | List and read past detections | [Detection and response](../3-detection-response/index.md) |
| `ioc` | Look for domains, IPs, hashes and other indicators | [IOC search](../4-data-queries/ioc-search.md) |
| `stream` | Follow events, detections and audit logs live | [Streaming](#streaming) |
| `artifact` | Upload, list and download artifacts | [Artifacts](../5-integrations/extensions/limacharlie/artifact.md) |
| `audit` | Read the audit log of the organization | `limacharlie audit list --help` |
| `schema` | See which fields each event type has | [Event schemas](../8-reference/event-schemas.md) |

### Detection and response

| Group | What it does | Learn more |
|-------|--------------|------------|
| `dr` | Manage, validate and test D&R rules | [Detection and response](../3-detection-response/index.md) |
| `fp` | Manage false positive rules | [False positives](../3-detection-response/false-positives.md) |
| `replay` | Run a rule on past data | [Replay](../5-integrations/services/replay.md) |
| `case` | Work on cases | [Cases](../5-integrations/extensions/limacharlie/cases.md) |
| `feedback` | Ask a person to approve, acknowledge or answer | [Feedback](../5-integrations/extensions/limacharlie/feedback.md) |
| `playbook` | Manage playbooks | [Playbooks](../5-integrations/extensions/limacharlie/playbook.md) |
| `workflow` | Create, test, publish and inspect workflows | [Workflows](../3-detection-response/workflows/index.md) |

### Protection products

| Group | What it does | Learn more |
|-------|--------------|------------|
| `app-control` | Control which applications can run | [App Control](../5-integrations/extensions/limacharlie/app-control.md) |
| `network-control` | Manage the host firewall policies and rules | [Network Control](../5-integrations/extensions/limacharlie/network-control.md) |
| `mitigation` | Apply and revert mitigations on hosts | [Mitigations](../5-integrations/extensions/limacharlie/mitigations.md) |
| `host-posture` | Check hosts for misconfigurations, and manage the rules | [Host Posture](../5-integrations/extensions/limacharlie/host-posture.md) |
| `deception` | Manage decoys and read their hits | [Deception](../5-integrations/extensions/limacharlie/deception.md) |
| `vulnerability` | Read vulnerabilities by CVE or by host, and start a scan | [Vulnerability Reporting](../5-integrations/extensions/limacharlie/vulnerability-reporting.md) |
| `cloudsec` | Cloud Security: findings, inventory, entities and code security | [Cloud Security CLI](../cloud-security/cli.md) |
| `mailsec` | Email Security: messages, verdicts and campaigns | [Email Security CLI](../email-security/cli.md) |

### AI

| Group | What it does | Learn more |
|-------|--------------|------------|
| `ai` | Generate rules, queries and playbooks, and run AI sessions | [AI Sessions CLI](../9-ai-sessions/cli.md) |
| `ai-skill` | Manage the skills agents can fetch | [AI Skills](../9-ai-sessions/skills.md) |
| `ai-memory` | Read and edit what agents remember | [AI Memory](../9-ai-sessions/memory.md) |
| `ai-cost-model` | Manage the cost profiles used to compute AI savings | [Cost tracking](../9-ai-sessions/cost-tracking.md) |
| `sop` | Manage the procedures agents follow | [SOPs](../9-ai-sessions/sops.md) |
| `note` | Manage the organization's notes | [Organization Notes](../9-ai-sessions/org-notes.md) |

### Organization and administration

| Group | What it does | Learn more |
|-------|--------------|------------|
| `org` | Create, inspect and configure organizations | [Organization lifecycle](../7-administration/org-lifecycle.md) |
| `user` | Add and remove users, and change their permissions | [User access](../7-administration/access/user-access.md) |
| `group` | Give a team access to many organizations | [Organization groups](../7-administration/access/user-access.md#access-via-organization-groups) |
| `api-key` | Manage API keys | [API keys](../7-administration/access/api-keys.md) |
| `billing` | Read billing status, plans and invoices | [Billing options](../7-administration/billing/options.md) |
| `pricing` | See prices and estimate a monthly cost | [Pricing API](../7-administration/billing/pricing-api.md) |
| `extension` | Subscribe to extensions, configure them and send them requests | [Extensions](../5-integrations/extensions/index.md) |
| `app` | Manage apps | [Apps](../apps/index.md) |

### Configuration as code

| Group | What it does | Learn more |
|-------|--------------|------------|
| `sync` | Pull and push the configuration of an organization as YAML | [Sync](#sync-infrastructure-as-code) |
| `hive` | Read and write records in any hive | [Config Hive](../7-administration/config-hive/index.md) |
| `secret` | Manage secrets | [Secrets](../7-administration/config-hive/secrets.md) |
| `lookup` | Manage lookups | [Lookups](../7-administration/config-hive/lookups.md) |
| `arl` | Test an Authenticated Resource Locator | [ARLs](#arls) |

### Examples

A few useful commands that no other page shows:

```bash
# Export every Windows sensor, with versions, IP addresses and tags
limacharlie sensor export --selector 'plat == windows'

# Wait up to 10 minutes for a sensor to come online
limacharlie sensor wait-online --sid YOUR_SID --timeout 600

# Collect processes, services and network connections in one operation
limacharlie sensor sweep --sid YOUR_SID \
  --config '{"os_processes": true, "os_services": true, "netstat": true}'

# Read one event, then the events it caused. The atom is the event's routing/this
limacharlie event get --sid YOUR_SID --atom YOUR_ATOM
limacharlie event children --sid YOUR_SID --atom YOUR_ATOM

# Count the stored events of a sensor over the last day, by type
limacharlie event retention --sid YOUR_SID \
  --start $(date -d '1 day ago' +%s) --end $(date +%s) --detailed

# List the reliable tasks still waiting for a sensor
limacharlie task reliable-list --sid YOUR_SID

# Describe the sensors you want, and get a selector
limacharlie ai generate-selector --prompt "Windows servers tagged production"

# Get a summary of a detection
limacharlie ai summarize-detection --detection-id YOUR_DETECTION_ID

# Get an API token that lasts 4 hours, for a script
limacharlie auth get-token --hours 4

# Back up one hive as YAML, or rename a record
limacharlie hive export --hive-name dr-general > dr-general.yaml
limacharlie hive rename --hive-name lookup --key old-name --new-name new-name

# List the adapter builds you can download
limacharlie download adapter --list
```

## Commands

### Search / Query

[LimaCharlie Query Language (LCQL)](../4-data-queries/lcql-examples.md) provides a flexible, intuitive and interactive way to explore your data in LimaCharlie.

```bash
limacharlie search --help
```

### ARLs

[Authenticated Resource Locators (ARLs)](../8-reference/authentication-resource-locator.md) describe a way to specify access to a remote resource, supporting many methods, including authentication data, and all that within a single string.

ARLs can be used in the [YARA manager](../5-integrations/extensions/limacharlie/yara-manager.md) to import rules from GitHub repositories and other locations.

Testing an ARL before applying it somewhere can be helpful to shake out access or authentication errors beforehand. You can test an ARL and see what files are fetched, and their contents, by running the following command:

```bash
limacharlie arl get --url "[github,Yara-Rules/rules/email]"
```

### Streaming

Stream events, detections, or audit logs in real-time. Uses pull-mode spouts (HTTPS) or push-mode firehose listeners (TLS).

```bash
# Stream events (pull-mode via stream.limacharlie.io, works through NATs and proxies)
limacharlie stream events
limacharlie stream events --tag server

# Stream detections
limacharlie stream detections

# Stream audit logs
limacharlie stream audit
```

### Sync (Infrastructure as Code)

The `pull` command will fetch the organization configuration and write it to a local YAML file.

```bash
limacharlie sync pull --all --config-file /path/to/template.yaml --oid c82e5c17-d519-4ef5-a4ac-c454a95d31ca
```

Then `push` can upload the configuration specified in the YAML file to your organization. The `--dry-run` simulates the sync and displays the changes that would occur.

```bash
limacharlie sync push --all --dry-run --config-file /path/to/template.yaml --oid c82e5c17-d519-4ef5-a4ac-c454a95d31ca
```

All these capabilities are also supported directly by the `Configs` SDK class (`limacharlie.sdk.configs`).

The Sync functionality supports all common useful configurations. Instead of `--all`, use the type flags (`--hive-dr-general`, `--hive-fp`, `--outputs`, etc.) to control which resource types are synced. See `limacharlie sync pull --help` for all options.

`--all` includes the `secret` hive, so the pulled file holds your secrets in plain text. Do not commit it to Git. See [Backing up an organization with the CLI](../5-integrations/extensions/limacharlie/infrastructure.md#backing-up-an-organization-with-the-cli).

To understand better the config format, do a `pull` from your organization. Notice the use of the `include` statement. Using this statement you can combine multiple config files together, making it ideal for the management of complex rule sets and their versioning.

### IOC Search

Search for Indicators of Compromise (domains, IPs, file hashes, etc.) across the Insight data lake.

```bash
limacharlie ioc --help
```

See [Cross-Tenant IOC Search](../4-data-queries/ioc-search.md) for examples that search every organization you can access.

### Extensions

Manage extension subscriptions.

```bash
limacharlie extension --help
```

### Artifacts

Upload, list, and download Artifacts within LimaCharlie.

```bash
limacharlie artifact --help
```

### Replay

Perform [Replay](../5-integrations/services/replay.md) jobs from the CLI.

```bash
limacharlie replay --help
```

### Detection & Response

Manage Detection and Response rules over the CLI.

```bash
limacharlie dr --help
```

### Events & Detections

Print out to STDOUT events or detections matching the parameter.

```bash
limacharlie event --help
limacharlie detection --help
```

### List Sensors

Print out all basic sensor information for all sensors matching the [selector](../8-reference/sensor-selector-expressions.md).

```bash
limacharlie sensor list --selector 'plat == windows'
```

### Entity Pivot

Resolve an email address, hostname, IP address or sensor ID to the User and Host entities behind it across endpoint, email and cloud data, then read the entity's card, sightings and activity. Requires `cloudsec.get` and Cloud Security. See [Entities](../cloud-security/entity-pivot.md#mcp-and-cli).

```bash
limacharlie cloudsec entity resolve --identifier alice@example.com
limacharlie cloudsec entity --help
```

### Add Users

Add one or more users to a LimaCharlie organization by email, with a role. If a person has no LimaCharlie account, `user invite` creates one and emails them a link to set a password, then gives them access with the role you choose. If their company enforces SSO sign-in, no account is created: they get an invitation email, sign in once with their company SSO, and you run the command again.

Creating accounts needs user credentials: sign in with `limacharlie auth login` or use a user scoped API key. For more information on how to obtain one, see <https://api.limacharlie.io/static/swagger/#getting-a-jwt>. With an organization API key, a person who has no account gets an email asking them to sign up, and you run the command again after they have.

Add a single user (the role defaults to Basic):

```bash
limacharlie user invite --email user1@example.com
```

Add multiple users with a role (Owner, Administrator, Operator, Viewer or Basic):

```bash
limacharlie user invite --email user1@example.com,user2@example.com,user3@example.com --role Viewer
```

Add multiple users from new line delimited entries in a text file:

```bash
cat users_to_add.txt
user1@example.com
user2@example.com
user3@example.com
```

```bash
limacharlie user invite --file users_to_add.txt --role Operator
```

The command prints one result per email: `email`, `outcome` (`added`, `already_member` or `invite_sent`), `account_created`, `sso_required`, `role` and `note`. A user who already had access is reported as `already_member` and keeps the role they have. See [User Access](../7-administration/access/user-access.md#adding-users-with-the-cli) for what each field means.

### AI Sessions

Create, inspect, and attach to [AI Sessions](../9-ai-sessions/index.md) directly from the terminal. The CLI exposes both ownership models the backend supports — **org-owned** sessions (started from an `ai_agent` Hive template, billed against the org's stored Anthropic key) and **user-owned** sessions (started fresh, billed against your personal Claude credential).

```bash
# --- Org-owned: run an ai_agent Hive record as a template, with overrides.
# (--option flags replace template scalars/lists; --env merges.)
limacharlie ai start-session --definition my-agent \
  --model claude-sonnet-4-6 --max-budget-usd 2.50

limacharlie ai session list --status running        # list org sessions
limacharlie ai session attach --id <SESSION_ID>     # tail the live stream
limacharlie ai session terminate --id <SESSION_ID>

# --- User-owned: chat from the terminal under your own Claude credential.
limacharlie ai auth claude login                    # one-time: store credential
limacharlie ai chat "what sensors pinged in the last hour?"

limacharlie ai chats list --status running          # list your chat sessions
limacharlie ai chats terminate --id <SESSION_ID>
```

The `ai session attach --interactive` command works for either kind of session: it sends prompts when you own the session (user-owned), and falls back to read-only with a notice when the session is org-owned.

See [AI Sessions — Command Line Interface](../9-ai-sessions/cli.md) for the full command reference, override semantics, the org-vs-user split, and stream output formatting.
