# AI Skills

AI Skills are written procedures that you store in your LimaCharlie organization and that AI agents can fetch when a task calls for one. A skill is a `SKILL.md` document plus optional supporting files, in the [Claude Code skill](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview) format.

LimaCharlie does not install these skills into a session. The agent fetches them itself with the `limacharlie` CLI, so it needs the permission to do that and a reason to look. See [How an agent uses a skill](#how-an-agent-uses-a-skill).

Each skill record is a one-to-one mapping of an on-disk Claude Code skill directory: the `SKILL.md` body lives in the record's `content` field, the YAML frontmatter is broken out into typed fields with the same names as the official spec, and any bundled scripts or reference docs go under a `files` map keyed by their path relative to the skill root.

## When to use a skill

- **Codify operating procedures.** Capture "how we triage lateral-movement detections" or "how we close a phishing case" once, and name that skill in each prompt that needs it.
- **Bundle helper scripts and reference material.** A skill can ship its own shell helpers, queries, or markdown notes alongside the instructions. They come with the record when the agent fetches it.
- **Keep prompts terse.** Prompts and `ai_agent` records can stay focused on *what* to do; the *how* lives in the skill, where it can be reused.

## How an agent uses a skill

When a session starts, LimaCharlie checks the permissions of the LimaCharlie identity the agent works with.

- **With `ai_skill.get`**, the agent is told that the organization may have skills, and which commands read them. It is asked not to list them up front. It looks only when it has a concrete reason: the prompt names a skill, the prompt refers to a runbook kept there, or the job is a recurring one that probably has a procedure.
- **Without `ai_skill.get`**, the agent is told that it cannot read skills.
- **With no LimaCharlie identity**, the agent is told nothing about skills.

The agent then runs these commands in its session:

```bash
# Find a skill. The agent reads name, description and when_to_use.
limacharlie ai-skill list --output json

# Fetch one skill.
limacharlie ai-skill get --key triage-lateral --output json
```

It follows `content` as its instructions for the rest of the task. If the skill has `files`, it writes them to a working directory, such as `/workspace/.skills/triage-lateral/`, before it uses them.

To make sure a skill is used:

1. Give the agent's API key `ai_skill.get`, plus the permissions the procedure itself needs.
2. Name the skill in the prompt, for example: `Follow the triage-lateral skill from the ai_skill hive.`
3. In a session that runs unattended, allow the CLI and any script the skill runs in the session's `allowed_tools`, for example `Bash(limacharlie:*)`. See [Tool Permissions & Profiles](tool-permissions.md).

## Record format

A skill record has one required field, `content`, plus the optional frontmatter fields below. Fields use the same names as the on-disk `SKILL.md` frontmatter, so a skill can move between a developer's filesystem and the LimaCharlie hive without renaming anything.

### Required

| Field | Type | Description |
|---|---|---|
| `content` | string | The `SKILL.md` body — the markdown instructions the agent follows once it has fetched the skill. |

### Frontmatter

In an AI Session, these fields are guidance. The agent is asked to respect them, but the session does not enforce them. In particular, `allowed-tools` does not approve any tool and `model` does not change the session's model. Set those on the [session profile or `ai_agent` record](tool-permissions.md). The descriptions below are what each field means in Claude Code.

| Field | Type | Description |
|---|---|---|
| `name` | string | Slug, `[a-z0-9-]{1,64}`. Optional — defaults to the record key. |
| `description` | string | Short summary used to decide when to invoke the skill. |
| `when_to_use` | string | Supplementary trigger context. Counts against the same budget as `description` (combined ≤ 1536 characters). |
| `argument-hint` | string | Hint shown in slash-command autocomplete (e.g. `[issue-number]`). |
| `arguments` | list / string | Named positional arguments for `$name` substitution in `content`. Accepts a list or a space-separated string. |
| `disable-model-invocation` | boolean | When `true`, prevents Claude from auto-loading the skill (it can still be invoked explicitly). |
| `user-invocable` | boolean | When `false`, the skill is background-knowledge only and does not appear in the slash-command menu. |
| `allowed-tools` | list / string | Pre-approved tool list using the same grammar as session profiles (e.g. `Bash(git:*)`, `Read`). See [Tool Permissions & Profiles](tool-permissions.md). |
| `model` | string | Model override while the skill is active. The literal `inherit` keeps the session's model. |
| `effort` | string | One of `low`, `medium`, `high`, `xhigh`, `max`. |
| `context` | string | Isolation mode. Only `fork` is accepted. |
| `agent` | string | Subagent type used when `context: fork`. Ignored otherwise. |
| `hooks` | object | Skill-lifecycle hooks. Pass-through to Claude Code — refer to its hooks documentation for the schema. |
| `paths` | list / string | Glob patterns restricting auto-invocation to matching file paths. Accepts a list or a comma-separated string. |
| `shell` | string | Shell used for `!` blocks. Either `bash` or `powershell`. |

### Bundled files

| Field | Type | Description |
|---|---|---|
| `files` | map | Supporting files keyed by path relative to the skill root (e.g. `scripts/helper.sh`, `reference/api.md`). Maximum 100 entries. The `SKILL.md` itself does not appear here — its body lives in `content`. |

File paths must be relative, use forward slashes, be canonical (no `./` or `../` traversal), and must not be `SKILL.md` (which is reserved for `content`).

### Limits

- Combined `description` + `when_to_use`: 1536 characters
- Bundled files: 100 entries
- Total record size: 10 MB

## Example

A minimal skill that walks the agent through a triage workflow and ships one helper script:

```yaml
data:
  content: |
    # Triage a lateral-movement detection

    1. Pull the process events for the source host with `limacharlie event list`.
    2. Cross-reference the destination host against the asset inventory.
    3. Run `scripts/check_lateral.sh` to summarise authentication anomalies
       on both hosts.
    4. Open a case with the findings; link the original detection.

  description: Triage a lateral-movement detection end to end.
  when_to_use: >
    Use when a detection in the `lateral-movement` category fires and you
    need a single, repeatable workflow to investigate it.
  allowed-tools:
    - Bash(scripts/*:*)
    - Read
    - Grep
  files:
    scripts/check_lateral.sh: |
      #!/bin/bash
      set -euo pipefail
      # ... helper body ...

usr_mtd:
  enabled: true
```

## Permissions

The person or API key that manages skills needs these permissions. An agent that only uses skills needs `ai_skill.get`.

| Operation | Permission |
|---|---|
| List / get | `ai_skill.get` |
| Create / update | `ai_skill.set` |
| Delete | `ai_skill.del` |
| Read metadata | `ai_skill.get.mtd` |
| Update metadata | `ai_skill.set.mtd` |

## Managing skills

### CLI

```bash
# List every skill in the org.
limacharlie ai-skill list

# Get one skill (frontmatter, content, and any bundled files).
limacharlie ai-skill get --key triage-lateral

# Create or replace a skill from a YAML file. New hive records are
# disabled by default, so pass --enabled (or include usr_mtd.enabled:
# true in the file).
limacharlie ai-skill set --key triage-lateral --input-file triage.yaml --enabled

# Or pipe it in.
cat triage.yaml | limacharlie ai-skill set --key triage-lateral --enabled

# Toggle without deleting the record.
limacharlie ai-skill disable --key triage-lateral
limacharlie ai-skill enable  --key triage-lateral

# Remove the skill entirely.
limacharlie ai-skill delete  --key triage-lateral --confirm
```

The `set` payload uses the same `data` / `usr_mtd` envelope as any other Hive record. The format mirrors the on-disk Claude Code skill directory — the frontmatter keys go under `data` next to `content` and `files`.

### REST API

Skills live in the `ai_skill` Hive, so the standard Hive endpoints apply:

```bash
# List
curl -s -X GET \
  "https://api.limacharlie.io/v1/hive/ai_skill/$OID" \
  -H "Authorization: Bearer $LC_JWT"

# Set
curl -s -X POST \
  "https://api.limacharlie.io/v1/hive/ai_skill/$OID/triage-lateral/data" \
  -H "Authorization: Bearer $LC_JWT" \
  --data-urlencode "data=$(cat triage.json)"
```

### Python SDK

```python
from limacharlie.client import Client
from limacharlie.sdk.organization import Organization
from limacharlie.sdk.hive import Hive, HiveRecord

client = Client(oid="YOUR_OID", api_key="YOUR_API_KEY")
org = Organization(client)
hive = Hive(org, "ai_skill")

# New hive records are disabled by default, so pass enabled=True.
hive.set(HiveRecord("triage-lateral", data={
    "content": "...SKILL.md body...",
    "description": "Triage a lateral-movement detection end to end.",
    "allowed-tools": ["Read", "Grep", "Bash(scripts/*:*)"],
    "files": {
        "scripts/check_lateral.sh": "#!/bin/bash\n...\n",
    },
}, enabled=True))
```

## Related

- [D&R-Driven Sessions](dr-sessions.md): name a skill in the prompt of an automated session.
- [User Sessions](user-sessions.md): name a skill in an interactive session.
- [SOPs](sops.md): procedures for your team and its agents.
- [AI Memory](memory.md): companion store for per-agent state that should persist across runs.
- [Tool Permissions & Profiles](tool-permissions.md): what a session may run without asking.
