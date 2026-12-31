"""Keeps the Workflows operation pages in step with the published catalog.

`tests/fixtures/workflows/` holds a copy of `catalog.json` and `schema.json`
from the public `limacharlie` Python package (`limacharlie/workflow/`).
`operation-reference.md` is generated from them, and the operation catalog
page lists every operation by hand, with links. When the package adds an
operation or changes a field, copy the two files again and run
`python scripts/generate-workflow-operations.py`: these tests then say what
else to update.
"""

import importlib.util
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / "docs" / "3-detection-response" / "workflows"
FIXTURES = ROOT / "tests" / "fixtures" / "workflows"


def _generator():
    spec = importlib.util.spec_from_file_location(
        "generate_workflow_operations", ROOT / "scripts" / "generate-workflow-operations.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _operations():
    return set(json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))["operations"])


def test_reference_page_matches_the_catalog():
    page = (WORKFLOWS / "operation-reference.md").read_text(encoding="utf-8")
    assert page == _generator().generate(), (
        "operation-reference.md differs from the catalog fixture: run "
        "python scripts/generate-workflow-operations.py"
    )


def test_catalog_page_lists_every_operation():
    page = (WORKFLOWS / "connectors.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| `([a-z_.]+@\d+)` \|", page, re.M))
    operations = _operations()
    assert not operations - listed, f"connectors.md does not list {sorted(operations - listed)}"
    assert not listed - operations, f"connectors.md lists operations the catalog lacks: {sorted(listed - operations)}"


def test_refusal_table_names_operations_that_give_each_reason():
    """Every reason in the per-operation refusal table is one the catalog has for that operation"""
    catalog = json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))["operations"]
    page = (WORKFLOWS / "actions.md").read_text(encoding="utf-8")
    section = page.split("### Refusals of each operation", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| `([a-z_.]+@\d+)` \| (.+) \|$", section, re.M)
    assert rows, "actions.md has no refusal rows"
    for operation, reasons in rows:
        assert set(re.findall(r"`([a-z0-9_]+)`", reasons)) == set(catalog[operation].get("refusals", [])), operation
    expected = {name for name, op in catalog.items() if op.get("refusals")}
    assert {operation for operation, _ in rows} == expected


def test_rule_faults_match_the_schema():
    """The reasons and fields operations.md and triggers.md give for `rule_faults` are those of `RuleFault`"""
    fault = json.loads((FIXTURES / "schema.json").read_text(encoding="utf-8"))["$defs"]["RuleFault"]
    enum = set(fault["properties"]["reason"]["enum"])
    page = (WORKFLOWS / "operations.md").read_text(encoding="utf-8")
    anchor = "`rule_faults` counts the starts"
    assert anchor in page, "operations.md has no rule_faults paragraph"
    paragraph = " ".join(page.split(anchor, 1)[1].split("\n\n", 1)[0].split())
    reasons = re.search(r"for each `reason` \(([^)]*)\)", paragraph)
    assert reasons, "operations.md does not list the reasons of rule_faults"
    assert set(re.findall(r"`([a-z_]+)`", reasons.group(1))) == enum
    triggers = (WORKFLOWS / "triggers.md").read_text(encoding="utf-8")
    anchor = "one line for each reason\nin `rule_faults`"
    assert anchor in triggers, "triggers.md has no rule_faults paragraph"
    listed = " ".join(triggers.split(anchor, 1)[1].split("\n\n", 1)[0].split())
    listed = re.search(r"the inputs it was about: ([^.]*)\.", listed)
    assert listed, "triggers.md does not list the reasons of rule_faults"
    assert set(re.findall(r"`([a-z_]+)`", listed.group(1))) == enum
    fields = paragraph.split(reasons.group(0), 1)[1].split("`rule` has its hive", 1)[0]
    named = set(re.findall(r"`([a-z_]+)` \(", fields)) | set(re.findall(r"with `([a-z_]+)`", fields))
    assert named == set(fault["properties"]) - {"reason"}, sorted(named)


def test_lookup_notes_match_the_reconcile_section():
    """The writes the reference says `lookup` confirms are those operations.md lists"""
    catalog = json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))["operations"]
    page = (WORKFLOWS / "operations.md").read_text(encoding="utf-8")
    section = page.split("`lookup` can confirm:", 1)[1].split("For any other write", 1)[0]
    bullets = [" ".join(b.split()) for b in re.split(r"^- ", section, flags=re.M)[1:]]
    receipt = [b for b in bullets if "receipt" in b]
    read_back = [b for b in bullets if "reading the object back" in b]
    assert len(receipt) == 1 and len(read_back) == 1, bullets
    names = lambda text: set(re.findall(r"`([a-z_.]+@\d+)`", text))
    assert names(receipt[0]) == {n for n, o in catalog.items() if o.get("lookup")}
    assert names(read_back[0]) == set(_generator().READ_BACK)
    assert set(_generator().READ_BACK) <= {n for n, o in catalog.items() if o["kind"] == "effect"}
