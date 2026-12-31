---
description: Write automation as a tested Python project, deploy it as two Hive records and run it from detections, webhooks, schedules or the API.
---

# Workflows (experimental)

Workflows is not available yet in any production region. It will be opened
region by region.

Use Workflows to automate a response that spans several steps or needs to
wait. A workflow can batch the detections of one host for 15 minutes, score
them in Python, read a feature flag, ask an analyst to approve a quarantine
and record the result in a table. Workflows saves each step's progress, so a restart loses nothing and a
run can wait for hours, or for up to 30 days when its policy
[allows it](governance.md#run-limits).

You write a workflow as a Python project and test it on your machine with
pytest. You publish it once per region, then deploy it with two plain
[Hive](../../7-administration/config-hive/index.md) records. Any tool that
writes Hive records deploys workflows: Git Sync, the Infrastructure
extension, the CLI, the SDKs or the API. There is no separate apply step,
and a release needs an approval only when its policy asks for a
[review](releases.md#optional-review).

Start with the [quickstart](quickstart.md).

!!! warning "Experimental"
    Your organization needs Workflows access. The feature changes without
    backward compatibility while it is experimental. Records, suites and
    webhook signatures in older formats are refused with an error that says
    what to change.

## Get access

No role includes the Workflows permissions, not even Owner. The owner of an
organization starts without them, like everyone else. Somebody with
`user.ctrl` grants them to people, and that can be the owner, for themselves.
Somebody with `apikey.ctrl` makes an API key that has them.

**For yourself or a teammate**, add each permission the person needs, in the
console's user permissions or with the CLI:

```bash
limacharlie user permissions add --email "$EMAIL" --permission workflow.get --oid "$OID"
```

The console lists these permissions only in organizations with Workflows
access; the CLI and the API take them in any organization. Run the command
once for each permission. `user permissions set-role` replaces all of
a user's permissions with a role, so it removes the Workflows permissions
again. Add them after a role change.

**For infrastructure as code**, make an API key in each organization:

```bash
limacharlie api-key create --oid "$OID" --name workflows-deploy \
  --permissions "org.get,secret.get,workflow.get,workflow.set,workflow_policy.get,workflow_policy.set,ext.request"
```

To publish to many organizations at once, use a user API key, or a login,
whose user holds `workflow.set` in each of them. See
[Many organizations](multi-org.md).

Pick the permissions by job:

| Job | Permissions |
| --- | --- |
| Write and publish workflows | `org.get`, `workflow.get`, `workflow.set` |
| Activate, pause and roll back (the policy) | `workflow_policy.get`, `workflow_policy.set`, `secret.get` |
| Start runs and watch them | `workflow.exec`, `workflow.run.get`, `workflow.cancel` |
| See what each step got and returned | `workflow.run.get`, `workflow.evidence.get`, and [`inspect_step_values`](data.md#step-values) in the policy |
| Call an outside service (a connection and its Secret) | `secret.set`, `secret.get` |
| Start from a D&R rule | `dr.list`, `dr.set`, `workflow.exec` |
| See refused starts (`limacharlie org errors`) | `audit.get` |
| Read what workflows wrote to tables | `workflow_policy.get`, `workflow.evidence.get` |
| Approve runs and releases | `workflow.approve`, `workflow.run.get` |
| Stop workflows in an emergency | `workflow.revoke` |
| Deploy with `sync push` (the Infrastructure extension) | The first two rows, and `ext.request` |

[Permissions](#permissions) has the full list, with what each one allows.

## How it fits together

| Concept | What it is |
| --- | --- |
| Project | Your source: `workflow.toml`, `flow.py`, activities, schemas, tests and lock files |
| Package | The exact project bytes, identified by `package_sha256`. Each region builds and tests a package once and shares the result with every organization that publishes the same bytes. |
| `workflow/<name>` | A Hive record that names a package and one or more named profiles (configuration, connections, tables, targets, child workflows). It is a draft. Editing it never changes what runs. |
| `workflow_policy/<name>` | A Hive record that selects the package and one profile and grants permissions. **Writing it enabled activates the workflow.** |
| Release | What the platform freezes when the policy is written: the package, the resolved bindings and the grants. New runs use the release the live policy selects. |
| Run | One execution of a release, with its own inputs and history |

Saving the same policy again selects the same release. Changing a live
control such as `paused` or `max_active` takes effect at once and never
creates a new release. Changing the package, profile or a grant creates a
new release. The policy keeps its recent releases, so rolling back is one
more policy write. See [Publish and activate](releases.md).

## Start here

1. Follow the [quickstart](quickstart.md) to build, test, publish and run a workflow.
2. Learn the [project format](projects.md) and [what a flow can do](language.md).
3. [Test locally](testing.md) with pytest, and keep a JSON suite as the build gate.
4. [Publish and activate](releases.md) with two Hive records, then [start runs](triggers.md).
5. [Operate runs](operations.md), watch health events and [roll back](releases.md#roll-back).
6. Deploy to [many organizations](multi-org.md) from Git, or send detections from many
   organizations into one home organization.
7. Call Workflows from the [API, an SDK or an AI assistant](api.md).

## If you know a drag-and-drop tool

You write the steps in Python, and the console draws them as a diagram. The
diagram is there to read and to follow a run. You can't build or change a
workflow in it.

| What you look for | Here |
| --- | --- |
| Trigger or webhook block | A [D&R rule, webhook, schedule or manual start](triggers.md) that the policy allows |
| If or switch block | `if` with [`w.branch`](language.md#conditions) |
| Loop over a list | [`w.map`](language.md#fan-out-and-joins) runs one function for each item |
| Wait or delay | [`w.sleep`](language.md#step-types), or [`w.poll`](language.md#ask-until-it-is-ready) to read again until something is ready |
| HTTP request block | [`http.get@1`, `http.query@1` and `http.send@1`](http.md) |
| Extension or integration block | [`extension.read@1` and `extension.request@1`](extensions.md) call an action of any extension the organization is subscribed to |
| Stored credential | A [connection](http.md#the-credential) that names a Secret. The code never sees the value. |
| Code or transform block | An [activity](language.md#activities): ordinary Python |
| Error path of a block | [`except Failed`](failures.md) around the step |
| Ask a person | [`w.approval`](requests.md#ask-for-an-approval) for a yes or no, [`w.signal`](requests.md#ask-a-question) for an answer |
| Test run | [`limacharlie workflow test`](testing.md) on your machine, with made-up answers |

## Permissions

Grant each responsibility explicitly. Users and API keys are equal: the
permissions decide what a caller can do. A run is restricted to an `acl:` scope
when it got content of a sensor with that tag, or when it searched or read a
case with a key in that scope. To see into such a run or decide about it, the
caller also has to be a member of the scope: see [Restricted
runs](operations.md#restricted-runs).

| Responsibility | Permissions |
| --- | --- |
| Read or write `workflow` drafts and publish packages | `workflow.get`, `workflow.set` |
| Publish to other organizations | A user API key or a login with `workflow.set` in every target organization |
| Write a policy (activate, pause, roll back). An admin right: whoever holds it can turn off `require_review` or name themselves in `approvers`, so give it only to those who may decide that. | `workflow_policy.get`, `workflow_policy.set`, plus `secret.get` for the Secrets it names (such as `identity`), and access to the connections and tables it grants |
| Read activation status, release history and fleet status | `workflow_policy.get` |
| Approve, deny or revoke a release (only when the policy sets `require_review`), also your own change. For a second person, give `workflow.approve` only to people who don't edit workflows; see [Who may approve an update](releases.md#who-may-approve-an-update). | `workflow.approve` |
| Start a run | `workflow.exec` |
| Answer a run's question or send it a signal | `workflow.run.get`, `workflow.exec` |
| Save a D&R rule that starts a workflow | `workflow.exec` in the rule's organization, and in the home organization when the rule sets `org` |
| Read runs, jobs, history, key queues and health | `workflow.run.get` |
| Read step input and output values | `workflow.run.get`, `workflow.evidence.get` |
| Read or change table records and flags | `workflow_policy.get`, `workflow.evidence.get`, plus `workflow_policy.set` to change them |
| Decide a run approval, also of a run you started. For a second person, [name `approvers`](operations.md#who-can-decide) who don't start runs. An organization API key counts as its own person and can give one of the votes of a `quorum`: give keys `workflow.approve` only when automation should approve. | `workflow.approve`, `workflow.run.get` |
| Reconcile a write, release a hold or recover a job | `workflow.run.get`, `workflow.approve`, `workflow.exec` |
| Cancel a run | `workflow.cancel`, `workflow.run.get` |
| Inspect selected fields | `workflow.evidence.get`, `workflow.run.get`, `workflow_policy.get` |
| Read or delete captured evidence | `workflow.evidence.get` or `workflow.evidence.del`, respectively |
| Export evidence | `workflow.evidence.export`, `workflow.evidence.get` |
| Create a replay | `workflow.evidence.replay`, `workflow.evidence.get`, `workflow.get` |
| Read a replay, or list the ones you created | `workflow.evidence.get`, `workflow.get` |
| Read usage and monthly limits | `workflow_policy.get`, plus `workflow_policy.set` to change a limit |
| Preview, make, list or clear an [emergency revocation](governance.md#revocation) | `workflow.revoke` |
| [Stop workflows](governance.md#emergency-stop) or lift a stop (`fleet stop`, `fleet lift`) | `workflow.revoke` |
| List what a stop leaves behind (`fleet stop-changes`) | `workflow.run.get`, plus `workflow.approve` for its targets |

Deploying writes whole records and needs only the hive's `.set`, from the
CLI, Git Sync or the console. Writing only a record's metadata, such as
`enabled`, needs the hive's `.set` or `.set.mtd` permission.
Deleting a draft or a policy needs `workflow.del` or `workflow_policy.del`.
Shared connections and table definitions use the workflow-policy
permissions. Writing a shared connection also needs `secret.get`, because the
write checks the Secret that it names. The optional `workflow_library` Hive uses the workflow
permissions.

## Where data runs

A workflow's runs, packages, history and captures are stored in your
organization's region, and its activities run there. Requests to outside
services, through `http@1` and the other connectors, go from that region
straight to the hosts that your policy allows.

Most platform steps, `w.ask` included, reach LimaCharlie services through the
LimaCharlie API, as the console and the CLI do. Organizations in India, the UK
and Canada have no API gateway in their region today. Their API traffic,
workflow contents included, passes through a gateway in another region, as it
does for other LimaCharlie products.

`w.ask` calls your organization's AI provider from your organization's
region. Which organization, agent, provider and model asked, how many tokens
it used and which run it was are stored in the United States. The question
and the answer are not.

Two kinds of steps run in the United States only, whatever the region of your
organization:

- **Cases.** Every `cases.*` operation, and `jira.inspect@1` and
  `jira.sync@1`, which read the linked case. Cases stores its data in the
  United States.
- **Messages through the Feedback extension.** `notify.person@1`,
  `notify.person@2` and `notify.fleet@1`, and the messages of the policy's
  `monitor`: failures, approvals, questions, reminders and escalations.

A workflow in an organization of another region that uses one of these steps
sends that step's data to the United States.

## Limits

Read the catalog with `limacharlie workflow catalog` or
`GET /v1/workflows/{oid}/catalog` (`workflow.get`) for the exact operation
versions and limits.

| Limit | Value |
| --- | --- |
| Run input | 512 KiB; 64 KiB from a D&R rule or a webhook |
| Activity input | 512 KiB |
| Activity output | 128 KiB |
| Activity time | 120 seconds |
| Run output | 128 KiB |
| Live values in a run | 2 MiB |
| One keyed event (queue message) | 16 KiB |
| Events returned by one `collect` | 256 items, 512 KiB |
| Table operations in one write | 32, over at most 4 tables |
| Keys in one table read | 32 |
| Table record | 8 KiB |
| Steps in a plan | 512, nested at most 8 scopes deep |
| Items in one `map` | 256, with results of 512 KiB together |
| Items of one `map` running at once (`concurrency`) | 16, and at most the policy's `max_parallel_jobs` |
| `ctx.read` and `ctx.log` calls in one activity attempt | 65, at most 16 of them reads |
| `ctx.read` results in one step | 64 KiB each, 256 KiB together across attempts |
| Child workflow depth | 4 |
| Active runs per workflow (`max_active`) | 1 to 50,000 |
| Starts per hour (`max_starts_per_hour`) | 1 to 1,000,000 |
| Keyed events per hour (`max_events_per_hour`) | 1 to 5,000,000 |
| Source organizations per policy (`source_orgs`) | 10,000 |

Activities run in an isolated sandbox. They can request declared reads.
They cannot open network connections, write files, install packages at
runtime or send writes directly. An uncertain write stays `unknown` until a receipt
or an operator settles it; see
[Reconcile an unknown write](operations.md#reconcile-an-unknown-write).

Organization and workflow [monthly run limits](governance.md#monthly-run-limits)
can refuse a start even when the workflow fits the catalog limits.

## Migrating existing automation

Start a new project. Identify the inputs, external reads, decisions and
writes, and give each step a stable ID. Move vendor formulas and loops into
Python activities, and test them with pytest. Bind credentials separately
and check each provider's retry and receipt behavior.

There is no import from older inline JSON workflows or from other
automation tools. Rebuild each step and test it.
