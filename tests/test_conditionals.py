import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable


def find_conditional(ast_dict):
    """Helper to find Conditional node in AST"""
    def search(obj):
        if isinstance(obj, dict):
            if obj.get('__type__') == 'Conditional':
                return obj
            for v in obj.values():
                result = search(v)
                if result:
                    return result
        elif isinstance(obj, list):
            for item in obj:
                result = search(item)
                if result:
                    return result
        return None
    return search(ast_dict)


# =============================================================================
# Tests for numeric group reference conditions
# =============================================================================

def test_conditional_absolute_numeric():
    """Test (?(1)yes|no) - absolute numeric condition"""
    ast = parse_regex(r'(a)(?(1)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    assert cond_node is not None

    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupNum'
    assert condition['absolute'] is True
    assert condition['n'] == 1


def test_conditional_relative_positive():
    """Test (?(+1)yes|no) - relative positive condition"""
    ast = parse_regex(r'(a)(?(+1)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupNum'
    assert condition['absolute'] is False
    assert condition['n'] == 1


def test_conditional_relative_negative():
    """Test (?(-1)yes|no) - relative negative condition"""
    ast = parse_regex(r'(a)(?(-1)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupNum'
    assert condition['absolute'] is False
    assert condition['n'] == -1


def test_conditional_group_2():
    """Test conditional referencing group 2"""
    ast = parse_regex(r'(a)(b)(?(2)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['n'] == 2


# =============================================================================
# Tests for named group reference conditions
# =============================================================================

def test_conditional_named_angle_brackets():
    """Test (?(<name>)yes|no) - named condition with angle brackets"""
    ast = parse_regex(r'(?<foo>a)(?(<foo>)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupName'
    assert condition['name'] == 'foo'


def test_conditional_named_single_quotes():
    """Test (?('name')yes|no) - named condition with single quotes"""
    ast = parse_regex(r"(?<bar>b)(?('bar')yes|no)")
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupName'
    assert condition['name'] == 'bar'


def test_conditional_named_bare():
    """Test (?(name)yes|no) - bare named condition (PCRE style)"""
    ast = parse_regex(r'(?<test>x)(?(test)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupName'
    assert condition['name'] == 'test'


# =============================================================================
# Tests for recursion conditions
# =============================================================================

def test_conditional_recursion_overall():
    """Test (?(R)yes|no) - overall recursion condition"""
    ast = parse_regex(r'(?(R)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondRecurse'
    # Overall recursion has no n or name
    assert 'n' not in condition or condition['n'] is None
    assert 'name' not in condition or condition['name'] is None


def test_conditional_recursion_specific_number():
    """Test (?(R1)yes|no) - specific group recursion by number"""
    ast = parse_regex(r'(a)(?(R1)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondRecurse'
    assert condition['n'] == 1


def test_conditional_recursion_specific_name():
    """Test (?(R&name)yes|no) - specific group recursion by name"""
    ast = parse_regex(r'(?<foo>a)(?(R&foo)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondRecurse'
    assert condition['name'] == 'foo'


# =============================================================================
# Tests for special conditions
# =============================================================================

def test_conditional_define():
    """Test (?(DEFINE)...) - define subpattern for reference"""
    ast = parse_regex(r'(?(DEFINE)(?<foo>test))')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupName'
    assert condition['name'] == 'DEFINE'


def test_conditional_assert():
    """Test (?(assert)...) - assertion condition"""
    ast = parse_regex(r'(?(assert)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    condition = cond_node['condition']
    assert condition['__type__'] == 'CondGroupName'
    assert condition['name'] == 'assert'


# =============================================================================
# Tests for yes/no branches
# =============================================================================

def test_conditional_with_both_branches():
    """Test conditional with both yes and no branches"""
    ast = parse_regex(r'(a)(?(1)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    assert cond_node['yes'] is not None
    assert cond_node['no'] is not None


def test_conditional_with_only_yes_branch():
    """Test conditional with only yes branch (no 'no')"""
    ast = parse_regex(r'(a)(?(1)yes)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    assert cond_node['yes'] is not None
    assert cond_node['no'] is None


def test_conditional_branches_are_alternations():
    """Test that yes and no branches are proper alternations"""
    ast = parse_regex(r'(a)(?(1)match|nomatch)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    assert cond_node['yes']['__type__'] == 'Alternation'
    assert cond_node['no']['__type__'] == 'Alternation'


def test_conditional_complex_branches():
    """Test conditional with complex content in branches"""
    ast = parse_regex(r'(a)(?(1)[a-z]+\d{3}|[0-9]+)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    # Check that branches contain elements
    yes_elements = cond_node['yes']['branches'][0]['elements']
    no_elements = cond_node['no']['branches'][0]['elements']
    assert len(yes_elements) > 0
    assert len(no_elements) > 0


# =============================================================================
# Tests for complex conditional patterns
# =============================================================================

def test_multiple_conditionals():
    """Test pattern with multiple conditionals"""
    ast = parse_regex(r'(a)(b)(?(1)x)(?(2)y)')
    d = to_serializable(ast)

    # Find all conditionals
    def find_all_conditionals(obj, results=None):
        if results is None:
            results = []
        if isinstance(obj, dict):
            if obj.get('__type__') == 'Conditional':
                results.append(obj)
            for v in obj.values():
                find_all_conditionals(v, results)
        elif isinstance(obj, list):
            for item in obj:
                find_all_conditionals(item, results)
        return results

    conditionals = find_all_conditionals(d)
    assert len(conditionals) == 2


def test_nested_conditional():
    """Test nested conditionals"""
    ast = parse_regex(r'(a)(?(1)(?(R)yes|no)|other)')
    assert ast is not None


def test_conditional_with_groups_in_branches():
    """Test conditional with capturing groups in branches"""
    ast = parse_regex(r'(a)(?(1)(b)(c)|(d)(e))')
    assert ast is not None


def test_conditional_in_alternation():
    """Test conditional in alternation branches"""
    ast = parse_regex(r'(a)|(?(R)yes|no)')
    assert ast is not None


def test_conditional_with_subroutines():
    """Test conditional containing subroutine calls"""
    ast = parse_regex(r'(test)(?(1)(?1)|other)')
    assert ast is not None


def test_conditional_with_backrefs():
    """Test conditional containing backreferences"""
    ast = parse_regex(r'(test)(?(1)\1|other)')
    assert ast is not None


# =============================================================================
# Tests for DEFINE patterns
# =============================================================================

def test_define_with_named_group():
    """Test (?(DEFINE)...) with named group definition"""
    ast = parse_regex(r'(?(DEFINE)(?<digit>\d))(?&digit)+')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    assert cond_node is not None
    assert cond_node['condition']['name'] == 'DEFINE'


def test_define_multiple_groups():
    """Test DEFINE with multiple group definitions"""
    ast = parse_regex(r'(?(DEFINE)(?<a>\d)(?<b>\w))(?&a)(?&b)')
    assert ast is not None


# =============================================================================
# Tests for conditional spans and AST structure
# =============================================================================

def test_conditional_has_span():
    """Test that conditional nodes have span information"""
    ast = parse_regex(r'(a)(?(1)yes|no)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    assert 'span' in cond_node
    assert cond_node['span']['start'] is not None
    assert cond_node['span']['end'] is not None


def test_conditional_span_accuracy():
    """Test conditional span is accurate"""
    ast = parse_regex(r'test(?(R)yes|no)more')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    # Conditional starts at position 4
    assert cond_node['span']['start'] == 4
    # Conditional ends after the closing paren
    assert cond_node['span']['end'] == 16


# =============================================================================
# Regression and edge case tests
# =============================================================================

def test_conditional_without_else():
    """Test conditional with no else branch"""
    ast = parse_regex(r'(a)(?(1)matched)')
    d = to_serializable(ast)

    cond_node = find_conditional(d)
    assert cond_node['yes'] is not None
    assert cond_node['no'] is None


def test_conditional_with_empty_branches():
    """Test conditional with empty yes/no branches"""
    ast = parse_regex(r'(a)(?(1)|)')
    assert ast is not None


def test_conditional_at_start():
    """Test conditional at start of pattern"""
    ast = parse_regex(r'(?(R)yes|no)')
    assert ast is not None


def test_conditional_at_end():
    """Test conditional at end of pattern"""
    ast = parse_regex(r'test(?(R)yes|no)')
    assert ast is not None


def test_conditional_with_quantifier():
    """Test conditional with quantifier on entire conditional"""
    # Note: conditionals are quantifiable_atom in the grammar
    ast = parse_regex(r'(a)(?(1)b)+')
    assert ast is not None


def test_conditional_in_group():
    """Test conditional inside capturing group"""
    ast = parse_regex(r'((a)(?(1)yes|no))')
    assert ast is not None


def test_conditional_numeric_different_groups():
    """Test conditionals referencing different groups"""
    ast = parse_regex(r'(a)(b)(c)(?(1)one)(?(2)two)(?(3)three)')
    d = to_serializable(ast)

    # Find all conditionals
    def find_all_conditionals(obj, results=None):
        if results is None:
            results = []
        if isinstance(obj, dict):
            if obj.get('__type__') == 'Conditional':
                results.append(obj)
            for v in obj.values():
                find_all_conditionals(v, results)
        elif isinstance(obj, list):
            for item in obj:
                find_all_conditionals(item, results)
        return results

    conditionals = find_all_conditionals(d)
    assert len(conditionals) == 3
    assert conditionals[0]['condition']['n'] == 1
    assert conditionals[1]['condition']['n'] == 2
    assert conditionals[2]['condition']['n'] == 3


def test_conditional_with_options():
    """Test conditional with inline options"""
    ast = parse_regex(r'(?i)(a)(?(1)YES|NO)')
    assert ast is not None


def test_conditional_recursion_in_branches():
    """Test recursive subroutine calls in conditional branches"""
    ast = parse_regex(r'(?<x>a)(?(R&x)(?&x)|done)')
    assert ast is not None


# =============================================================================
# Tests for conditional validation
# =============================================================================

def test_conditional_numeric_invalid_group():
    """Test that conditional with invalid numeric group is rejected"""
    from yapp.errors import UnknownGroupNumber

    # Reference group 5 which doesn't exist
    with pytest.raises(UnknownGroupNumber) as exc_info:
        parse_regex(r'(a)(?(5)yes|no)')
    assert "non-existent group" in str(exc_info.value)


def test_conditional_named_invalid_group():
    """Test that conditional with invalid named group is rejected"""
    from yapp.errors import UnknownGroupName

    # Reference group 'foo' which doesn't exist
    with pytest.raises(UnknownGroupName) as exc_info:
        parse_regex(r'(?(foo)yes|no)')
    assert "non-existent" in str(exc_info.value) or "does not exist" in str(exc_info.value)


def test_conditional_named_angle_invalid_group():
    """Test that (?(<name>) with invalid name is rejected"""
    from yapp.errors import UnknownGroupName

    with pytest.raises(UnknownGroupName):
        parse_regex(r'(?(<invalid>)yes|no)')


def test_conditional_named_quote_invalid_group():
    """Test that (?('name') with invalid name is rejected"""
    from yapp.errors import UnknownGroupName

    with pytest.raises(UnknownGroupName):
        parse_regex(r"(?('invalid')yes|no)")


def test_conditional_user_example():
    """Test user's specific example: typo in group name"""
    from yapp.errors import UnknownGroupName

    # Group is named 'ac' but conditional references 'acd'
    with pytest.raises(UnknownGroupName) as exc_info:
        parse_regex(r'^(?:(?<ac>\d{3})-)?\d{3}(?(<acd>)-)\d{4}$')

    error = exc_info.value
    assert "acd" in str(error)
    assert "does not exist" in str(error)


def test_conditional_valid_named_reference():
    """Test that conditional with valid named group works"""
    # Group is named 'ac' and conditional also references 'ac'
    ast = parse_regex(r'^(?:(?<ac>\d{3})-)?\d{3}(?(<ac>)-)\d{4}$')
    assert ast is not None


def test_conditional_numeric_valid_group():
    """Test that conditional with valid numeric group works"""
    ast = parse_regex(r'(a)(b)(?(1)yes|no)')
    assert ast is not None


def test_conditional_define_always_valid():
    """Test that (?(DEFINE)...) is always valid (special name)"""
    # DEFINE is a special name that doesn't need to exist
    ast = parse_regex(r'(?(DEFINE)(?<foo>test))(?&foo)')
    assert ast is not None


def test_conditional_assert_always_valid():
    """Test that (?(assert)...) is always valid (special name)"""
    # assert is a special name that doesn't need to exist
    ast = parse_regex(r'(?(assert)yes|no)')
    assert ast is not None


def test_conditional_recursion_no_validation_needed():
    """Test that recursion conditions don't require group validation"""
    # (?(R), (?(R1), (?(R&name) check recursion state, not group existence
    ast = parse_regex(r'(?(R)yes|no)')
    assert ast is not None

    # Even (?(R&nonexistent) doesn't fail - it checks recursion, not existence
    # This is consistent with PCRE behavior
    ast = parse_regex(r'(?(R&nonexistent)yes|no)')
    assert ast is not None


def test_conditional_multiple_valid_named():
    """Test pattern with multiple valid named conditionals"""
    ast = parse_regex(r'(?<a>x)(?<b>y)(?(<a>)1)(?(<b>)2)')
    assert ast is not None


def test_conditional_nested_with_validation():
    """Test nested conditional with validation"""
    ast = parse_regex(r'(?<x>a)(?(x)(?(R)yes|no)|other)')
    assert ast is not None


def test_conditional_invalid_in_nested():
    """Test invalid conditional reference in nested structure"""
    from yapp.errors import UnknownGroupName

    with pytest.raises(UnknownGroupName):
        parse_regex(r'(a)(?(x)yes|no)')


def test_conditional_valid_across_alternation():
    """Test conditional can reference groups from alternation"""
    ast = parse_regex(r'(?<x>a)|(?<y>b)(?(<x>)match|nomatch)')
    assert ast is not None

