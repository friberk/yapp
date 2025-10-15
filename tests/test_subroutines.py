import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable


def find_subroutine_ref(ast_dict):
    """Helper to find SubroutineRef node in AST"""
    def search(obj):
        if isinstance(obj, dict):
            if obj.get('__type__') == 'SubroutineRef':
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


def find_all_subroutine_refs(ast_dict):
    """Helper to find all SubroutineRef nodes in AST"""
    refs = []
    def search(obj):
        if isinstance(obj, dict):
            if obj.get('__type__') == 'SubroutineRef':
                refs.append(obj)
            for v in obj.values():
                search(v)
        elif isinstance(obj, list):
            for item in obj:
                search(item)
    search(ast_dict)
    return refs


# =============================================================================
# Tests for recursion forms
# =============================================================================

def test_recurse_whole_pattern():
    """Test (?R) - recurse whole pattern"""
    ast = parse_regex(r'(a(?R)?b)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RECURSE'


def test_simple_recursion():
    """Test simple recursive pattern"""
    ast = parse_regex(r'(?R)?')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RECURSE'


def test_recursion_in_group():
    """Test recursion inside a group"""
    ast = parse_regex(r'((?R)?)')
    assert ast is not None


# =============================================================================
# Tests for absolute numeric subroutine references
# =============================================================================

def test_absolute_numeric_subroutine_paren_style():
    """Test (?1) - absolute subroutine by number"""
    ast = parse_regex(r'(abc)(?1)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'ABSOLUTE'
    assert subref['n'] == 1


def test_absolute_numeric_subroutine_g_angle():
    r"""Test \g<1> - absolute subroutine Oniguruma style"""
    ast = parse_regex(r'(abc)\g<1>')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'ABSOLUTE'
    assert subref['n'] == 1


def test_absolute_numeric_subroutine_g_quote():
    r"""Test \g'1' - absolute subroutine with quotes"""
    ast = parse_regex(r"(abc)\g'1'")
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'ABSOLUTE'
    assert subref['n'] == 1


def test_absolute_subroutine_group_2():
    """Test calling second group"""
    ast = parse_regex(r'(a)(b)(?2)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'ABSOLUTE'
    assert subref['n'] == 2


def test_multiple_absolute_subroutines():
    """Test multiple absolute subroutine calls"""
    ast = parse_regex(r'(a)(b)(?1)(?2)(?1)')
    d = to_serializable(ast)

    subrefs = find_all_subroutine_refs(d)
    assert len(subrefs) == 3
    assert subrefs[0]['n'] == 1
    assert subrefs[1]['n'] == 2
    assert subrefs[2]['n'] == 1


# =============================================================================
# Tests for relative numeric subroutine references
# =============================================================================

def test_relative_positive_paren_style():
    """Test (?+1) - relative positive subroutine"""
    ast = parse_regex(r'(a)(b)(?+1)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RELATIVE'
    assert subref['n'] == 1


def test_relative_negative_paren_style():
    """Test (?-1) - relative negative subroutine"""
    ast = parse_regex(r'(a)(b)(?-1)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RELATIVE'
    assert subref['n'] == -1


def test_relative_positive_g_angle():
    r"""Test \g<+1> - relative positive Oniguruma"""
    ast = parse_regex(r'(a)(b)\g<+1>')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RELATIVE'
    assert subref['n'] == 1


def test_relative_negative_g_angle():
    r"""Test \g<-1> - relative negative Oniguruma"""
    ast = parse_regex(r'(a)(b)\g<-1>')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RELATIVE'
    assert subref['n'] == -1


def test_relative_positive_g_quote():
    r"""Test \g'+1' - relative positive with quotes"""
    ast = parse_regex(r"(a)(b)\g'+1'")
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RELATIVE'
    assert subref['n'] == 1


def test_relative_negative_g_quote():
    r"""Test \g'-1' - relative negative with quotes"""
    ast = parse_regex(r"(a)(b)\g'-1'")
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RELATIVE'
    assert subref['n'] == -1


def test_mixed_relative_references():
    """Test pattern with multiple relative references"""
    ast = parse_regex(r'(a)(b)(c)(?-2)(?+1)(?-1)')
    d = to_serializable(ast)

    subrefs = find_all_subroutine_refs(d)
    assert len(subrefs) == 3
    assert subrefs[0]['n'] == -2
    assert subrefs[1]['n'] == 1
    assert subrefs[2]['n'] == -1


# =============================================================================
# Tests for named subroutine references
# =============================================================================

def test_named_subroutine_perl_style():
    """Test (?&name) - named subroutine Perl style"""
    ast = parse_regex(r'(?<foo>abc)(?&foo)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'NAMED'
    assert subref['name'] == 'foo'


def test_named_subroutine_python_style():
    """Test (?P>name) - named subroutine Python style"""
    ast = parse_regex(r'(?P<bar>test)(?P>bar)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'PYTHON_NAMED'
    assert subref['name'] == 'bar'


def test_named_subroutine_g_angle():
    r"""Test \g<name> - named subroutine Oniguruma angle"""
    ast = parse_regex(r'(?<test>x)\g<test>')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'NAMED'
    assert subref['name'] == 'test'


def test_named_subroutine_g_quote():
    r"""Test \g'name' - named subroutine Oniguruma quote"""
    ast = parse_regex(r"(?<test>x)\g'test'")
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'NAMED'
    assert subref['name'] == 'test'


def test_mixed_named_subroutine_styles():
    """Test mixing different named subroutine styles"""
    ast = parse_regex(r'(?<foo>x)(?<bar>y)(?&foo)(?P>bar)\g<foo>')
    d = to_serializable(ast)

    subrefs = find_all_subroutine_refs(d)
    assert len(subrefs) == 3
    assert subrefs[0]['kind'] == 'NAMED'
    assert subrefs[0]['name'] == 'foo'
    assert subrefs[1]['kind'] == 'PYTHON_NAMED'
    assert subrefs[1]['name'] == 'bar'
    assert subrefs[2]['kind'] == 'NAMED'
    assert subrefs[2]['name'] == 'foo'


# =============================================================================
# Tests for complex subroutine patterns
# =============================================================================

def test_recursive_palindrome_pattern():
    """Test classic recursive palindrome pattern"""
    ast = parse_regex(r'(?<pal>a(?&pal)?a|b(?&pal)?b|c)')
    assert ast is not None


def test_subroutine_with_quantifier():
    """Test subroutine reference with quantifier"""
    ast = parse_regex(r'(abc)(?1)+')
    d = to_serializable(ast)

    # Should find the subroutine inside a Quantified node
    def find_quantified(obj):
        if isinstance(obj, dict):
            if obj.get('__type__') == 'Quantified':
                return obj
            for v in obj.values():
                result = find_quantified(v)
                if result:
                    return result
        elif isinstance(obj, list):
            for item in obj:
                result = find_quantified(item)
                if result:
                    return result
        return None

    quantified = find_quantified(d)
    assert quantified is not None
    assert quantified['atom']['__type__'] == 'SubroutineRef'


def test_subroutine_in_lookahead():
    """Test subroutine reference inside lookahead"""
    ast = parse_regex(r'(test)(?=(?1))')
    assert ast is not None


def test_subroutine_in_alternation():
    """Test subroutine references in alternation"""
    ast = parse_regex(r'(?1)|(?2)|(a)|(b)')
    d = to_serializable(ast)

    subrefs = find_all_subroutine_refs(d)
    assert len(subrefs) == 2


def test_nested_recursion():
    """Test nested recursive pattern"""
    ast = parse_regex(r'(\((?:(?>[^()]+)|(?R))*\))')
    assert ast is not None


def test_subroutine_at_start():
    """Test subroutine reference before group definition"""
    ast = parse_regex(r'(?1)(abc)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'ABSOLUTE'


def test_subroutine_in_conditional():
    """Test subroutine in conditional"""
    ast = parse_regex(r'(a)(?(1)(?1)|b)')
    assert ast is not None


def test_multiple_recursion_calls():
    """Test multiple (?R) calls in pattern"""
    ast = parse_regex(r'a(?R)?b(?R)?c')
    d = to_serializable(ast)

    subrefs = find_all_subroutine_refs(d)
    assert len(subrefs) == 2
    assert all(ref['kind'] == 'RECURSE' for ref in subrefs)


# =============================================================================
# Tests for subroutine spans and AST structure
# =============================================================================

def test_subroutine_has_span():
    """Test that subroutine references have span information"""
    ast = parse_regex(r'(a)(?1)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert 'span' in subref
    assert subref['span']['start'] is not None
    assert subref['span']['end'] is not None


def test_subroutine_span_accuracy():
    """Test subroutine span is accurate"""
    ast = parse_regex(r'test(?1)more')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    # (?1) starts at position 4
    assert subref['span']['start'] == 4
    # (?1) ends at position 8 (inclusive of closing paren)
    assert subref['span']['end'] == 8


# =============================================================================
# Edge cases and regression tests
# =============================================================================

def test_subroutine_with_options():
    """Test subroutine with inline options"""
    ast = parse_regex(r'(?i)(test)(?1)')
    assert ast is not None


def test_subroutine_with_backrefs():
    """Test pattern mixing subroutines and backreferences"""
    ast = parse_regex(r'(a)\1(?1)')
    d = to_serializable(ast)

    # Should have both a Backref and SubroutineRef
    def find_backref(obj):
        if isinstance(obj, dict):
            if obj.get('__type__') == 'Backref':
                return obj
            for v in obj.values():
                result = find_backref(v)
                if result:
                    return result
        elif isinstance(obj, list):
            for item in obj:
                result = find_backref(item)
                if result:
                    return result
        return None

    backref = find_backref(d)
    subref = find_subroutine_ref(d)

    assert backref is not None
    assert subref is not None


def test_empty_recursion():
    """Test (?R) with no surrounding content"""
    ast = parse_regex(r'(?R)')
    d = to_serializable(ast)

    subref = find_subroutine_ref(d)
    assert subref is not None
    assert subref['kind'] == 'RECURSE'


def test_subroutine_in_character_class():
    """Test that subroutine-like patterns inside character class are literals"""
    # [(?1)] should be literal characters, not a subroutine
    ast = parse_regex(r'[(?1)]')
    d = to_serializable(ast)

    # Should not contain SubroutineRef
    subref = find_subroutine_ref(d)
    assert subref is None


def test_balanced_parentheses_pattern():
    """Test classic balanced parentheses pattern using recursion"""
    ast = parse_regex(r'(?<paren>\((?:[^()]|(?&paren))*\))')
    assert ast is not None


def test_nested_structures():
    """Test nested structures with multiple recursion points"""
    ast = parse_regex(r'(?<A>a(?&A)?b)(?<B>c(?&B)?d)')
    assert ast is not None

