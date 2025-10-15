import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable


def test_subroutine_refs():
    ast = parse_regex(r"(a)(b)(?1)(?+1)(?-2)(?&name)(?P>name)\g<name>")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    names = [e["__type__"] for e in seq["elements"]]
    assert "SubroutineRef" in names


def test_conditionals():
    ast = parse_regex(r"(a)(?(1)b|c)")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    names = [e["__type__"] for e in seq["elements"]]
    assert "Conditional" in names


