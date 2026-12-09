"""Tests for the pricing hook (``hooks/pricing.py``).

Prices in the docs come from the public Pricing API at build time. These tests
run against ``fixtures/pricing_api.json``, a recorded response, and never touch
the network. They guard the properties that matter to a reader:

* a placeholder becomes the price the API returns, with the API's precision;
* code is never rewritten (the example JSON on the Pricing API page stays);
* a wrong key, a malformed placeholder or a bad response fails the build
  instead of publishing a wrong or missing price.
"""

import copy
import http.client
import json
import os
import sys
import urllib.error

import markdown
import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))

import pricing  # noqa: E402

with open(os.path.join(HERE, "fixtures", "pricing_api.json"), encoding="utf-8") as fh:
    RECORDED = json.load(fh)


@pytest.fixture(autouse=True)
def _isolated_state(monkeypatch):
    """The hook keeps per-build state in a module global; give each test its own."""
    monkeypatch.setattr(pricing, "_STATE", dict(pricing._STATE))


@pytest.fixture()
def prices():
    return pricing.parse_pricing(copy.deepcopy(RECORDED))


def render(text, prices, page="docs/x.md"):
    """Substituted Markdown, with the dollar character reference shown as ``$``."""
    out = "\n".join(pricing.substitute(text.split("\n"), prices, page))
    return out.replace("&#36;", "$")


# --- substitution and formatting ---------------------------------------------


def test_prices_keep_the_precision_the_api_returns(prices):
    out = render(
        "Email [[price:email_security]], storage [[price:artifact_storage]], "
        "retention [[price:retention_extended]], setup [[price:custom_branding_setup]].",
        prices,
    )
    assert out == (
        "Email $1.00, storage $0.085714, retention $0.047, setup $1,000.00."
    )


def test_unit_free_and_tier_placeholders(prices):
    out = render(
        "[[unit:code_security]] | [[free:email_security]] | "
        "[[tier:T1:edr]] | [[tier-minimum:T1]] | [[tier:T13YD:edr]]",
        prices,
    )
    assert out == "repository/month | 10 | $2.85 | $1,000.00 | $2.56"


def test_list_price_is_shown_not_the_context_price():
    data = copy.deepcopy(RECORDED)
    edr = next(p for p in data["products"] if p["key"] == "edr")
    edr["price"] = "2.10"
    parsed = pricing.parse_pricing(data)
    assert render("[[price:edr]]", parsed) == "$3.00"


def test_derived_figure_is_written_with_placeholders_not_computed(prices):
    assert render("[[price:email_security]]/30 per day", prices) == "$1.00/30 per day"


def test_two_prices_in_one_paragraph_are_not_read_as_math(prices):
    """Regression: arithmatex turned ``$1 ... $1/30`` into a formula, hiding both prices."""
    md = markdown.Markdown(
        extensions=["pymdownx.arithmatex", pricing.PricingExtension()],
        extension_configs={"pymdownx.arithmatex": {"generic": True}},
    )
    pricing._STATE.update(pricing=prices, page="docs/x.md")
    html = md.convert(
        "Costs **[[price:email_security]] per mailbox per month**, "
        "billed daily at **[[price:email_security]]/30 per mailbox-day**."
    )
    assert "arithmatex" not in html
    assert html.count("&#36;1.00") == 2


# --- code is never touched ----------------------------------------------------


def test_fenced_and_inline_code_are_left_alone(prices):
    text = "\n".join([
        "Real: [[price:edr]] and `[[price:edr]]` and ``[[unit:edr]]``.",
        "```json",
        '{"price": "[[price:edr]]"}',
        "```",
        "~~~~",
        "[[price:nope]]",
        "~~~~",
        "After: [[price:edr]]",
    ])
    assert render(text, prices).split("\n") == [
        "Real: $3.00 and `[[price:edr]]` and ``[[unit:edr]]``.",
        "```json",
        '{"price": "[[price:edr]]"}',
        "```",
        "~~~~",
        "[[price:nope]]",
        "~~~~",
        "After: $3.00",
    ]


def test_a_shorter_fence_does_not_close_a_longer_one(prices):
    text = "````md\n```\n[[price:edr]]\n```\n````\n[[price:edr]]"
    assert render(text, prices).split("\n")[2] == "[[price:edr]]"
    assert render(text, prices).split("\n")[-1] == "$3.00"


# --- errors name the page and the placeholder ----------------------------------


@pytest.mark.parametrize("text, message", [
    ("[[price:nope]]", 'no product "nope"'),
    ("[[tier:T9:edr]]", 'no Builder Program tier "T9"'),
    ("[[tier:T1:nope]]", 'tier "T1" has no product "nope"'),
    ("[[tier-minimum:T9]]", 'no Builder Program tier "T9"'),
    ("[[free:app_control]]", "has no free allowance"),
    ("[[price]]", "takes one product key"),
    ("[[price-edr]]", "not a valid price placeholder"),
    ("[[price:edr:extra]]", "takes one product key"),
    ("[[tier:T1]]", "takes a tier token and a product key"),
    ("text [[pricing-table]] text", "must be alone on its line"),
])
def test_unusable_placeholder_fails_with_page_and_text(prices, text, message):
    with pytest.raises(pricing.PricingError) as err:
        render("fine\n" + text, prices, page="docs/some/page.md")
    assert "docs/some/page.md" in str(err.value)
    assert text.strip()[:20] in str(err.value)  # the offending line, since line numbers would mislead
    assert "[[" in str(err.value)
    assert message in str(err.value)


# --- the table ------------------------------------------------------------------


def test_pricing_table_lists_every_product_with_exact_prices(prices):
    out = render("Intro\n\n    [[pricing-table]]\n\nOutro", prices).split("\n")
    rows = [line.strip() for line in out if line.strip().startswith("|")]
    assert rows[0] == "| Product | Price | Per | Free allowance |"
    # header + separator + one row per product
    assert len(rows) == 2 + len(RECORDED["products"])
    assert "| Artifact storage | $0.085714 | GB-month |  |" in rows
    assert "| Extended retention | $0.047 | GB-month |  |" in rows
    # The indent of the placeholder carries over, so it works inside an admonition.
    assert all(line.startswith("    |") for line in out if "|" in line)


def test_table_cells_survive_pipes_and_newlines_in_api_text():
    data = copy.deepcopy(RECORDED)
    data["products"][0]["name"] = "A | B"
    data["products"][0]["free"]["description"] = "line one\nline | two"
    row = pricing.render_table(pricing.parse_pricing(data))[2].replace("&#36;", "$")
    assert row.startswith("| A \\| B | $3.00 | endpoint/month | line one line \\| two |")


def test_substituted_table_renders_as_an_html_table_through_markdown(prices):
    md = markdown.Markdown(extensions=["tables", pricing.PricingExtension()])
    pricing._STATE.update(pricing=prices, page="docs/x.md")
    html = md.convert("# Prices\n\n[[pricing-table]]\n\nEmail: [[price:email_security]]")
    assert html.count("<tr>") == 1 + len(RECORDED["products"])
    assert "<p>Email: &#36;1.00</p>" in html


# --- response validation -----------------------------------------------------------


def _broken(mutate):
    data = copy.deepcopy(RECORDED)
    mutate(data)
    return data


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d.update(currency="EUR"), "currency"),
    (lambda d: d["context"].update(kind="user"), "public list prices for region usa"),
    (lambda d: d["context"].update(region="europe"), "public list prices for region usa"),
    (lambda d: d["context"].update(custom_pricing=True), "public list prices for region usa"),
    (lambda d: d.pop("context"), "context is not an object"),
    (lambda d: d["products"][0].update(price="3"), "is not a dollar amount"),
    (lambda d: d["products"][0].update(price="0.1234567"), "is not a dollar amount"),
    (lambda d: d["products"][0].update(price=3.0), "not a non-empty string"),
    (lambda d: d["products"][0].pop("unit"), "unit"),
    (lambda d: d["products"].append(copy.deepcopy(d["products"][0])), "duplicate"),
    (lambda d: d.update(products=[]), "products is empty"),
    (lambda d: d.update(products="oops"), "not an array"),
    (lambda d: d["products"][0]["free"].update(quantity=-1), "non-negative integer"),
    (lambda d: d["programs"][0]["tiers"][0].update(monthly_minimum="free"), "monthly_minimum"),
    (lambda d: d["programs"][0]["tiers"][0]["products"][0].update(discount_percent="a lot"), "percentage"),
])
def test_invalid_response_is_rejected(mutate, message):
    with pytest.raises(pricing.PricingError) as err:
        pricing.parse_pricing(_broken(mutate))
    assert message in str(err.value)


def test_response_that_is_not_an_object_is_rejected():
    with pytest.raises(pricing.PricingError):
        pricing.parse_pricing([RECORDED])


class _Response:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.body


def test_fetch_retries_then_succeeds():
    calls = []

    def urlopen(request, timeout):
        calls.append(request.full_url)
        if len(calls) < 3:
            raise urllib.error.URLError("temporary failure")
        return _Response(json.dumps(RECORDED).encode())

    result = pricing.fetch_pricing("https://example.test/v1/pricing", urlopen=urlopen, sleep=lambda s: None)
    assert len(calls) == 3
    assert result.products["email_security"].list_price == "1.00"


def test_fetch_fails_when_the_api_stays_unreachable():
    calls = []

    def urlopen(request, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(request.full_url, 503, "unavailable", {}, None)

    with pytest.raises(pricing.PricingError) as err:
        pricing.fetch_pricing("https://example.test/v1/pricing", urlopen=urlopen, sleep=lambda s: None)
    assert len(calls) == pricing.ATTEMPTS
    assert "unreachable" in str(err.value)


def test_fetch_does_not_retry_a_client_error_but_does_retry_a_truncated_body():
    calls = []

    def moved(request, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(request.full_url, 404, "not found", {}, None)

    with pytest.raises(pricing.PricingError, match="unreachable"):
        pricing.fetch_pricing("https://example.test/x", urlopen=moved, sleep=lambda s: None)
    assert len(calls) == 1

    attempts = []

    class Truncated(_Response):
        def read(self):
            if len(attempts) < 2:
                raise http.client.IncompleteRead(b"{")
            return json.dumps(RECORDED).encode()

    def flaky(request, timeout):
        attempts.append(1)
        return Truncated(b"")

    assert pricing.fetch_pricing("https://example.test/x", urlopen=flaky, sleep=lambda s: None).products


def test_fetch_fails_on_a_response_that_is_not_json():
    def urlopen(request, timeout):
        return _Response(b"<html>maintenance</html>")

    with pytest.raises(pricing.PricingError) as err:
        pricing.fetch_pricing("https://example.test/v1/pricing", urlopen=urlopen, sleep=lambda s: None)
    assert "did not return JSON" in str(err.value)


# --- MkDocs wiring ---------------------------------------------------------------------


class _File:
    src_uri = "7-administration/billing/pricing-api.md"


class _Page:
    file = _File()

    def __init__(self, meta):
        self.meta = meta


def test_title_and_release_notes_placeholders_are_refused_because_other_hooks_read_raw_source():
    with pytest.raises(pricing.PricingError, match="page title"):
        pricing.on_page_markdown("Intro\n\n# Costs [[price:edr]]\n", _Page({}), {})
    notes = _Page({})
    notes.file = type("F", (), {"src_uri": "10-release-notes/web-app.md"})()
    with pytest.raises(pricing.PricingError, match="release notes"):
        pricing.on_page_markdown("# Web app\n\nNow [[price:edr]]\n", notes, {})
    # A placeholder in the body of an ordinary page is the normal case.
    assert pricing.on_page_markdown("# Costs\n\n[[price:edr]]\n", _Page({}), {}) is None


def test_front_matter_placeholder_is_refused_because_llms_txt_would_leak_it():
    with pytest.raises(pricing.PricingError) as err:
        pricing.on_page_markdown("body", _Page({"description": "From [[price:edr]]"}), {})
    assert "docs/7-administration/billing/pricing-api.md" in str(err.value)
    assert pricing.on_page_markdown("body", _Page({"description": "No prices"}), {}) is None


def test_snippet_included_text_is_substituted_after_the_include(prices, tmp_path):
    include = tmp_path / "inc.md"
    include.write_text("Included at [[price:code_security]]\n", encoding="utf-8")
    md = markdown.Markdown(extensions=[
        "pymdownx.snippets",
        pricing.PricingExtension(),
    ], extension_configs={"pymdownx.snippets": {"base_path": [str(tmp_path)]}})
    pricing._STATE.update(pricing=prices, page="docs/x.md")
    assert "Included at &#36;0.80" in md.convert('--8<-- "inc.md"')
