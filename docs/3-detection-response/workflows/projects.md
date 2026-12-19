---
description: Author, lock, build and test an immutable Workflows package from a Python project.
---

# Workflow projects

A workflow project keeps automation in version control. It contains the source,
schemas, dependency locks and tests needed to produce an immutable package.
Publishing that package makes it available for review; it does not grant it
permission to run.

This page describes the package-based experimental format. It is incompatible
with the earlier inline-source format. Use matching versions of the service,
SDK and toolchain. Experimental access is required for hosted operations.

## Orchestration and Python activities

Use orchestration to describe when work happens: branch, call a child workflow,
wait for an approval, record an intent, or submit an action. The compiler lowers
supported Python orchestration syntax into a durable plan without importing
the project. Stable step IDs connect source locations, tests and run history.

Use an activity for ordinary Python computation, such as classifying an event
or deciding which action to propose. An activity receives structured inputs and
returns a structured result. Its dependencies, runtime and declared reads are
pinned in the package.

Activities do not receive organization credentials or unrestricted network
access. A declared read goes through the Workflows broker. Changes to external
systems remain explicit plan actions with their own permissions and recovery
rules. Waiting for a person or a long-running service belongs in orchestration,
not in a sleeping Python process.

An activity's output is data, not authorization. Returning an action proposal
does not execute it or bypass a required approval.

## Project files

| File or directory | Purpose |
| --- | --- |
| `workflow.toml` | Entry point, included files, schema paths, suite, aliases and target runtime |
| `flow.py` | Statically compiled orchestration with explicit step IDs |
| `decisions/` | Ordinary Python activity implementations |
| `schemas/` | Input, output and configuration schemas |
| `tests/workflow.json` | Versioned orchestration tests and expected observations |
| `pyproject.toml` | Project metadata and static dependencies |
| `pylock.toml` | Exact compatible wheels and their hashes |
| `workflow.lock` | Compiler, runtime, catalog and dependency pins |

Keep credentials, captured run data, generated bundles and wheel caches outside
the included source paths. Secret references belong in organization bindings;
secret values belong in [Secrets](../../7-administration/config-hive/secrets.md).
Inspect the package's source inventory before publishing.

## Install the toolchain explicitly

Obtain the native tool, its platform manifest and the independently trusted
manifest digest from the toolchain distributor. A digest supplied by an
untrusted project does not establish trust. Set `PYTHON_PATH` to the absolute
path of your trusted local CPython 3.13 executable. Use the tool build for
the machine where you author the workflow. The package target comes from the
managed runtime in the manifest.

```bash
limacharlie workflow tool install --binary "$BINARY" --manifest "$MANIFEST" --sha256 "$TRUSTED_SHA256" --python "$PYTHON_PATH"
limacharlie workflow tool verify
limacharlie workflow template list
```

The SDK checks the manifest and native tool, then records the local
interpreter path and digest in your installation receipt. It rechecks both
executables before use. After replacing Python, repeat the installation with
the trusted interpreter. The digest covers only the Python executable.
Use a trusted installation, including its shared libraries and standard
library, and protect the directories containing the interpreter. The SDK
does not search the project for an interpreter or download a replacement.

## Build a decision project

The decision starter is an offline example with both outcomes of a branch. It
requires no organization, API key or external service.

```bash
limacharlie workflow init demo --template decision@1
limacharlie workflow lock --project demo
limacharlie workflow validate --project demo --locked
limacharlie workflow stubs --project demo --out demo/workflow_types.pyi
limacharlie workflow build --project demo --locked --out demo.json
limacharlie workflow digest --package demo.json
limacharlie --output json workflow test --package demo.json --junit report.xml
```

Commit source, schemas, tests and both lock files. Rebuild after any change.
Validation reports unsupported syntax at its source location instead of
executing project code while compiling.

The `activity@1` starter separates a Python helper from its activity entry point.
Testing the helper directly with Python executes it on your machine and is
appropriate only for code you trust. It does not establish sandbox isolation or
satisfy a hosted release gate. A package test that needs an unavailable isolated
runtime reports `isolated_runtime_unavailable`; it does not silently execute on
the host or contact a hosted service.

## Hosted compilation

With experimental hosted authoring enabled, read the authoring catalog for
supported runtime and compiler pins and complete starter files. Keep the project
descriptor, schemas, suite and both locks together. Editing source invalidates
the previous compiled plan; compile again before using it for review.

Hosted compilation accepts a declared source upload and its exact project, tree,
lock and suite digests. It generates the plan and source map in isolation.
A client-supplied plan or source map cannot substitute for compilation.
Poll the returned build ID and inspect diagnostics before using its artifact.
Diagnostics can identify UTF-8 byte ranges in the original source; keep the
exact file bytes when displaying those locations.

An optional existing artifact in the same organization can supply retained
wheels only when their descriptors match the new lock. It does not supply
missing source or authorize different dependencies. Uploaded bytes still need
server verification, and compilation does not save or activate a candidate.

## Dependencies and reproducibility

Use the dependency format supported by the installed toolchain. Locked wheels
must match the target runtime and have exact names, sizes and hashes. Supply a
local wheel directory when building or publishing a project that uses them.
Source build hooks, arbitrary build containers and dependency installation at
activity runtime are not part of this model.

The artifact digest identifies the canonical package manifest, which binds exact
source, plan, schemas, tests, dependency and runtime descriptors. Changing any
bound input produces a different package. Preserve source bytes, including line
endings, when reproducing a build.

Organization-specific configuration and credential references are separate from
the package. The same artifact can be distributed to several organizations, each
with its own reviewed bindings and permissions. See [Release a package](releases.md).

## Diagnose before publishing

Use [tests and replay](testing.md) to compare branch results, outputs and proposed
actions. A passing local test is useful development feedback. It does not prove
that production credentials work, a vendor will accept a request, or a reviewer
has approved the release.

Keep source, test reports and exported evidence private when they contain
customer information. Generated JUnit reports omit private result values, but
the original fixture or evidence file can still contain them.
