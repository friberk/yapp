import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.errors import VariableLengthLookbehind


def test_fixed_lookbehind_ok():
    # (?<=a{2})b
    ast = parse_regex(r"(?<=aa)b")
    assert ast is not None


def test_variable_length_lookbehind_rejected():
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r"(?<=a+)b")


