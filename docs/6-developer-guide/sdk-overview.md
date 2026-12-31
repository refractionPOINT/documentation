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

Version 4 of the CLI is also available as a Docker image on DockerHub (<https://hub.docker.com/r/refractionpoint/limacharlie>). The image takes the [v4 commands](sdks/python-sdk-v4.md), not the commands on this page. For the current version, use `pip`.

```bash
docker run refractionpoint/limacharlie:latest whoami

# Using a specific version (Docker image tag matches the library version)
docker run refractionpoint/limacharlie:4.11.3 whoami

# If you already have a credential file locally, you can mount it inside the Docker container
docker run -v ${HOME}/.limacharlie.d/config.yaml:/root/.limacharlie:ro refractionpoint/limacharlie:latest whoami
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

The `ai session attach --interactive` command works for either kind of session: it sends prompts when you own the session (user-owned), and falls back to read-only with a notice when the session is org-owned (the backend exposes only a read-only WebSocket for those by design).

See [AI Sessions — Command Line Interface](../9-ai-sessions/cli.md) for the full command reference, override semantics, the org-vs-user split, and stream output formatting.
