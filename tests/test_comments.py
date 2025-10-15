import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable


def find_all_comments(ast_dict):
    """Helper to find all Comment nodes in AST"""
    comments = []
    def search(obj):
        if isinstance(obj, dict):
            if obj.get('__type__') == 'Comment':
                comments.append(obj)
            for v in obj.values():
                search(v)
        elif isinstance(obj, list):
            for item in obj:
                search(item)
    search(ast_dict)
    return comments


# =============================================================================
# Tests for basic comment parsing
# =============================================================================

def test_simple_comment():
    """Test simple comment (?#...)"""
    ast = parse_regex(r'(?#simple comment)test')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1
    assert comments[0]['text'] == '(?#simple comment)'


def test_comment_at_start():
    """Test comment at start of pattern"""
    ast = parse_regex(r'(?#start)abc')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_at_end():
    """Test comment at end of pattern"""
    ast = parse_regex(r'abc(?#end)')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_in_middle():
    """Test comment in middle of pattern"""
    ast = parse_regex(r'ab(?#middle)cd')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_empty_comment():
    """Test empty comment (?#)"""
    ast = parse_regex(r'(?#)test')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1
    assert comments[0]['text'] == '(?#)'


# =============================================================================
# Tests for multiple comments
# =============================================================================

def test_multiple_comments():
    """Test pattern with multiple comments"""
    ast = parse_regex(r'(?#one)a(?#two)b(?#three)c')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 3
    assert comments[0]['text'] == '(?#one)'
    assert comments[1]['text'] == '(?#two)'
    assert comments[2]['text'] == '(?#three)'


def test_consecutive_comments():
    """Test consecutive comments"""
    ast = parse_regex(r'(?#first)(?#second)(?#third)test')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 3


# =============================================================================
# Tests for comments with special characters
# =============================================================================

def test_comment_with_special_regex_chars():
    """Test comment containing special regex characters"""
    # Note: unescaped ) closes the comment, so use brackets and other chars without )
    ast = parse_regex(r'(?#test: [a-z]+ \d{3} group)pattern')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1
    # Special chars in comments should be preserved
    assert '[a-z]+' in comments[0]['text']


def test_comment_with_escaped_closing_paren():
    r"""Test comment with escaped closing paren \)"""
    ast = parse_regex(r'(?#test \) more)abc')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1
    # The escaped paren should be in the comment text
    assert r'\)' in comments[0]['text']


def test_comment_with_various_symbols():
    """Test comment with various symbols (excluding unescaped closing paren)"""
    # Unescaped ) closes the comment, so exclude it
    ast = parse_regex(r'(?#symbols: !@#$%^&*_+-={}[]|;:,.<>?)test')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


# =============================================================================
# Tests for comments in different contexts
# =============================================================================

def test_comment_between_group_and_backref():
    """Test comment between group and backreference"""
    ast = parse_regex(r'(test)(?#reference group 1)\1')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_in_alternation():
    """Test comments in alternation branches"""
    ast = parse_regex(r'a(?#branch 1)|b(?#branch 2)')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 2


def test_comment_inside_group():
    """Test comment inside capturing group"""
    ast = parse_regex(r'((?#inside group)test)')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_in_nested_groups():
    """Test comments in nested groups"""
    ast = parse_regex(r'((?#outer)a((?#inner)b))')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 2


def test_comment_with_lookaround():
    """Test comment with lookaround"""
    ast = parse_regex(r'(?#check)(?=test)abc')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_inside_lookaround():
    """Test comment inside lookaround"""
    ast = parse_regex(r'(?=(?#inside lookahead)test)abc')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_with_conditional():
    """Test comment with conditional"""
    ast = parse_regex(r'(a)(?#check group)(?(1)yes|no)')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_inside_conditional_branches():
    """Test comments inside conditional yes/no branches"""
    ast = parse_regex(r'(a)(?(1)(?#yes branch)yes|(?#no branch)no)')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 2


def test_comment_with_subroutine():
    """Test comment with subroutine reference"""
    ast = parse_regex(r'(test)(?#call group 1)(?1)')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


def test_comment_with_options():
    """Test comment with inline options"""
    ast = parse_regex(r'(?i)(?#case insensitive)test')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1


# =============================================================================
# Tests for comment spans and AST structure
# =============================================================================

def test_comment_has_span():
    """Test that comment nodes have span information"""
    ast = parse_regex(r'(?#test)abc')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) == 1
    assert 'span' in comments[0]
    assert comments[0]['span']['start'] is not None
    assert comments[0]['span']['end'] is not None


def test_comment_span_accuracy():
    """Test comment span is accurate"""
    ast = parse_regex(r'test(?#comment)more')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    # Comment starts at position 4
    assert comments[0]['span']['start'] == 4
    # Comment (?#comment) ends at position 15
    assert comments[0]['span']['end'] == 15


def test_comment_text_extraction():
    """Test that comment text is correctly extracted"""
    ast = parse_regex(r'(?#this is my comment)test')
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert comments[0]['text'] == '(?#this is my comment)'


# =============================================================================
# Tests for zero-width behavior
# =============================================================================

def test_comment_is_zero_width():
    """Test that comments are zero-width (don't affect matching)"""
    # Comments should not affect width computation
    ast = parse_regex(r'(?#comment)abc')
    # If comments work correctly, this should parse without issues
    assert ast is not None


def test_comment_in_lookbehind():
    """Test that comment in lookbehind doesn't affect width"""
    # Lookbehind should still be valid fixed-width with comments
    ast = parse_regex(r'(?<=(?#comment)abc)test')
    assert ast is not None


# =============================================================================
# Negative tests (should fail or be rejected)
# =============================================================================

def test_comment_cannot_be_quantified():
    """Test that comments cannot be quantified (correct rejection)"""
    # This should fail because you can't quantify a comment
    with pytest.raises(Exception):  # Syntax error expected
        parse_regex(r'a(?#comment)+')


def test_unclosed_comment_rejected():
    """Test that unclosed comment is rejected"""
    # Missing closing paren
    with pytest.raises(Exception):
        parse_regex(r'(?#unclosed')


# =============================================================================
# Regression and integration tests
# =============================================================================

def test_complex_pattern_with_comments():
    """Test complex pattern with multiple comments"""
    pattern = r'''
        (?#Match a phone number)
        (?:(?<ac>\d{3})(?#area code)-)?
        (?#exchange)\d{3}
        (?#separator)-
        (?#line)\d{4}
    '''
    # Remove whitespace for this test
    pattern = ''.join(pattern.split())
    ast = parse_regex(pattern)
    d = to_serializable(ast)

    comments = find_all_comments(d)
    assert len(comments) >= 3  # Should have multiple comments


def test_comments_dont_break_other_features():
    """Test that comments don't interfere with other features"""
    ast = parse_regex(r'(?i)(?#case insensitive)(a)(?#group 1)\1(?#backref)')
    assert ast is not None


def test_comment_with_all_feature_types():
    """Test comment with various PCRE features"""
    ast = parse_regex(r'(?#start)(?=(?#lookahead)a)(b)(?#group)(?&name)(?#sub)(?1)(?#backref)')
    assert ast is not None

