---
description: Which Python packages work in a workflow step, which install but can't reach a service, and which can't be used.
---

# Python packages in a step

A workflow project can bring Python packages for its activities. See
[Dependencies](projects.md#dependencies) for how to add them. This page says
which packages work once they are there.

## A step has no network

Code in a step can't connect to anything. A package that talks to a service
installs and imports, but each of its calls fails. `requests.get(...)` ends
the step with `ConnectionError`, in `workflow test` as in a run, and
`workflow validate` warns about the call.

To call a service, use an HTTP step,
[`http.get@1`, `http.query@1` or `http.send@1`](http.md), with a
[connection](http.md#the-credential) that the policy grants. Workflows signs
in for you and keeps the credential out of your code. Where an extension or
[`w.ask`](requests.md#ask-an-ai-agent) does what you need, use that instead.

## Microsoft Graph

Don't use `msal` or `msgraph-sdk`: call Graph with an HTTP step. The
connection is an `oauth2` connection with a client ID and secret, and the
policy lists `graph.microsoft.com` and `login.microsoftonline.com` in
`http_hosts`. [Sign in with a client ID and secret](http.md#sign-in-with-a-client-id-and-secret)
has the connection to copy.

Give the app **application** permissions in Microsoft Entra ID, with admin
consent, not delegated ones.

## Which packages work

Each package below was installed by the real installer and used once within
the limits of a step.

### Works in a step

| Package | Note |
| --- | --- |
| beautifulsoup4, lxml | |
| cffi, cryptography, pycryptodome | |
| duckdb | Open it with `config={"threads": 1}`. |
| geoip2 | It has no database: put one in the project's files. |
| google-auth | For signing and checking tokens. |
| jinja2 | |
| jsonschema, pydantic | |
| matplotlib | 3.11 or later: older versions start a thread at the import, which a step can't do. A step can't write files, so save a figure into an `io.BytesIO`. |
| msgpack, orjson, ujson, protobuf, zstandard | |
| networkx | |
| numpy, pandas, scipy, scikit-learn | |
| openpyxl | For reading. To write a workbook, use XlsxWriter. |
| pillow | |
| publicsuffixlist | |
| pyjwt | |
| python-dateutil, pytz | |
| pyyaml, ruamel.yaml | |
| rapidfuzz, regex | |
| tiktoken | Bring your own encoding file: it can't download one. |
| tldextract | Use `tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)`, which takes the list of suffixes that comes with the package and downloads nothing. |
| xlsxwriter | Open the workbook with `{"in_memory": True}`. |
| yara-python | |

### Installs, but can't reach a service

These install, and what they do without a connection works: models, signing,
parsing. Each call they make to a service fails.

| Package | Use instead |
| --- | --- |
| anthropic, openai | [`w.ask`](requests.md#ask-an-ai-agent), or an HTTP step |
| azure-identity, msal | An `oauth2` connection; see [Microsoft Graph](#microsoft-graph) |
| boto3 | An HTTP step |
| google-cloud-logging, google-cloud-storage | An HTTP step |
| grpcio | An HTTP step |
| httpx, requests | An HTTP step |
| okta | An HTTP step |
| slack-sdk | An HTTP step |

### Can't be used

| Package | Why | Use instead |
| --- | --- | --- |
| msgraph-sdk | It has paths longer than 256 bytes | An HTTP step; see [Microsoft Graph](#microsoft-graph) |
| polars | It starts a thread, which a step can't | pandas |
| shodan | It has no wheel on PyPI, and it needs the network | An HTTP step |

For pyarrow, use pandas.

## What is left out of a package

Only the package itself is installed. A build leaves out these files and
doesn't list them:

- **Commands** that a package installs (`scripts`).
- **Files for other places of a machine**, such as data and headers that a
  wheel puts outside the package.

A wheel that has a library or a module in one of these places is refused; see
[When a build refuses a package](#when-a-build-refuses-a-package). Hidden
files and folders, whose name starts with a dot, are installed like the rest.

A build also leaves out the folders named `tests` of the packages in
`pylock.toml`. In some packages they are more than half of the files, and each
file makes every step start later. A `tests` folder stays when another file of
the same package imports from it, as in astropy, and the folders of your own
code always stay. The build completes with the warning `tests_left_out`, whose
message gives the number of files, in all and for the 8 packages with the most.

Code that imports from a left-out folder, or opens a file in it, fails. The
job's `detail_code` is `not_in_package`, and its sentence says so. If your own
code needs it, copy what you need into your files. If a package needs it, try
another version of that package.

### Compiled files

The build compiles each Python file of up to 3 MiB once, so that a step doesn't
compile what it imports. The compiled files don't count toward the 384 MiB of a
project. When the package would get too large with them, the build leaves out
the compiled files of whole packages, the largest first and your own code
last, and warns with `not_compiled`, whose message names those packages.
Everything still works; a step that imports from them starts later.

`limacharlie workflow publish` and `workflow builds get` show both warnings in
the build's `diagnostics`. A build of the same project again gives the same
warnings.

## What the author sees when a package fails

A step shows the type of the error and the line of your code, never the text of
the error.

| What the code does | Error |
| --- | --- |
| Connects to a service, as `requests.get(...)` does | `ConnectionError` |
| Starts a thread or a thread pool | `RuntimeError` |
| Runs `subprocess`, calls `asyncio.run` or writes a file | `PermissionError` |
| Uses `tempfile` | `FileNotFoundError` |

## When a build refuses a package

A build refuses a package that can't work in a step, with the reason
`package_refused`. The message names the package and what is wrong, and a hint
says what to do. For example:

- `The package "msgraph-sdk" has a file whose path is longer than 256 bytes.`
- `The package "one" has a module or file with the same name as one of the package "two".`

A package is refused when:

- its wheel is damaged, or doesn't follow the standard for wheels;
- it has no wheel that runs on Linux x86-64 with glibc, or doesn't run with
  Python 3.13;
- a file has a name that isn't allowed, such as one with a backslash, a colon
  or a control character, or a path of more than 256 bytes;
- a file has more than 128 MiB;
- all packages together have more than 384 MiB unpacked, or more than 32,768
  files;
- it unpacks to more than 100 times the size of its wheel;
- it has a file that Python would run at every start (`.pth` or `.egg-link`);
- it has a library or a module in a place of the wheel that isn't installed;
- it has a compiled module (`.pyc`) without its source;
- it has two modules or files with the same name, or one with the same name as
  one of another package or of your own code;
- `pylock.toml` lacks a package or a version that it needs;
- the descriptions of all packages (`METADATA`) are more than the platform
  reads.
