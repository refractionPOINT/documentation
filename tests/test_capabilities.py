"""Structure checks for docs/capabilities.md, the capability index.

AI onboarding assistants read this page at runtime and parse its entries, so
every entry must keep the same fields in the same form. These tests fail when
an entry is missing a field, uses an onboarding value outside the three
allowed ones, names a dependency that is not on the page, or links to a page
that does not exist.
"""

import os
import re

import pytest
import yaml

REPO_ROOT = os.path.join(os.path.dirname(__file__), "..")
DOCS = os.path.join(REPO_ROOT, "docs")
PAGE = os.path.join(DOCS, "capabilities.md")

REQUIRED_FIELDS = [
    "What it does",
    "Good fit for",
    "Requires",
    "You provide",
    "Onboarding",
    "Set up",
    "Pricing",
]
OPTIONAL_FIELDS = ["Console", "CLI"]
FIELD_ORDER = [
    "What it does",
    "Good fit for",
    "Requires",
    "You provide",
    "Onboarding",
    "Set up",
    "Console",
    "CLI",
    "Pricing",
]
ONBOARDING_VALUES = {"recommended", "optional", "advanced"}

# Billing options and specialist billables that an onboarding assistant must
# never propose by default. A `recommended` entry may not be priced by them.
NOT_RECOMMENDABLE_KEYS = {
    "sleeper",
    "usage_sensor_time",
    "usage_events_processed",
    "usage_events_retained",
    "artifact_storage",
    "artifact_export",
    "payloads",
    "replay",
    "custom_branding",
    "custom_branding_setup",
}

HEADING_RE = re.compile(r"^### (?P<title>.+?) \{#(?P<id>[a-z0-9-]+)\}$")
FIELD_RE = re.compile(r"^- (?P<name>[A-Za-z ]+?): (?P<value>.+)$")
LINK_RE = re.compile(r"\]\((?P<target>[^)\s]+)\)")
PRICING_KEYS_RE = re.compile(r"^`[a-z][a-z0-9_]*`(, `[a-z][a-z0-9_]*`)*(?:$|[ ;(])")
PRICING_FORMS = ("free", "included with ", "marketplace listing ", "pricing page")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _entries():
    """Return [(id, title, {field: value}, [field order])] for every entry."""
    entries = []
    current = None
    for line in _read(PAGE).splitlines():
        if line.startswith("## "):
            current = None
            continue
        if line.startswith("### "):
            m = HEADING_RE.match(line)
            assert m, f"entry heading needs an explicit id, like '### Name {{#name}}': {line!r}"
            current = (m.group("id"), m.group("title"), {}, [])
            entries.append(current)
            continue
        if current is None:
            continue
        m = FIELD_RE.match(line)
        if m:
            name, value = m.group("name"), m.group("value").strip()
            assert name not in current[2], f"{current[0]}: field {name!r} appears twice"
            current[2][name] = value
            current[3].append(name)
    return entries


ENTRIES = _entries()
ENTRY_IDS = {e[0] for e in ENTRIES}
BY_ID = {e[0]: e for e in ENTRIES}


def _ids(entries):
    return [e[0] for e in entries]


def test_page_has_entries_with_unique_ids():
    assert len(ENTRIES) >= 20
    ids = _ids(ENTRIES)
    assert len(ids) == len(set(ids)), "duplicate entry ids"


@pytest.mark.parametrize("entry", ENTRIES, ids=_ids(ENTRIES))
def test_entry_has_every_field_in_order(entry):
    eid, _title, fields, order = entry
    missing = [f for f in REQUIRED_FIELDS if f not in fields]
    assert not missing, f"{eid}: missing {missing}"
    unknown = [f for f in fields if f not in REQUIRED_FIELDS + OPTIONAL_FIELDS]
    assert not unknown, f"{eid}: unknown fields {unknown}"
    assert order == [f for f in FIELD_ORDER if f in fields], f"{eid}: fields out of order: {order}"


@pytest.mark.parametrize("entry", ENTRIES, ids=_ids(ENTRIES))
def test_onboarding_value(entry):
    eid, _title, fields, _order = entry
    value = fields["Onboarding"].strip("`")
    assert fields["Onboarding"] == f"`{value}`", f"{eid}: onboarding value must be in backticks"
    assert value in ONBOARDING_VALUES, f"{eid}: onboarding {value!r} not in {sorted(ONBOARDING_VALUES)}"


@pytest.mark.parametrize("entry", ENTRIES, ids=_ids(ENTRIES))
def test_requires_names_entries_on_the_page(entry):
    eid, _title, fields, _order = entry
    value = fields["Requires"]
    if value == "none":
        return
    targets = [m.group("target") for m in LINK_RE.finditer(value)]
    anchors = [t[1:] for t in targets if t.startswith("#")]
    assert anchors, f"{eid}: Requires must be 'none' or link at least one entry (#id): {value!r}"
    for anchor in anchors:
        assert anchor in ENTRY_IDS, f"{eid}: requires unknown entry #{anchor}"
        assert anchor != eid, f"{eid}: requires itself"


def test_requires_has_no_cycles():
    graph = {
        eid: {m.group("target")[1:] for m in LINK_RE.finditer(fields["Requires"]) if m.group("target").startswith("#")}
        for eid, _t, fields, _o in ENTRIES
    }
    visiting, done = set(), set()

    def visit(node, path):
        if node in done:
            return
        assert node not in visiting, f"dependency cycle: {' -> '.join(path + [node])}"
        visiting.add(node)
        for dep in graph.get(node, ()):
            visit(dep, path + [node])
        visiting.discard(node)
        done.add(node)

    for node in graph:
        visit(node, [])


def test_recommended_entries_do_not_require_advanced_ones():
    for eid, _t, fields, _o in ENTRIES:
        if fields["Onboarding"] != "`recommended`":
            continue
        for m in LINK_RE.finditer(fields["Requires"]):
            target = m.group("target")
            if target.startswith("#"):
                dep = BY_ID[target[1:]]
                assert dep[2]["Onboarding"] != "`advanced`", (
                    f"{eid} is recommended but requires advanced entry {dep[0]}"
                )


@pytest.mark.parametrize("entry", ENTRIES, ids=_ids(ENTRIES))
def test_pricing_form(entry):
    eid, _title, fields, _order = entry
    value = fields["Pricing"]
    assert PRICING_KEYS_RE.match(value) or value.startswith(PRICING_FORMS), (
        f"{eid}: pricing must start with Pricing API keys in backticks or one of {PRICING_FORMS}: {value!r}"
    )
    assert "$" not in value, f"{eid}: never hardcode a price on this page"
    if fields["Onboarding"] == "`recommended`":
        keys = set(re.findall(r"`([a-z0-9_-]+)`", value))
        bad = keys & NOT_RECOMMENDABLE_KEYS
        assert not bad, f"{eid}: recommended entries may not be priced by {sorted(bad)}"


@pytest.mark.parametrize("entry", ENTRIES, ids=_ids(ENTRIES))
def test_setup_links_a_docs_page(entry):
    eid, _title, fields, _order = entry
    targets = [m.group("target") for m in LINK_RE.finditer(fields["Set up"])]
    assert any(t.split("#")[0].endswith(".md") for t in targets), f"{eid}: Set up must link a docs page"


def test_every_link_resolves():
    for m in LINK_RE.finditer(_read(PAGE)):
        target = m.group("target")
        if target.startswith(("http://", "https://")):
            continue
        if target.startswith("#"):
            assert target[1:] in ENTRY_IDS, f"in-page link to unknown entry {target}"
            continue
        path = os.path.normpath(os.path.join(DOCS, target.split("#")[0]))
        assert os.path.isfile(path), f"broken link: {target}"


def test_page_is_in_nav_and_featured_in_llms_txt():
    nav_text = _read(os.path.join(REPO_ROOT, "mkdocs.yml"))
    assert re.search(r"^\s+- [^:]+: capabilities\.md$", nav_text, re.MULTILINE), "capabilities.md is not in the nav"
    front = re.match(r"^---\n(.*?)\n---\n", _read(PAGE), re.DOTALL)
    assert front, "capabilities.md needs front matter"
    meta = yaml.safe_load(front.group(1))
    assert meta.get("llms_featured") is True
    assert isinstance(meta.get("description"), str) and meta["description"].strip()


@pytest.mark.parametrize(
    "rel",
    [
        "ai-setup.md",
        "1-getting-started/index.md",
        "1-getting-started/what-is-limacharlie.md",
        "1-getting-started/mssp-deployment/index.md",
    ],
)
def test_entry_points_link_the_index(rel):
    assert "capabilities.md)" in _read(os.path.join(DOCS, rel)), f"{rel} does not link capabilities.md"
