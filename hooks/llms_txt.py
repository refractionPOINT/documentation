"""MkDocs hook: write a llmstxt.org-style index to <site>/llms.txt at build time.

Wired in via `hooks:` in mkdocs.yml. The generated file is purely derived from
mkdocs.yml's nav, each page's first H1 and its optional front-matter
`description`, so it is never committed to git. Pages whose front matter sets
`llms_featured: true` are also listed first, under "Start here".
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml


AGENTS_PAGE_URL = "https://limacharlie.io/agents.md"


def _first_h1(md_path: Path) -> str | None:
    if not md_path.exists():
        return None
    with md_path.open(encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^#\s+(.+?)\s*$", line)
            if m:
                return m.group(1).strip()
    return None


def _front_matter(md_path: Path) -> dict:
    """Return a page's YAML front matter as a dict, or {} if it has none."""
    if not md_path.exists():
        return {}
    text = md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not m:
        return {}
    try:
        meta = yaml.safe_load(m.group(1))
    except yaml.YAMLError:
        return {}
    return meta if isinstance(meta, dict) else {}


def _front_matter_description(md_path: Path) -> str | None:
    """Return the `description:` from a page's YAML front matter, if any."""
    desc = _front_matter(md_path).get("description")
    if not isinstance(desc, str):
        return None
    return " ".join(desc.split()) or None


def _is_featured(md_path: Path) -> bool:
    """True when the page sets `llms_featured: true` in its front matter."""
    return _front_matter(md_path).get("llms_featured") is True


def _page_url(site_url: str, md_rel: str) -> str:
    base = site_url.rstrip("/")
    if md_rel == "index.md":
        path = ""
    elif md_rel.endswith("/index.md"):
        path = md_rel[: -len("index.md")]
    elif md_rel.endswith(".md"):
        path = md_rel[: -len(".md")] + "/"
    else:
        path = md_rel
    return f"{base}/{path}"


def _walk(node, out: list[tuple[str, str]]) -> None:
    """Collect (label, md_rel) leaves from a raw mkdocs nav structure."""
    if isinstance(node, list):
        for item in node:
            _walk(item, out)
    elif isinstance(node, dict):
        for label, value in node.items():
            if isinstance(value, str):
                out.append((label, value))
            else:
                _walk(value, out)


def render(site_name: str, site_url: str, site_description: str, nav: list, docs_dir: Path) -> str:
    lines: list[str] = [f"# {site_name}", ""]
    if site_description:
        lines += [f"> {site_description}", ""]
    lines += [
        "This file is a machine-readable index of the documentation, "
        "intended for LLMs and other automated consumers. "
        "Each link points to a single documentation page.",
        "",
    ]
    # The website's page for AI agents: what an agent can do with LimaCharlie,
    # the rules to follow and where a person must act.
    lines += [f"If you are an AI agent, read [LimaCharlie for AI agents]({AGENTS_PAGE_URL}) first.", ""]

    # Pages marked `llms_featured: true` are listed first, under "Start here",
    # so a reader that only skims the top of the file still finds them. They
    # stay in their own nav section below as well.
    all_leaves: list[tuple[str, str]] = []
    _walk(nav or [], all_leaves)
    featured = [(label, rel) for label, rel in all_leaves if _is_featured(docs_dir / rel)]
    if featured:
        lines += ["## Start here", ""]
        for label, md_rel in featured:
            url = _page_url(site_url, md_rel)
            description = _front_matter_description(docs_dir / md_rel)
            lines.append(f"- [{label}]({url}): {description}" if description else f"- [{label}]({url})")
        lines.append("")

    for entry in nav or []:
        if not isinstance(entry, dict):
            continue
        for section_label, section_value in entry.items():
            if isinstance(section_value, str):
                if "## Pages" not in lines:
                    lines += ["## Pages", ""]
                title = _first_h1(docs_dir / section_value) or section_label
                url = _page_url(site_url, section_value)
                lines.append(f"- [{title}]({url}): {section_label}")
                continue

            leaves: list[tuple[str, str]] = []
            _walk(section_value, leaves)
            if not leaves:
                continue
            lines += [f"## {section_label}", ""]
            for label, md_rel in leaves:
                title = _first_h1(docs_dir / md_rel) or label
                url = _page_url(site_url, md_rel)
                description = _front_matter_description(docs_dir / md_rel)
                if description:
                    lines.append(f"- [{label}]({url}): {description}")
                elif title.lower() == label.lower():
                    lines.append(f"- [{label}]({url})")
                else:
                    lines.append(f"- [{label}]({url}): {title}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def on_post_build(config, **_kwargs):
    """MkDocs entry point — runs after the site is built."""
    docs_dir = Path(config["docs_dir"])
    site_dir = Path(config["site_dir"])

    # mkdocs config exposes the parsed nav under 'nav' as the raw YAML structure
    # (a list of dicts/strings). The Navigation object lives elsewhere; we want
    # the raw form so we can preserve labels.
    nav = config.get("nav") or []

    content = render(
        site_name=config.get("site_name", "Documentation"),
        site_url=config.get("site_url", ""),
        site_description=config.get("site_description", ""),
        nav=nav,
        docs_dir=docs_dir,
    )

    out = site_dir / "llms.txt"
    out.write_text(content, encoding="utf-8")
    print(f"  llms.txt: wrote {out} ({out.stat().st_size} bytes)")
