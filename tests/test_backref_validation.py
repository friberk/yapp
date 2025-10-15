import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable
from yapp.errors import UnknownGroupNumber, UnknownGroupName, DuplicateGroupName


# =============================================================================
# Tests for \g backref forms parsing
# =============================================================================

def test_g_absolute_numeric_backref():
    r"""Test \gn form - absolute numeric backref"""
    ast = parse_regex(r'(a)\g1')
    d = to_serializable(ast)
    backref = d['alternation']['branches'][0]['elements'][1]
    assert backref['__type__'] == 'Backref'
    assert backref['index'] == 1


def test_g_absolute_numeric_backref_braced():
    r"""Test \g{n} form - absolute numeric backref (braced)"""
    ast = parse_regex(r'(a)\g{1}')
    d = to_serializable(ast)
    backref = d['alternation']['branches'][0]['elements'][1]
    assert backref['__type__'] == 'Backref'
    assert backref['index'] == 1


def test_g_relative_numeric_backref():
    r"""Test \g{-n} form - relative backref (negative index)"""
    ast = parse_regex(r'(a)(b)\g{-1}')
    d = to_serializable(ast)
    backref = d['alternation']['branches'][0]['elements'][2]
    assert backref['__type__'] == 'Backref'
    # After resolution, relative backrefs are converted to absolute
    assert backref['index'] == 2


def test_g_named_backref():
    r"""Test \g{name} form - named backref"""
    ast = parse_regex(r'(?<foo>a)\g{foo}')
    d = to_serializable(ast)
    backref = d['alternation']['branches'][0]['elements'][1]
    assert backref['__type__'] == 'NamedBackref'
    assert backref['name'] == 'foo'


def test_multiple_g_backrefs():
    r"""Test multiple \g backrefs in one pattern"""
    ast = parse_regex(r'(a)(b)\g1\g2\g{-1}')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']
    # Should have 2 groups + 3 backrefs
    assert len(elements) == 5
    assert elements[2]['__type__'] == 'Backref'
    assert elements[2]['index'] == 1
    assert elements[3]['__type__'] == 'Backref'
    assert elements[3]['index'] == 2
    assert elements[4]['__type__'] == 'Backref'


# =============================================================================
# Tests for numeric backref validation
# =============================================================================

def test_valid_traditional_backref():
    """Test valid traditional \1 style backref"""
    ast = parse_regex(r'(a)\1')
    assert ast is not None


def test_invalid_traditional_backref_no_group():
    """Test invalid traditional backref with no groups"""
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r'\1')


def test_valid_g_absolute_backref():
    r"""Test valid \g1 backref"""
    ast = parse_regex(r'(a)\g1')
    assert ast is not None


def test_invalid_g_absolute_backref_no_group():
    r"""Test invalid \g1 backref with no groups"""
    with pytest.raises(UnknownGroupNumber) as exc_info:
        parse_regex(r'\g1')
    assert "group not yet defined" in str(exc_info.value)


def test_invalid_g_braced_backref_no_group():
    r"""Test invalid \g{5} backref referencing non-existent group"""
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r'\g{5}')


def test_backref_before_group_definition():
    """Test backref appearing before group definition"""
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r'\g2(a)(b)')


def test_valid_backref_in_sequence():
    """Test valid backrefs in sequence"""
    ast = parse_regex(r'(a)(b)\g1\g2')
    assert ast is not None


def test_valid_backref_in_nested_group():
    """Test valid backref inside nested group"""
    ast = parse_regex(r'(a)(b(\g1))')
    assert ast is not None


# =============================================================================
# Tests for relative backref validation
# =============================================================================

def test_valid_relative_backref():
    r"""Test valid relative backref \g{-1}"""
    ast = parse_regex(r'(a)(b)\g{-1}')
    assert ast is not None


def test_invalid_relative_backref_no_groups():
    """Test invalid relative backref with no groups"""
    with pytest.raises(UnknownGroupNumber) as exc_info:
        parse_regex(r'\g{-1}')
    assert "relative backreference" in str(exc_info.value)


def test_invalid_relative_backref_too_far_back():
    """Test invalid relative backref going too far back"""
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r'(a)\g{-5}')


def test_relative_backref_resolution():
    """Test that relative backrefs resolve correctly"""
    ast = parse_regex(r'(a)(b)(c)\g{-2}')
    # \g{-2} from position after 3 groups should reference group 2
    d = to_serializable(ast)
    backref = d['alternation']['branches'][0]['elements'][3]
    assert backref['__type__'] == 'Backref'
    assert backref['index'] == 2


# =============================================================================
# Tests for named backref validation
# =============================================================================

def test_valid_k_named_backref():
    r"""Test valid \k<name> backref"""
    ast = parse_regex(r'(?<foo>a)\k<foo>')
    assert ast is not None


def test_invalid_k_named_backref():
    r"""Test invalid \k<name> backref with undefined group"""
    with pytest.raises(UnknownGroupName) as exc_info:
        parse_regex(r'\k<bar>')
    assert "group not yet defined" in str(exc_info.value)


def test_valid_g_named_backref():
    r"""Test valid \g{name} backref"""
    ast = parse_regex(r'(?<foo>a)\g{foo}')
    assert ast is not None


def test_invalid_g_named_backref():
    r"""Test invalid \g{name} backref with undefined group"""
    with pytest.raises(UnknownGroupName):
        parse_regex(r'\g{bar}')


def test_valid_python_named_backref():
    """Test valid (?P=name) backref"""
    ast = parse_regex(r'(?P<foo>a)(?P=foo)')
    assert ast is not None


def test_invalid_python_named_backref():
    """Test invalid (?P=name) backref with undefined group"""
    with pytest.raises(UnknownGroupName):
        parse_regex(r'(?P=bar)')


def test_named_backref_before_group_definition():
    """Test named backref before group definition"""
    with pytest.raises(UnknownGroupName):
        parse_regex(r'(?P=foo)(?P<foo>a)')


def test_mixed_named_backref_styles():
    """Test all three named backref styles work together"""
    ast = parse_regex(r'(?P<foo>a)(?P=foo)\k<foo>\g{foo}')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']
    # Should have 1 group + 3 named backrefs
    assert len(elements) == 4
    assert elements[1]['__type__'] == 'NamedBackref'
    assert elements[1]['name'] == 'foo'
    assert elements[2]['__type__'] == 'NamedBackref'
    assert elements[2]['name'] == 'foo'
    assert elements[3]['__type__'] == 'NamedBackref'
    assert elements[3]['name'] == 'foo'


def test_cross_compatible_named_groups_and_backrefs():
    """Test (?P=name) works with (?<name>...) groups"""
    ast = parse_regex(r'(?<bar>b)(?P=bar)')
    assert ast is not None


# =============================================================================
# Tests for edge cases and complex scenarios
# =============================================================================

def test_backref_scope_respects_left_to_right():
    """Test that backref validation respects left-to-right textual scope"""
    # This should fail because \g3 appears before group 3
    with pytest.raises(UnknownGroupNumber):
        parse_regex(r'(a)\g3(b)(c)')

    # This should succeed because all groups are defined
    ast = parse_regex(r'(a)(b)(c)\g3')
    assert ast is not None


def test_multiple_groups_with_backrefs():
    """Test pattern with multiple groups and backrefs"""
    ast = parse_regex(r'(a)(b)(c)\g1\g2\g3')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']
    assert len(elements) == 6


def test_nested_groups_with_backrefs():
    """Test nested groups with backrefs"""
    ast = parse_regex(r'(a(b(c)))\g1\g2\g3')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']
    # Should have 1 outer group + 3 backrefs
    assert len(elements) == 4


def test_backref_with_quantifier():
    """Test backref with quantifier"""
    ast = parse_regex(r'(a)\g1+')
    d = to_serializable(ast)
    quantified = d['alternation']['branches'][0]['elements'][1]
    assert quantified['__type__'] == 'Quantified'
    assert quantified['atom']['__type__'] == 'Backref'


def test_multiple_named_groups_same_name():
    """Test multiple named groups with same name (J flag allows this)"""
    # Without J flag, duplicate names might be an issue, but backrefs should work
    ast = parse_regex(r'(?<foo>a)\k<foo>')
    assert ast is not None


def test_backref_in_lookaround():
    """Test backref inside lookaround"""
    ast = parse_regex(r'(a)(?=\g1)')
    assert ast is not None


def test_backref_in_conditional():
    """Test backref in conditional"""
    ast = parse_regex(r'(a)(?(1)\g1|b)')
    assert ast is not None


# =============================================================================
# Tests for duplicate subpattern name validation
# =============================================================================

def test_duplicate_group_name_rejected():
    """Test that duplicate subpattern names are rejected by default"""
    with pytest.raises(DuplicateGroupName) as exc_info:
        parse_regex(r'(?<x>a)|(?<x>b)')
    assert "must be unique" in str(exc_info.value)
    assert "Group 'x'" in str(exc_info.value)


def test_duplicate_group_name_with_backref():
    """Test duplicate names with backref (user's original example)"""
    with pytest.raises(DuplicateGroupName):
        parse_regex(r'(?<x>a)|(?<x>b)\k<x>')


def test_duplicate_group_name_python_syntax():
    """Test duplicate names with Python (?P<name>...) syntax"""
    with pytest.raises(DuplicateGroupName) as exc_info:
        parse_regex(r'(?P<foo>a)(?P<foo>b)')
    assert "foo" in str(exc_info.value)


def test_duplicate_group_name_mixed_syntax():
    """Test duplicate names with mixed syntax"""
    with pytest.raises(DuplicateGroupName):
        parse_regex(r"(?<bar>a)(?P<bar>b)")


def test_three_duplicate_group_names():
    """Test three groups with same name are rejected"""
    with pytest.raises(DuplicateGroupName):
        parse_regex(r'(?<foo>a)(?<foo>b)(?<foo>c)')


def test_unique_group_names_allowed():
    """Test that unique group names work correctly"""
    ast = parse_regex(r'(?<x>a)(?<y>b)\k<x>\k<y>')
    assert ast is not None


def test_duplicate_names_with_j_flag():
    """Test that J flag allows duplicate group names"""
    ast = parse_regex(r'(?J)(?<x>a)|(?<x>b)')
    assert ast is not None


def test_j_flag_allows_three_duplicates():
    """Test J flag allows multiple duplicate names"""
    ast = parse_regex(r'(?J)(?<foo>a)|(?<foo>b)|(?<foo>c)')
    assert ast is not None


def test_j_flag_with_backref_to_duplicate_name():
    """Test J flag with backrefs to duplicate names"""
    ast = parse_regex(r'(?J)(?<x>a)|(?<x>b)\k<x>')
    assert ast is not None


def test_duplicate_names_in_nested_groups():
    """Test duplicate names in nested groups are rejected"""
    with pytest.raises(DuplicateGroupName):
        parse_regex(r'(?<x>a(?<x>b))')


def test_duplicate_names_error_message_shows_location():
    """Test that error message includes location of first occurrence"""
    with pytest.raises(DuplicateGroupName) as exc_info:
        parse_regex(r'(?<test>a)(?<test>b)')
    error_msg = str(exc_info.value)
    assert "test" in error_msg
    assert "position" in error_msg.lower() or "at" in error_msg.lower()

