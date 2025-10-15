import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable
from yapp.errors import VariableLengthLookbehind


# =============================================================================
# Tests for lookaround parsing
# =============================================================================

def test_positive_lookahead_parsing():
    """Test that (?=...) positive lookahead parses correctly"""
    ast = parse_regex(r'a(?=test)b')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    # Find the LookAround element
    lookaround = [e for e in elements if e['__type__'] == 'LookAround'][0]
    assert lookaround['kind'] == 'AHEAD_POSITIVE'
    assert lookaround['content'] is not None


def test_negative_lookahead_parsing():
    """Test that (?!...) negative lookahead parses correctly"""
    ast = parse_regex(r'a(?!test)b')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    lookaround = [e for e in elements if e['__type__'] == 'LookAround'][0]
    assert lookaround['kind'] == 'AHEAD_NEGATIVE'


def test_positive_lookbehind_parsing():
    """Test that (?<=...) positive lookbehind parses correctly"""
    ast = parse_regex(r'(?<=test)b')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    lookaround = [e for e in elements if e['__type__'] == 'LookAround'][0]
    assert lookaround['kind'] == 'BEHIND_POSITIVE'


def test_negative_lookbehind_parsing():
    """Test that (?<!...) negative lookbehind parses correctly"""
    ast = parse_regex(r'(?<!test)b')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    lookaround = [e for e in elements if e['__type__'] == 'LookAround'][0]
    assert lookaround['kind'] == 'BEHIND_NEGATIVE'


def test_lookaround_with_complex_content():
    """Test lookaround with complex regex content"""
    ast = parse_regex(r'(?=[a-z]+\d{3})')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    lookaround = elements[0]
    assert lookaround['__type__'] == 'LookAround'
    assert lookaround['kind'] == 'AHEAD_POSITIVE'

    # Check that content was parsed
    content_elements = lookaround['content']['branches'][0]['elements']
    assert len(content_elements) > 0


def test_multiple_lookarounds_in_pattern():
    """Test pattern with multiple lookarounds"""
    ast = parse_regex(r'(?=a)(?!b)test')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    lookarounds = [e for e in elements if e['__type__'] == 'LookAround']
    assert len(lookarounds) == 2
    assert lookarounds[0]['kind'] == 'AHEAD_POSITIVE'
    assert lookarounds[1]['kind'] == 'AHEAD_NEGATIVE'


def test_nested_lookaround():
    """Test nested lookarounds"""
    ast = parse_regex(r'(?=(?!foo)bar)')
    d = to_serializable(ast)

    outer_la = d['alternation']['branches'][0]['elements'][0]
    assert outer_la['__type__'] == 'LookAround'
    assert outer_la['kind'] == 'AHEAD_POSITIVE'

    # Check for inner lookaround
    inner_elements = outer_la['content']['branches'][0]['elements']
    inner_la = [e for e in inner_elements if e['__type__'] == 'LookAround'][0]
    assert inner_la['kind'] == 'AHEAD_NEGATIVE'


def test_lookaround_with_groups():
    """Test lookaround containing capturing groups"""
    ast = parse_regex(r'(?=(a)(b))')
    d = to_serializable(ast)

    lookaround = d['alternation']['branches'][0]['elements'][0]
    assert lookaround['__type__'] == 'LookAround'

    # Groups inside lookaround should be captured
    content_elements = lookaround['content']['branches'][0]['elements']
    groups = [e for e in content_elements if e['__type__'] == 'Group']
    assert len(groups) == 2


def test_lookaround_in_alternation():
    """Test lookaround in alternation branches"""
    ast = parse_regex(r'(?=a)|(?!b)')
    d = to_serializable(ast)
    branches = d['alternation']['branches']

    assert len(branches) == 2
    assert branches[0]['elements'][0]['__type__'] == 'LookAround'
    assert branches[1]['elements'][0]['__type__'] == 'LookAround'


# =============================================================================
# Tests for lookbehind fixed-width validation
# =============================================================================

def test_fixed_width_lookbehind_accepted():
    """Test that fixed-width lookbehind is accepted"""
    ast = parse_regex(r'(?<=test)b')
    assert ast is not None


def test_fixed_width_lookbehind_with_exact_quantifier():
    """Test that lookbehind with exact quantifier {n} is accepted"""
    ast = parse_regex(r'(?<=a{3})b')
    assert ast is not None


def test_fixed_width_lookbehind_multiple_literals():
    """Test that lookbehind with multiple literals is accepted"""
    ast = parse_regex(r'(?<=abcd)e')
    assert ast is not None


def test_variable_width_lookbehind_star_rejected():
    """Test that lookbehind with * quantifier is rejected"""
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r'(?<=a*)b')


def test_variable_width_lookbehind_plus_rejected():
    """Test that lookbehind with + quantifier is rejected"""
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r'(?<=a+)b')


def test_variable_width_lookbehind_question_rejected():
    """Test that lookbehind with ? quantifier is rejected"""
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r'(?<=a?)b')


def test_variable_width_lookbehind_range_quantifier_rejected():
    """Test that lookbehind with {n,m} range quantifier is rejected"""
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r'(?<=a{2,5})b')


def test_variable_width_lookbehind_open_range_rejected():
    """Test that lookbehind with {n,} open range is rejected"""
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r'(?<=a{2,})b')


def test_negative_lookbehind_variable_rejected():
    """Test that negative lookbehind with variable width is also rejected"""
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r'(?<!a+)b')


def test_lookbehind_alternation_different_fixed_widths_accepted():
    """Test that lookbehind with alternation where each branch has fixed width is accepted

    In PCRE, each branch of a lookbehind alternation must have fixed width,
    but the branches don't need to have the same width as each other.
    """
    ast = parse_regex(r'(?<=a|abc)d')
    assert ast is not None


def test_lookbehind_alternation_same_width_accepted():
    """Test that lookbehind with alternation of same widths is accepted"""
    ast = parse_regex(r'(?<=ab|cd)e')
    assert ast is not None


def test_lookahead_variable_width_allowed():
    """Test that lookahead can have variable width (should not be rejected)"""
    ast = parse_regex(r'(?=a+)b')
    assert ast is not None


def test_lookahead_star_allowed():
    """Test that lookahead with * is allowed"""
    ast = parse_regex(r'(?=a*)b')
    assert ast is not None


def test_lookbehind_with_character_class():
    """Test lookbehind with character class (fixed width)"""
    ast = parse_regex(r'(?<=[a-z])b')
    assert ast is not None


def test_lookbehind_with_dot():
    """Test lookbehind with dot (fixed width)"""
    ast = parse_regex(r'(?<=.)b')
    assert ast is not None


def test_lookbehind_with_escape_sequences():
    """Test lookbehind with escape sequences"""
    ast = parse_regex(r'(?<=\d\d\d)b')
    assert ast is not None


def test_lookbehind_with_backref_rejected():
    """Test that lookbehind with backreference is rejected (unknown width)"""
    # Backreferences have unknown width
    with pytest.raises(VariableLengthLookbehind):
        parse_regex(r'(a)(?<=\1)b')


# =============================================================================
# Tests for lookaround edge cases
# =============================================================================

def test_empty_lookahead():
    """Test lookahead with empty content"""
    ast = parse_regex(r'(?=)test')
    assert ast is not None


def test_empty_lookbehind():
    """Test lookbehind with empty content (zero width is fixed)"""
    ast = parse_regex(r'(?<=)test')
    assert ast is not None


def test_lookaround_at_start():
    """Test lookaround at the start of pattern"""
    ast = parse_regex(r'(?=start)test')
    assert ast is not None


def test_lookaround_at_end():
    """Test lookaround at the end of pattern"""
    ast = parse_regex(r'test(?=end)')
    assert ast is not None


def test_consecutive_lookarounds():
    """Test multiple consecutive lookarounds"""
    ast = parse_regex(r'(?=a)(?!b)(?<=c)')
    assert ast is not None


def test_lookaround_with_anchors():
    """Test lookaround containing anchors (zero-width)"""
    ast = parse_regex(r'(?=^test)')
    assert ast is not None


def test_lookaround_spans():
    """Test that lookaround nodes have correct span information"""
    ast = parse_regex(r'abc(?=def)ghi')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    lookaround = [e for e in elements if e['__type__'] == 'LookAround'][0]
    # (?=def) starts at position 3
    assert lookaround['span']['start'] == 3
    # (?=def) ends at position 10 (inclusive of closing paren)
    assert lookaround['span']['end'] == 10


# =============================================================================
# Regression tests
# =============================================================================

def test_lookbehind_validation_error_includes_span():
    """Test that lookbehind validation errors include span information"""
    with pytest.raises(VariableLengthLookbehind) as exc_info:
        parse_regex(r'(?<=a+)b')

    error = exc_info.value
    assert error.start is not None
    assert error.end is not None


def test_lookaround_with_options():
    """Test lookaround with inline options"""
    ast = parse_regex(r'(?i)(?=TEST)')
    assert ast is not None


def test_lookaround_in_group():
    """Test lookaround inside capturing group"""
    ast = parse_regex(r'((?=test)abc)')
    d = to_serializable(ast)

    group = d['alternation']['branches'][0]['elements'][0]
    assert group['__type__'] == 'Group'

    group_elements = group['content']['branches'][0]['elements']
    lookaround = [e for e in group_elements if e['__type__'] == 'LookAround'][0]
    assert lookaround['kind'] == 'AHEAD_POSITIVE'


def test_lookaround_with_subroutines():
    """Test that lookaround containing subroutines parses"""
    ast = parse_regex(r'(?=(abc)(?1))')
    assert ast is not None

