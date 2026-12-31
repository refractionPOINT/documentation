"""Tests for the LCQL Pygments lexer (``hooks/lcql_lexer.py``).

The token vocabulary asserted here mirrors the LimaCharlie Query Language
(LCQL). The categories covered are:

* Comparison operators: ``==``/``is``, ``!=``/``is not``, ``contains``,
  ``matches``, ``starts with``, ``ends with``, ``cidr``, ``<``/``is lower than``,
  ``>``/``is greater than`` (and their ``not`` variants)
* Valueless operators: ``exists``, ``scope``, ``is public address`` /
  ``is private address`` (and ipv4/ipv6 variants)
* Platform and tag operators: ``is platform``, ``is tagged``
* Stateful operators: ``with child``, ``with descendant``, ``with events``
* Boolean operators: ``and`` (``&&``), ``or`` (``||``), ``not`` (``!``)
* Aggregation functions: ``COUNT``, ``COUNT_UNIQUE``, ``SUM``, ``AVG``,
  ``MIN``, ``MAX``, ``SUM_UNIQUE``, ``AVG_UNIQUE``
* Projection / sorting / limiting: ``AS``, ``GROUP BY``, ``ORDER BY``,
  ``LIMIT``, ``asc``, ``desc``
* Bounded time ranges: ``to``

Keep the lists below in sync with the query language: when LCQL gains an
operator or keyword, add it here so the lexer is verified to highlight it. The
lexer is cosmetic, so these tests guard highlighting coverage, not query
semantics.
"""

import os
import sys

import pytest
from pygments.token import Error, Keyword, Name, Number, Operator, Punctuation, String

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hooks"))

from lcql_lexer import LCQLLexer  # noqa: E402


# Word-form operators and keywords (multi-word operators such as "starts with"
# are tokenized word by word). Note: "in" comes from the sensor-selector
# expression syntax and "to" from the time-range syntax; both still appear in
# real LCQL queries.
GRAMMAR_KEYWORDS = [
    "and", "or", "not", "with", "child", "descendant", "events",
    "contains", "starts", "ends", "matches", "is", "cidr", "exists",
    "public", "private", "address", "ipv4", "ipv6", "platform", "tagged",
    "scope", "in", "to", "greater", "lower", "than",
]
# Projection / sorting / limiting keywords.
GRAMMAR_PROJECTION = ["AS", "GROUP", "BY", "ORDER", "LIMIT", "asc", "desc"]
# Aggregation functions.
GRAMMAR_AGGREGATIONS = [
    "COUNT", "COUNT_UNIQUE", "SUM", "AVG", "MIN", "MAX", "SUM_UNIQUE", "AVG_UNIQUE",
]
# Symbolic operators: comparison (==, !=, >, <) and boolean (&&, ||, !).
GRAMMAR_SYMBOLIC_OPERATORS = ["==", "!=", ">", "<", "&&", "||", "!"]

# Representative queries drawn from the documentation. They must tokenize
# cleanly (no Error tokens) to prove the lexer covers real LCQL.
EXAMPLE_QUERIES = [
    "-24h | plat == windows | * | event/* contains 'psexec'",
    "-24h | plat == windows | WEL | event/EVENT/EventData/* contains \"administrator\"",
    "-1h | * | NETWORK_CONNECTIONS | event/IP_ADDRESS is public address and "
    "event/PORT > 1024 | event/IP_ADDRESS as IP COUNT(event) as c "
    "GROUP BY(IP) ORDER BY(c desc) LIMIT 50",
    "-6h | plat == windows | NEW_PROCESS | event/FILE_PATH ends with \"cmd.exe\" "
    "with child (event/FILE_PATH ends with \"calc.exe\")",
    "-24h to -12h | 1a2b3c4d-1111-2222-3333-444455556666 | NEW_PROCESS | "
    "event/FILE_PATH ends with \".exe\"",
    "-24h | plat == windows | NETWORK_CONNECTIONS | * | routing/hostname as host "
    "COUNT(event) as conns SUM(event/NETWORK_ACTIVITY/BYTES_SENT) as total "
    "GROUP BY(host) ORDER BY(total desc)",
    "-24h | * | FILE_GET_REP | * | routing/hostname as host AVG(event/FILE_SIZE) as avg "
    "MIN(event/FILE_SIZE) as lo MAX(event/FILE_SIZE) as hi GROUP BY(host) ORDER BY(hi desc)",
    "-1h | * | flow | * | routing/hostname as host SUM(event/bytes_sent) as sent "
    "SUM_UNIQUE(event/bytes_sent) as distinct_sent AVG(event/bytes_sent) as avg_sent "
    "AVG_UNIQUE(event/bytes_sent) as avg_distinct GROUP BY(host) ORDER BY(host)",
]


def _first_significant_token(text):
    """Return the (token_type, value) of the first non-whitespace token."""
    for tok, val in LCQLLexer().get_tokens(text):
        if val.strip():
            return tok, val
    raise AssertionError(f"no significant token produced for {text!r}")


@pytest.mark.parametrize("keyword", GRAMMAR_KEYWORDS)
def test_grammar_keyword_is_highlighted(keyword):
    tok, _ = _first_significant_token(keyword)
    assert tok in Keyword, f"{keyword!r} tokenized as {tok}, expected a Keyword"


@pytest.mark.parametrize("keyword", GRAMMAR_PROJECTION)
def test_projection_keyword_is_highlighted(keyword):
    tok, _ = _first_significant_token(keyword)
    assert tok in Keyword, f"{keyword!r} tokenized as {tok}, expected a Keyword"


@pytest.mark.parametrize("agg", GRAMMAR_AGGREGATIONS)
def test_aggregation_function_is_highlighted(agg):
    # Only recognized in call position, e.g. COUNT(event).
    tok, val = _first_significant_token(f"{agg}(event)")
    assert tok in Name.Function, f"{agg!r} tokenized as {tok}, expected Name.Function"
    assert val == agg, f"aggregation split: got {val!r}, expected {agg!r}"


@pytest.mark.parametrize("op", GRAMMAR_SYMBOLIC_OPERATORS)
def test_symbolic_operator_is_highlighted(op):
    tok, _ = _first_significant_token(op)
    assert tok in Operator, f"{op!r} tokenized as {tok}, expected Operator"


def test_field_path_is_name_variable():
    tok, val = _first_significant_token("event/EVENT/EventData/TargetUserName")
    assert tok in Name.Variable
    assert val == "event/EVENT/EventData/TargetUserName"


def test_subtree_wildcard_path():
    tok, val = _first_significant_token("event/EVENT/EventData/*")
    assert tok in Name.Variable
    assert val == "event/EVENT/EventData/*"


def test_double_quoted_string_is_case_insensitive_literal():
    tok, _ = _first_significant_token('"temp"')
    assert tok in String


def test_single_quoted_string_is_case_sensitive_literal():
    tok, _ = _first_significant_token("'Temp'")
    assert tok in String


@pytest.mark.parametrize("duration", ["-24h", "-90m", "-1h30m", "-168h"])
def test_relative_duration_is_number(duration):
    tok, _ = _first_significant_token(duration)
    assert tok in Number


def test_sensor_id_stays_a_single_token():
    uuid = "1a2b3c4d-1111-2222-3333-444455556666"
    tok, val = _first_significant_token(uuid)
    assert tok in Name.Constant
    assert val == uuid


@pytest.mark.parametrize("query", EXAMPLE_QUERIES)
def test_example_queries_have_no_error_tokens(query):
    tokens = list(LCQLLexer().get_tokens(query))
    assert all(tok is not Error for tok, _ in tokens), (
        f"query produced Error tokens: {query!r}"
    )


@pytest.mark.parametrize(
    "text",
    [
        "sum_bytes", "summary", "SUMMARY(event)", "COUNTER(event)",
        "minute", "max_bytes", "average", "MINUTE(event)", "MAXIMUM(event)", "AVERAGE(event)",
    ],
)
def test_name_starting_with_aggregation_is_not_a_function(text):
    # An aggregation name is only a function directly before "(": a field or
    # alias that merely starts with one keeps its full name as a single token.
    tok, val = _first_significant_token(text)
    assert tok not in Name.Function, f"{text!r} tokenized as {tok}"
    assert val == text.split("(")[0]


def test_sum_in_projection_is_highlighted_as_function():
    tokens = [
        (tok, val)
        for tok, val in LCQLLexer().get_tokens("SUM(event/FILE_SIZE) as total")
        if val.strip()
    ]
    assert tokens[0] == (Name.Function, "SUM")
    assert tokens[2] == (Name.Variable, "event/FILE_SIZE")


@pytest.mark.parametrize(
    "text",
    [
        "sum(event/FILE_SIZE)", "Sum(event/FILE_SIZE)", "count(event)", "count_unique(routing/sid)",
        "avg(event/FILE_SIZE)", "Min(event/FILE_SIZE)", "mAx(event/FILE_SIZE)",
    ],
)
def test_lowercase_aggregation_is_highlighted(text):
    # LCQL keywords are case-insensitive: lowercase calls are functions too.
    tokens = [
        (tok, val)
        for tok, val in LCQLLexer().get_tokens(text)
        if val.strip()
    ]
    assert tokens[0] == (Name.Function, text.split("(")[0])


@pytest.mark.parametrize("fn", ["AVG", "MIN", "MAX"])
def test_value_aggregation_in_projection_is_highlighted_as_function(fn):
    tokens = [
        (tok, val)
        for tok, val in LCQLLexer().get_tokens(f"{fn}(event/FILE_SIZE) as {fn.lower()}")
        if val.strip()
    ]
    assert tokens[0] == (Name.Function, fn)
    assert tokens[2] == (Name.Variable, "event/FILE_SIZE")
    # An alias spelled like an aggregation is not followed by "(", so it is
    # not a function.
    assert tokens[-1][0] not in Name.Function


@pytest.mark.parametrize(
    "text",
    ["sum_unique(event/bytes_sent)", "Sum_Unique(event/bytes_sent)", "avg_unique(event/bytes_sent)", "AVG_unique(event/bytes_sent)"],
)
def test_unique_aggregation_is_one_function_token_in_any_case(text):
    # SUM_UNIQUE and AVG_UNIQUE must match whole, before their SUM and AVG
    # prefixes, in any case.
    tokens = [(tok, val) for tok, val in LCQLLexer().get_tokens(text) if val.strip()]
    assert tokens[0] == (Name.Function, text.split("(")[0])
    assert tokens[1] == (Punctuation, "(")


@pytest.mark.parametrize("name", ["SUM_UNIQUEX", "sum_unique_bytes", "AVG_UNIQUE", "avg_uniqueness(event)"])
def test_unique_aggregation_lookalike_is_not_a_function(name):
    # A name that only starts with SUM_UNIQUE or AVG_UNIQUE, or one not
    # followed by "(", stays a single plain name.
    tokens = [(tok, val) for tok, val in LCQLLexer().get_tokens(f"{name} as x") if val.strip()]
    assert tokens[0][0] not in Name.Function, f"{name!r} tokenized as {tokens[0]}"
    assert tokens[0][1] == name.split("(")[0]
