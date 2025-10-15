import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable
from yapp.ast.nodes import Flag


# =============================================================================
# Tests for inline options appearing in AST
# =============================================================================

def test_inline_option_at_start_appears_in_ast():
    """Test that (?i) at the start of pattern appears in AST"""
    ast = parse_regex(r'(?i)test')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    # First element should be InlineOptions
    assert elements[0]['__type__'] == 'InlineOptions'
    assert 'I' in elements[0]['set_flags']
    assert len(elements[0]['unset_flags']) == 0


def test_inline_option_at_end_appears_in_ast():
    """Test that (?i) at the end of pattern appears in AST"""
    ast = parse_regex(r'test(?i)')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    # Last element should be InlineOptions
    assert elements[-1]['__type__'] == 'InlineOptions'
    assert 'I' in elements[-1]['set_flags']


def test_inline_option_in_middle_appears_in_ast():
    """Test that (?i) in the middle of pattern appears in AST"""
    ast = parse_regex(r'ab(?i)cd')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    # Find InlineOptions node (should be between literals)
    inline_opts = [e for e in elements if e['__type__'] == 'InlineOptions']
    assert len(inline_opts) == 1
    assert 'I' in inline_opts[0]['set_flags']


def test_multiple_inline_options_all_appear():
    """Test that multiple inline options all appear in AST"""
    ast = parse_regex(r'(?i)test(?m)more(?s)')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    # Should have 3 InlineOptions nodes
    inline_opts = [e for e in elements if e['__type__'] == 'InlineOptions']
    assert len(inline_opts) == 3

    # Check the flags
    assert 'I' in inline_opts[0]['set_flags']
    assert 'M' in inline_opts[1]['set_flags']
    assert 'S' in inline_opts[2]['set_flags']


def test_inline_option_with_multiple_flags():
    """Test that (?im) with multiple flags appears correctly"""
    ast = parse_regex(r'(?im)test')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    inline_opts = elements[0]
    assert inline_opts['__type__'] == 'InlineOptions'
    assert 'I' in inline_opts['set_flags']
    assert 'M' in inline_opts['set_flags']
    assert len(inline_opts['unset_flags']) == 0


def test_inline_option_unsetting_flags():
    """Test that (?-i) unsetting flags appears correctly"""
    ast = parse_regex(r'(?-i)test')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    inline_opts = elements[0]
    assert inline_opts['__type__'] == 'InlineOptions'
    assert len(inline_opts['set_flags']) == 0
    assert 'I' in inline_opts['unset_flags']


def test_inline_option_setting_and_unsetting():
    """Test that (?m-i) setting and unsetting appears correctly"""
    ast = parse_regex(r'(?m-i)test')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    inline_opts = elements[0]
    assert inline_opts['__type__'] == 'InlineOptions'
    assert 'M' in inline_opts['set_flags']
    assert 'I' in inline_opts['unset_flags']


def test_j_flag_appears_in_ast():
    """Test that (?J) flag for duplicate names appears in AST"""
    ast = parse_regex(r'(?J)(?<x>a)|(?<x>b)')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    inline_opts = elements[0]
    assert inline_opts['__type__'] == 'InlineOptions'
    assert 'J' in inline_opts['set_flags']


def test_all_standard_flags_appear():
    """Test that all standard flags (i, J, m, s, U, x) appear in AST"""
    ast = parse_regex(r'(?iJmsUx)test')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    inline_opts = elements[0]
    assert inline_opts['__type__'] == 'InlineOptions'

    # Check all flags are present
    flags = set(inline_opts['set_flags'])
    assert 'I' in flags
    assert 'J' in flags
    assert 'M' in flags
    assert 'S' in flags
    assert 'U' in flags
    assert 'X' in flags


def test_inline_options_have_correct_spans():
    """Test that InlineOptions nodes have correct span information"""
    ast = parse_regex(r'ab(?i)cd')
    d = to_serializable(ast)
    elements = d['alternation']['branches'][0]['elements']

    inline_opts = [e for e in elements if e['__type__'] == 'InlineOptions'][0]

    # (?i) starts at position 2 and ends at position 6
    assert inline_opts['span']['start'] == 2
    assert inline_opts['span']['end'] == 6


def test_inline_option_in_alternation_branches():
    """Test that inline options in different alternation branches appear"""
    ast = parse_regex(r'(?i)a|(?m)b')
    d = to_serializable(ast)
    branches = d['alternation']['branches']

    # First branch should have (?i)
    branch1_opts = [e for e in branches[0]['elements'] if e['__type__'] == 'InlineOptions']
    assert len(branch1_opts) == 1
    assert 'I' in branch1_opts[0]['set_flags']

    # Second branch should have (?m)
    branch2_opts = [e for e in branches[1]['elements'] if e['__type__'] == 'InlineOptions']
    assert len(branch2_opts) == 1
    assert 'M' in branch2_opts[0]['set_flags']


def test_inline_option_inside_group():
    """Test that inline options inside groups appear in AST"""
    ast = parse_regex(r'((?i)test)')
    d = to_serializable(ast)
    group = d['alternation']['branches'][0]['elements'][0]
    group_elements = group['content']['branches'][0]['elements']

    inline_opts = [e for e in group_elements if e['__type__'] == 'InlineOptions']
    assert len(inline_opts) == 1
    assert 'I' in inline_opts[0]['set_flags']


# =============================================================================
# Tests for options propagation (flags still work correctly)
# =============================================================================

def test_inline_option_affects_duplicate_name_checking():
    """Test that (?J) flag properly affects duplicate name validation"""
    # Without J flag, should fail
    from yapp.errors import DuplicateGroupName
    with pytest.raises(DuplicateGroupName):
        parse_regex(r'(?<x>a)(?<x>b)')

    # With J flag, should succeed
    ast = parse_regex(r'(?J)(?<x>a)(?<x>b)')
    assert ast is not None


def test_options_propagate_to_subsequent_elements():
    """Test that option flags affect subsequent elements (implementation detail)"""
    # This test verifies the flags are still being applied to context
    # Even though we keep the InlineOptions nodes in the AST
    ast = parse_regex(r'(?J)(?<x>a)|(?<x>b)')
    # If propagation wasn't working, this would raise DuplicateGroupName
    assert ast is not None


# =============================================================================
# Regression tests
# =============================================================================

def test_existing_tests_still_pass_with_visible_options():
    """Regression test: make sure existing functionality isn't broken"""
    # These patterns should still parse without errors
    patterns = [
        r'(?i)test',
        r'(?-i)test',
        r'(?im)test',
        r'(?m-i)test',
        r'test(?i)',
        r'(?i)test(?-i)',
    ]

    for pattern in patterns:
        ast = parse_regex(pattern)
        assert ast is not None

