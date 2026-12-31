"""Tests for the llms.txt hook: pages with a front-matter description list it."""

import os
import sys

REPO_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))

from llms_txt import render  # noqa: E402

SITE_URL = "https://docs.limacharlie.io/"


def _render(tmp_path, pages):
    for rel, body in pages.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    nav = [{"Guides": [{label: rel} for label, rel in (
        ("Plain", "plain.md"),
        ("Described", "described.md"),
        ("Broken front matter", "broken.md"),
    )]}]
    return render("Docs", SITE_URL, "A site", nav, tmp_path)


def test_description_is_listed_and_plain_pages_are_unchanged(tmp_path):
    out = _render(tmp_path, {
        "plain.md": "# Plain page\n\nBody.\n",
        "described.md": (
            "---\ndescription: >-\n  Set up with an assistant.\n  Two lines folded.\n---\n\n"
            "# Described page\n"
        ),
        "broken.md": "---\ndescription: [unclosed\n---\n\n# Broken page\n",
    })
    assert f"- [Plain]({SITE_URL}plain/): Plain page" in out
    assert f"- [Described]({SITE_URL}described/): Set up with an assistant. Two lines folded." in out
    # A front matter block that is not valid YAML falls back to the H1.
    assert f"- [Broken front matter]({SITE_URL}broken/): Broken page" in out


def test_featured_pages_are_listed_first(tmp_path):
    (tmp_path / "plain.md").write_text("# Plain page\n", encoding="utf-8")
    (tmp_path / "featured.md").write_text(
        "---\ndescription: Everything the product does.\nllms_featured: true\n---\n\n# Featured\n",
        encoding="utf-8",
    )
    (tmp_path / "not-featured.md").write_text(
        "---\nllms_featured: \"yes\"\n---\n\n# Not featured\n", encoding="utf-8",
    )
    nav = [
        {"Guides": [{"Plain": "plain.md"}, {"Not featured": "not-featured.md"}]},
        {"Later": [{"Featured": "featured.md"}]},
    ]
    out = render("Docs", SITE_URL, "A site", nav, tmp_path)
    line = f"- [Featured]({SITE_URL}featured/): Everything the product does."
    start = out.index("## Start here")
    # Listed under "Start here", before every nav section, and still in its own section.
    assert out.index(line) > start
    assert start < out.index("## Guides")
    assert out.count(line) == 2
    # Only a real boolean true features a page.
    assert out.count(f"- [Not featured]({SITE_URL}not-featured/)") == 1


def test_no_start_here_without_featured_pages(tmp_path):
    (tmp_path / "plain.md").write_text("# Plain page\n", encoding="utf-8")
    out = render("Docs", SITE_URL, "A site", [{"Guides": [{"Plain": "plain.md"}]}], tmp_path)
    assert "## Start here" not in out


def test_points_agents_to_the_website_page_for_agents(tmp_path):
    (tmp_path / "featured.md").write_text(
        "---\ndescription: Everything the product does.\nllms_featured: true\n---\n\n# Featured\n",
        encoding="utf-8",
    )
    text = render("Docs", SITE_URL, "", [{"Guides": [{"Featured": "featured.md"}]}], tmp_path)
    line = "[LimaCharlie for AI agents](https://limacharlie.io/agents.md)"
    # Near the top: before the featured pages and every nav section.
    assert text.index(line) < text.index("## Start here") < text.index("## Guides")
