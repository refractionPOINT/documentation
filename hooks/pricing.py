"""MkDocs hook: show LimaCharlie prices from the public Pricing API.

Pages never type a price. They write a placeholder, and the build replaces it
with what ``GET https://api.limacharlie.io/v1/pricing`` returns (anonymous, so
these are the standard list prices):

``[[price:<key>]]``
    The list price of a product, such as ``$0.80``. The API's own precision is
    kept (``$0.085714``): a price is never rounded to a number billing does not
    charge.
``[[unit:<key>]]``
    What that price is per, as the API names it (``repository/month``, ``GB``).
``[[free:<key>]]``
    The size of the product's free allowance (``10``), without its unit.
``[[tier:<TOKEN>:<key>]]``
    The price of a product on a Builder Program tier (``[[tier:T1:edr]]``).
``[[tier-minimum:<TOKEN>]]``
    The monthly minimum spend of a Builder Program tier.
``[[pricing-table]]``
    A table of every current list price. Must be alone on its line.

There is deliberately no fallback price and no scheduled rebuild. If the API
cannot be reached or answers with something that is not the documented shape, or
a page uses a placeholder that names no product, the build fails and says which
page and which placeholder. The previous GitHub Pages deployment keeps serving.

The substitution runs as a Python-Markdown preprocessor, after
``pymdownx.snippets`` has pulled in ``docs/includes/``, so placeholders in an
included file are replaced too. Fenced code blocks and inline code are never
touched: the example JSON on the Pricing API page stays as written.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from markdown.extensions import Extension
from markdown.preprocessors import Preprocessor
from mkdocs.exceptions import PluginError

# GET /v1/pricing is anonymous and returns list prices for the default region.
# Overridable (including with a file:// URL) so a build can run against a
# recorded response; the override is never used by CI or the deploy.
PRICING_API_URL = "https://api.limacharlie.io/v1/pricing?region=usa"
URL_ENV = "LC_PRICING_API_URL"

ATTEMPTS = 3
TIMEOUT_SECONDS = 20
BACKOFF_SECONDS = 2

# Contract: dollars as decimal strings with at least 2 and at most 6 decimals.
MONEY_RE = re.compile(r"^\d+\.\d{2,6}$")
PERCENT_RE = re.compile(r"^\d+(\.\d+)?$")


class PricingError(PluginError):
    """The pricing data or a placeholder is unusable. Fails the build."""


# --------------------------------------------------------------------------
# Fetching and validating the API response
# --------------------------------------------------------------------------


@dataclass
class Allowance:
    quantity: int
    unit: str
    mode: str
    description: str


@dataclass
class Product:
    key: str
    name: str
    unit: str
    price: str
    list_price: str
    free: Allowance | None


@dataclass
class Tier:
    token: str
    name: str
    monthly_minimum: str
    products: dict[str, str] = field(default_factory=dict)  # key -> price


@dataclass
class Pricing:
    products: dict[str, Product]  # in API order
    tiers: dict[str, Tier]


def _obj(value, where):
    if not isinstance(value, dict):
        raise PricingError(f"pricing API: {where} is not an object")
    return value


def _list(value, where):
    if not isinstance(value, list):
        raise PricingError(f"pricing API: {where} is not an array")
    return value


def _str(value, where):
    if not isinstance(value, str) or not value:
        raise PricingError(f"pricing API: {where} is not a non-empty string")
    return value


def _money(value, where):
    text = _str(value, where)
    if not MONEY_RE.match(text):
        raise PricingError(f'pricing API: {where} "{text}" is not a dollar amount')
    return text


def _count(value, where):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise PricingError(f"pricing API: {where} is not a non-negative integer")
    return value


def _allowance(value, where) -> Allowance | None:
    if value is None:
        return None
    free = _obj(value, where)
    description = free.get("description", "")
    if not isinstance(description, str):
        raise PricingError(f"pricing API: {where}.description is not a string")
    return Allowance(
        quantity=_count(free.get("quantity"), f"{where}.quantity"),
        unit=_str(free.get("unit"), f"{where}.unit"),
        mode=_str(free.get("mode"), f"{where}.mode"),
        description=" ".join(description.split()),
    )


def parse_pricing(data) -> Pricing:
    """Validate a ``GET /v1/pricing`` response and keep what the docs use."""
    root = _obj(data, "response")
    # Pin what the docs show: standard list prices, in the default region. A
    # credentialed or differently scoped answer must not be published as list.
    context = _obj(root.get("context"), "context")
    if (context.get("kind"), context.get("custom_pricing"), context.get("region")) != ("public", False, "usa"):
        raise PricingError(
            "pricing API: expected the public list prices for region usa, got "
            f'kind={context.get("kind")!r} region={context.get("region")!r} '
            f'custom_pricing={context.get("custom_pricing")!r}'
        )
    if root.get("currency") != "USD":
        raise PricingError(f'pricing API: currency is {root.get("currency")!r}, expected "USD"')

    products: dict[str, Product] = {}
    for i, raw in enumerate(_list(root.get("products"), "products")):
        item = _obj(raw, f"products[{i}]")
        key = _str(item.get("key"), f"products[{i}].key")
        where = f'product "{key}"'
        if key in products:
            raise PricingError(f"pricing API: duplicate {where}")
        products[key] = Product(
            key=key,
            name=_str(item.get("name"), f"{where}.name"),
            unit=_str(item.get("unit"), f"{where}.unit"),
            price=_money(item.get("price"), f"{where}.price"),
            list_price=_money(item.get("list_price"), f"{where}.list_price"),
            free=_allowance(item.get("free"), f"{where}.free"),
        )
    if not products:
        raise PricingError("pricing API: products is empty")

    tiers: dict[str, Tier] = {}
    for i, raw in enumerate(_list(root.get("programs"), "programs")):
        program = _obj(raw, f"programs[{i}]")
        pwhere = f'program "{program.get("key")}"'
        for j, traw in enumerate(_list(program.get("tiers"), f"{pwhere}.tiers")):
            tier = _obj(traw, f"{pwhere}.tiers[{j}]")
            token = _str(tier.get("token"), f"{pwhere}.tiers[{j}].token")
            twhere = f'{pwhere} tier "{token}"'
            if token in tiers:
                raise PricingError(f"pricing API: duplicate {twhere}")
            tier_products: dict[str, str] = {}
            for k, praw in enumerate(_list(tier.get("products"), f"{twhere}.products")):
                tp = _obj(praw, f"{twhere}.products[{k}]")
                pkey = _str(tp.get("key"), f"{twhere}.products[{k}].key")
                discount = _str(tp.get("discount_percent"), f'{twhere} product "{pkey}".discount_percent')
                if not PERCENT_RE.match(discount):
                    raise PricingError(
                        f'pricing API: {twhere} product "{pkey}".discount_percent "{discount}" is not a percentage'
                    )
                tier_products[pkey] = _money(tp.get("price"), f'{twhere} product "{pkey}".price')
            tiers[token] = Tier(
                token=token,
                name=_str(tier.get("name"), f"{twhere}.name"),
                monthly_minimum=_money(tier.get("monthly_minimum"), f"{twhere}.monthly_minimum"),
                products=tier_products,
            )
    return Pricing(products=products, tiers=tiers)


def fetch_pricing(url: str = PRICING_API_URL, *, attempts: int = ATTEMPTS,
                  urlopen=urllib.request.urlopen, sleep=time.sleep) -> Pricing:
    """Fetch and validate the pricing, retrying a flaky network a few times."""
    body = None
    last: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(url, headers={
                "Accept": "application/json",
                "User-Agent": "limacharlie-docs-build",
            })
            with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                body = response.read()
            break
        except (urllib.error.URLError, OSError, http.client.HTTPException) as err:
            last = err
            # A 4xx (a moved route, a bad request) will not heal by retrying; 429 will.
            if isinstance(err, urllib.error.HTTPError) and 400 <= err.code < 500 and err.code != 429:
                break
            if attempt < attempts:
                sleep(BACKOFF_SECONDS * attempt)
    if body is None:
        raise PricingError(f"pricing API {url} is unreachable: {last}")
    try:
        data = json.loads(body)
    except ValueError as err:
        raise PricingError(f"pricing API {url} did not return JSON: {err}") from err
    return parse_pricing(data)


# --------------------------------------------------------------------------
# Formatting
# --------------------------------------------------------------------------


def format_money(amount: str) -> str:
    """``"1000.00"`` -> ``"$1,000.00"``. The API's decimals are kept as they are."""
    whole, _, decimals = amount.partition(".")
    return f"${int(whole):,}.{decimals}"


def _no_math(text: str) -> str:
    """Write dollar signs as a character reference.

    ``pymdownx.arithmatex`` reads ``$...$`` as inline math, so two prices in one
    paragraph (``**$1 per month**, billed at **$1/30**``) would be rendered as
    a formula. The reference shows as ``$`` and is invisible to that rule.
    """
    return text.replace("$", "&#36;")


def _cell(text: str) -> str:
    """Make text safe for one Markdown table cell."""
    return " ".join(text.split()).replace("|", "\\|")


def render_table(pricing: Pricing) -> list[str]:
    """Markdown table of every list price, in the API's order."""
    rows = ["| Product | Price | Per | Free allowance |", "|---|---|---|---|"]
    for product in pricing.products.values():
        free = _cell(product.free.description) if product.free and product.free.description else ""
        rows.append(
            f"| {_cell(product.name)} | {_no_math(format_money(product.list_price))} | "
            f"{_cell(product.unit)} | {free} |"
        )
    return rows


# --------------------------------------------------------------------------
# Placeholder substitution
# --------------------------------------------------------------------------

KINDS = ("pricing-table", "price", "unit", "free", "tier-minimum", "tier")
# Anything that starts like a placeholder is one, so a typo fails the build
# instead of shipping as literal text.
PLACEHOLDER_RE = re.compile(r"\[\[(" + "|".join(KINDS) + r")(?::([^\[\]\n]*))?\]\]")
LOOSE_RE = re.compile(r"\[\[(?:" + "|".join(KINDS) + r")\b[^\[\]\n]*\]\]")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")


def _lookup(pricing: Pricing, kind: str, arg: str | None) -> str:
    """The text for one placeholder, or PricingError saying what is wrong."""
    parts = arg.split(":") if arg is not None else []
    if kind == "pricing-table":
        raise PricingError("[[pricing-table]] must be alone on its line")
    if kind in ("price", "unit", "free"):
        if len(parts) != 1 or not parts[0]:
            raise PricingError(f"[[{kind}:<product key>]] takes one product key")
        product = pricing.products.get(parts[0])
        if product is None:
            raise PricingError(f'the Pricing API has no product "{parts[0]}"')
        if kind == "price":
            return format_money(product.list_price)
        if kind == "unit":
            return product.unit
        if product.free is None:
            raise PricingError(f'product "{parts[0]}" has no free allowance')
        return f"{product.free.quantity:,}"
    if kind == "tier-minimum":
        if len(parts) != 1 or not parts[0]:
            raise PricingError("[[tier-minimum:<tier>]] takes one tier token")
        tier = pricing.tiers.get(parts[0])
        if tier is None:
            raise PricingError(f'the Pricing API has no Builder Program tier "{parts[0]}"')
        return format_money(tier.monthly_minimum)
    # tier
    if len(parts) != 2 or not all(parts):
        raise PricingError("[[tier:<tier>:<product key>]] takes a tier token and a product key")
    tier = pricing.tiers.get(parts[0])
    if tier is None:
        raise PricingError(f'the Pricing API has no Builder Program tier "{parts[0]}"')
    if parts[1] not in tier.products:
        raise PricingError(f'Builder Program tier "{parts[0]}" has no product "{parts[1]}"')
    return format_money(tier.products[parts[1]])


def _substitute_text(text: str, pricing: Pricing, where: str) -> str:
    def replace(match: re.Match) -> str:
        try:
            return _no_math(_lookup(pricing, match.group(1), match.group(2)))
        except PricingError as err:
            raise PricingError(f"{where}: {match.group(0)}: {err}") from None

    out = PLACEHOLDER_RE.sub(replace, text)
    stray = LOOSE_RE.search(out)
    if stray:
        raise PricingError(f"{where}: {stray.group(0)}: not a valid price placeholder")
    return out


def substitute(lines: list[str], pricing: Pricing, page: str) -> list[str]:
    """Replace placeholders in Markdown lines, skipping code."""
    out: list[str] = []
    fence: tuple[str, int] | None = None
    for number, line in enumerate(lines, 1):
        # Line numbers would mislead: includes are already inlined and front
        # matter is already stripped. The text of the line finds it.
        where = f"{page}, line {line.strip()[:80]!r}"
        marker = FENCE_RE.match(line)
        if fence is not None:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= fence[1] \
                    and not line.strip().strip(fence[0]):
                fence = None
            out.append(line)
            continue
        if marker:
            fence = (marker.group(1)[0], len(marker.group(1)))
            out.append(line)
            continue
        if line.strip() == "[[pricing-table]]":
            indent = line[: len(line) - len(line.lstrip())]
            out.extend([""] + [indent + row for row in render_table(pricing)] + [""])
            continue
        # Text between inline code spans only.
        pieces: list[str] = []
        last = 0
        for span in CODE_SPAN_RE.finditer(line):
            pieces.append(_substitute_text(line[last:span.start()], pricing, where))
            pieces.append(span.group(0))
            last = span.end()
        pieces.append(_substitute_text(line[last:], pricing, where))
        out.append("".join(pieces))
    return out


# --------------------------------------------------------------------------
# MkDocs wiring
# --------------------------------------------------------------------------

_STATE: dict = {"pricing": None, "page": "<unknown page>"}


class _PricingPreprocessor(Preprocessor):
    def run(self, lines):
        pricing = _STATE["pricing"]
        if pricing is None:
            raise PricingError("pricing data was not loaded before the pages were rendered")
        return substitute(lines, pricing, _STATE["page"])


class PricingExtension(Extension):
    def extendMarkdown(self, md):
        # 32 is pymdownx.snippets, 25 is fenced code: after the includes are
        # inlined, before code blocks are stashed (they are skipped here).
        md.preprocessors.register(_PricingPreprocessor(md), "limacharlie_pricing", 31)


def on_config(config, **_kwargs):
    """Fetch the prices once per process and register the substitution."""
    if _STATE["pricing"] is None:
        url = os.environ.get(URL_ENV) or PRICING_API_URL
        _STATE["pricing"] = fetch_pricing(url)
        print(f"  pricing: {len(_STATE['pricing'].products)} products from {url}")
    if not any(isinstance(ext, PricingExtension) for ext in config["markdown_extensions"]):
        config["markdown_extensions"].append(PricingExtension())
    return config


def on_page_markdown(markdown, page, config, **_kwargs):
    """Remember which page is rendering, for error messages."""
    src = page.file.src_uri
    _STATE["page"] = f"docs/{src}"
    # Other hooks read the raw source: llms.txt takes each page's first H1 and
    # the release feeds parse the release notes pages. Substituted text would
    # not reach them, so a placeholder there is refused.
    h1 = next((line for line in markdown.splitlines() if re.match(r"^#\s", line)), "")
    if LOOSE_RE.search(h1):
        raise PricingError(f"docs/{src}: the page title uses a price placeholder; llms.txt reads it unsubstituted")
    if src.startswith("10-release-notes/") and LOOSE_RE.search(markdown):
        raise PricingError(f"docs/{src}: release notes feed the release feeds unsubstituted; do not use price placeholders")
    for name, value in (page.meta or {}).items():
        if isinstance(value, str) and LOOSE_RE.search(value):
            raise PricingError(
                f"docs/{src}: front matter '{name}' uses a price placeholder; "
                "front matter also feeds llms.txt, which is not substituted"
            )
    return None
