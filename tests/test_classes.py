import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable


def test_character_class_first_items():
    ast = parse_regex(r"[]-a]")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    cc = next(e for e in seq["elements"] if e["__type__"] == "CharacterClass")
    # Expect first items include ']' and '-'
    items = cc["items"]
    assert items[0]["value"] == "]" or items[0]["value"] == "-"


def test_posix_and_shorthand_inside_cc():
    ast = parse_regex(r"[[:alpha:]\d]")
    d = to_serializable(ast)
    cc = d["alternation"]["branches"][0]["elements"][0]
    kinds = [it["__type__"] for it in cc["items"]]
    assert "PosixCharacterClass" in kinds or "ClassShorthandNode" in kinds


