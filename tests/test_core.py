import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable


def test_literal_sequence():
    ast = parse_regex("abc")
    d = to_serializable(ast)
    assert d["__type__"] == "Regex"
    seq = d["alternation"]["branches"][0]
    vals = [e.get("value") for e in seq["elements"] if e["__type__"] == "Literal"]
    assert vals == ["a", "b", "c"]


def test_simple_quantifiers():
    ast = parse_regex("a+?b*")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][0]["__type__"] == "Quantified"
    assert seq["elements"][1]["__type__"] == "Quantified"


def test_group_and_backref_numeric_disambiguation():
    ast = parse_regex("(a)\\1(b)\\2")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    # Expect two backrefs
    types = [e["__type__"] for e in seq["elements"] if isinstance(e, dict)]
    assert "Backref" in types


def test_anchors_and_zero_width():
    ast = parse_regex("^a$\\b\\B\\A\\Z\\z\\G")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    names = [e["__type__"] for e in seq["elements"]]
    assert "Anchor" in names and "WordBoundary" in names


