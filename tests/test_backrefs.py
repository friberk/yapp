import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable
from yapp.errors import UnknownGroupNumber


def test_numeric_ambiguous_outside_cc_single_digit_is_backref_error():
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r"(a)\1\8")


def test_single_digit_backrefs_invalid_raise():
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r"\1")
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r"\9")


def test_multi_digit_switches_from_octal_to_backref_when_defined_left():
    # First \11 is octal (11th not yet defined); second \11 becomes backref
    pattern = r"(a)(a)(a)(a)(a)(a)(a)(a)(a)(a)\11(a)(a)(b)\11"
    ast = parse_regex(pattern)
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    # Expect at least one Backref at the end
    assert seq["elements"][-1]["__type__"] == "Backref"


def test_cc_numeric_are_octal():
    ast = parse_regex(r"[\1][\12][\123][\1234]")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    cc1, cc2, cc3, cc4 = [e for e in seq["elements"] if e["__type__"] == "CharacterClass"]
    # Ensure items are literals (treated as octal), not backrefs
    assert all(it["__type__"] == "Literal" for it in cc1["items"])


def test_backref_then_multi_digit_octal():
    # (a)\1(b)(c)\11 → last is octal since group 11 not opened yet
    ast = parse_regex(r"(a)\1(b)(c)\11")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][1]["__type__"] == "Backref"
    # Expect octal literal "\\11" and then the rest when extended digits follow
    assert seq["elements"][-1]["__type__"] == "Literal"


