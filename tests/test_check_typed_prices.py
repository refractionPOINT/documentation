"""Tests for scripts/check-typed-prices.py, the guard that keeps typed prices out of the docs."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "check-typed-prices.py"
spec = importlib.util.spec_from_file_location("check_typed_prices", SCRIPT)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def test_prose_prices_are_found_and_shell_arguments_in_fences_are_not():
    text = "\n".join([
        "Costs $0.80 per repository and $1,000 up front.",
        "```bash",
        'NAME="$1"; echo "$2 costs $3"',
        "```",
        "Shell in prose: `echo ${1}` and $(date) are not prices.",
        "A [[price:edr]] placeholder is fine.",
        "Next: $5",
    ])
    assert guard.typed_prices(text) == [(1, "$0.80"), (1, "$1,000"), (7, "$5")]


def _docs(tmp_path, pages):
    for rel, body in pages.items():
        path = tmp_path / "docs" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return tmp_path / "docs"


def test_unlisted_page_fails_and_names_page_and_line(tmp_path):
    docs = _docs(tmp_path, {"a/b.md": "ok\nPay $2 now\n", "clean.md": "[[price:edr]]\n"})
    violations, stale = guard.check(docs, {})
    assert violations == ["docs/a/b.md:2: typed price $2"]
    assert stale == []


def test_allowlisted_page_and_directory_prefix_pass(tmp_path):
    docs = _docs(tmp_path, {"ai/cost.md": "Model: $15 per million\n", "notes/2026.md": "Was $3\n"})
    allow = {"ai/cost.md": {"reason": "model price", "amounts": None}, "notes/": {"reason": "history", "amounts": None}}
    assert guard.check(docs, allow) == ([], [])


def test_allowlist_entry_that_no_longer_matches_is_reported(tmp_path):
    docs = _docs(tmp_path, {"ai/cost.md": "No dollar amounts here.\n"})
    violations, stale = guard.check(docs, {"ai/cost.md": {"reason": "model price", "amounts": None}})
    assert violations == [] and stale == ["ai/cost.md"]


def test_allowlisting_one_amount_still_catches_a_list_price_typed_on_the_same_page(tmp_path):
    docs = _docs(tmp_path, {"p.md": "The grant is $1,000. The endpoint costs $3.00.\n"})
    allow = {"p.md": {"reason": "grant credit", "amounts": ["$1,000", "$9"]}}
    violations, stale = guard.check(docs, allow)
    assert violations == ["docs/p.md:1: typed price $3.00"]
    assert stale == ["p.md $9"]


def test_repository_docs_have_no_unlisted_typed_prices():
    repo = SCRIPT.parent.parent
    allow = guard.load_allowlist(repo / "scripts" / "typed-prices-allowlist.json")
    assert guard.check(repo / "docs", allow) == ([], [])


def test_allowlist_entries_need_a_reason(tmp_path):
    path = tmp_path / "allow.json"
    path.write_text(json.dumps([{"path": "x.md"}]))
    try:
        guard.load_allowlist(path)
    except SystemExit as err:
        assert "reason" in str(err)
    else:
        raise AssertionError("an entry without a reason must be refused")
