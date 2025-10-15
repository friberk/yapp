import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable


def test_inline_options_and_dotall():
    ast = parse_regex(r"(?s)a.b")
    d = to_serializable(ast)
    assert d["__type__"] == "Regex"


def test_backtracking_controls_and_callout():
    ast = parse_regex(r"(*ACCEPT)(*F)(*MARK:NAME)(*PRUNE)(*SKIP:FOO)(*THEN) (?C) (?C123)")
    d = to_serializable(ast)
    assert d["__type__"] == "Regex"


