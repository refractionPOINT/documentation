#!/usr/bin/env python3
"""Fail when a docs page types a dollar amount that looks like a LimaCharlie price.

Prices in the docs come from the Pricing API at build time (see
``hooks/pricing.py``): a page writes ``[[price:email_security]]``, never ``$1``.
A typed price goes stale the day billing changes, so this check keeps them out.

It scans the Markdown under ``docs/`` for ``$`` followed by a number, outside
fenced code blocks (shell scripts there use ``$1`` as a positional argument).
A page that legitimately names a dollar amount that is not a LimaCharlie list
price (an AI model's token price, a third party's price, a grant) is listed in
the allowlist with the reason. An entry with ``amounts`` allows only those
amounts on that page, so a LimaCharlie price typed there later is still caught;
without ``amounts`` it covers every amount on the page (use that only where the
whole page is about someone else's prices, such as AI model pricing). An entry
that ends in ``/`` covers a directory.

Usage:
    python scripts/check-typed-prices.py                  # docs/, default allowlist
    python scripts/check-typed-prices.py docs --allowlist scripts/typed-prices-allowlist.json

Exit code 1 when a page not in the allowlist types a price, or when an allowlist
entry no longer matches anything (so the list cannot rot).
"""
import argparse
import json
import re
import sys
from pathlib import Path

# "$0.10", "$1,000", "$5" - but not "$1" used as a shell argument inside code
# (fenced blocks are skipped) and not "${1}" / "$(...)".
PRICE_RE = re.compile(r"(?<![\w$])\$\d[\d,]*(?:\.\d+)?")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


def typed_prices(text: str) -> list[tuple[int, str]]:
    """(line number, matched text) for every typed price outside fenced code."""
    found = []
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = FENCE_RE.match(line)
        if fence is not None:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= fence[1] \
                    and not line.strip().strip(fence[0]):
                fence = None
            continue
        if marker:
            fence = (marker.group(1)[0], len(marker.group(1)))
            continue
        found.extend((number, m.group(0)) for m in PRICE_RE.finditer(line))
    return found


def load_allowlist(path: Path) -> dict[str, dict]:
    """path -> {"reason": str, "amounts": list[str] | None}"""
    entries = json.loads(path.read_text(encoding="utf-8"))
    allow = {}
    for entry in entries:
        if not entry.get("path") or not entry.get("reason"):
            raise SystemExit(f"{path}: every entry needs a path and a reason: {entry!r}")
        allow[entry["path"]] = {"reason": entry["reason"], "amounts": entry.get("amounts")}
    return allow


def allowed_by(rel: str, allow: dict[str, dict]) -> str | None:
    for entry in allow:
        if entry == rel or (entry.endswith("/") and rel.startswith(entry)):
            return entry
    return None


def check(docs: Path, allow: dict[str, dict]) -> tuple[list[str], list[str]]:
    """(violations, stale allowlist entries)."""
    violations = []
    used = set()
    for md in sorted(docs.rglob("*.md")):
        rel = md.relative_to(docs).as_posix()
        hits = typed_prices(md.read_text(encoding="utf-8"))
        if not hits:
            continue
        entry = allowed_by(rel, allow)
        amounts = allow[entry]["amounts"] if entry else None
        for number, text in hits:
            if entry and (amounts is None or text in amounts):
                used.add((entry, text))
                continue
            violations.append(f"docs/{rel}:{number}: typed price {text}")
    stale = []
    for entry, spec in allow.items():
        if entry.endswith("/"):
            continue
        if spec["amounts"] is None:
            if not any(u[0] == entry for u in used):
                stale.append(entry)
        else:
            stale.extend(f"{entry} {a}" for a in spec["amounts"] if (entry, a) not in used)
    return violations, stale


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("docs", nargs="?", default="docs")
    parser.add_argument("--allowlist", default=str(Path(__file__).with_name("typed-prices-allowlist.json")))
    args = parser.parse_args(argv)

    violations, stale = check(Path(args.docs), load_allowlist(Path(args.allowlist)))
    for line in violations:
        print(line)
    for entry in stale:
        print(f"{args.allowlist}: '{entry}' types no price any more, remove it from the allowlist")
    if violations:
        print(
            "\nPrices come from the Pricing API at build time. Use [[price:<key>]] (see hooks/pricing.py),\n"
            "or, when the amount is not a LimaCharlie list price, add the page to the allowlist with a reason."
        )
    return 1 if violations or stale else 0


if __name__ == "__main__":
    sys.exit(main())
