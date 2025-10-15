import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
import pytest

from yapp.parse import parse_regex
from yapp.errors import InvalidCharacterClass


# =============================================================================
# Tests for rejecting shorthand in ranges
# =============================================================================

def test_range_literal_to_shorthand_rejected():
    r"""Test that [a-\d] is rejected"""
    with pytest.raises(InvalidCharacterClass) as exc_info:
        parse_regex(r'[a-\d]')
    assert "shorthand escape" in str(exc_info.value)


def test_range_shorthand_to_literal_rejected():
    r"""Test that [\w-z] is rejected"""
    with pytest.raises(InvalidCharacterClass) as exc_info:
        parse_regex(r'[\w-z]')
    assert "shorthand escape" in str(exc_info.value)


def test_range_shorthand_to_shorthand_rejected():
    r"""Test that [\d-\w] is rejected"""
    with pytest.raises(InvalidCharacterClass) as exc_info:
        parse_regex(r'[\d-\w]')
    assert "shorthand escape" in str(exc_info.value)


def test_range_with_all_shorthand_types():
    r"""Test that various shorthands in ranges are all rejected"""
    shorthands = [r'\d', r'\D', r'\w', r'\W', r'\s', r'\S', r'\h', r'\H', r'\v', r'\V']

    for shorthand in shorthands:
        # Test literal-shorthand
        with pytest.raises(InvalidCharacterClass):
            parse_regex(f'[a-{shorthand}]')

        # Test shorthand-literal
        with pytest.raises(InvalidCharacterClass):
            parse_regex(f'[{shorthand}-z]')


def test_range_with_unicode_property_rejected():
    r"""Test that [\p{L}-z] is rejected"""
    with pytest.raises(InvalidCharacterClass):
        parse_regex(r'[\p{L}-z]')


def test_range_with_posix_class_rejected():
    r"""Test that POSIX character classes in ranges are rejected"""
    # [:alpha:] is a POSIX class, should not be usable in range
    with pytest.raises(InvalidCharacterClass):
        parse_regex(r'[[:alpha:]-z]')


def test_range_literal_to_posix_rejected():
    """Test that [a-[:digit:]] is rejected (parsed as range to '[' literal)"""
    # This actually gets rejected as "range out of order" because '[' < 'a'
    # but the effect is the same - it's rejected
    with pytest.raises(Exception):  # Could be InvalidCharacterClass or PCREError
        parse_regex(r'[a-[:digit:]]')


# =============================================================================
# Tests for valid character class patterns
# =============================================================================

def test_valid_literal_range():
    """Test that [a-z] is accepted"""
    ast = parse_regex(r'[a-z]')
    assert ast is not None


def test_valid_numeric_range():
    """Test that [0-9] is accepted"""
    ast = parse_regex(r'[0-9]')
    assert ast is not None


def test_valid_hex_range():
    r"""Test that [\x41-\x5A] is accepted"""
    ast = parse_regex(r'[\x41-\x5A]')
    assert ast is not None


def test_shorthand_without_hyphen():
    r"""Test that [\d] is accepted (no range)"""
    ast = parse_regex(r'[\d]')
    assert ast is not None


def test_shorthand_with_literal_no_hyphen():
    r"""Test that [a\d] is accepted (no range, just items)"""
    ast = parse_regex(r'[a\d]')
    assert ast is not None


def test_hyphen_at_start():
    r"""Test that [-\d] is accepted (hyphen is literal at start)"""
    ast = parse_regex(r'[-\d]')
    assert ast is not None


def test_hyphen_at_end():
    r"""Test that [\d-] is accepted (hyphen is literal at end)"""
    ast = parse_regex(r'[\d-]')
    assert ast is not None


def test_multiple_ranges():
    """Test that [a-z0-9] is accepted"""
    ast = parse_regex(r'[a-z0-9]')
    assert ast is not None


def test_range_with_escaped_characters():
    r"""Test that [\x41-\x5A] (hex range) is accepted"""
    ast = parse_regex(r'[\x41-\x5A]')
    assert ast is not None


# =============================================================================
# Edge cases
# =============================================================================

def test_multiple_shorthands_no_hyphen():
    r"""Test that [\d\w\s] is accepted (multiple shorthands, no ranges)"""
    ast = parse_regex(r'[\d\w\s]')
    assert ast is not None


def test_literal_hyphen_shorthand_hyphen_shorthand():
    r"""Test that [\d-\w] with hyphen between shorthands is rejected"""
    with pytest.raises(InvalidCharacterClass):
        parse_regex(r'[\d-\w]')


def test_range_followed_by_shorthand():
    r"""Test that [a-z\d] is accepted (valid range, then shorthand)"""
    ast = parse_regex(r'[a-z\d]')
    assert ast is not None


def test_shorthand_followed_by_range():
    r"""Test that [\d0-9] is accepted (shorthand, then valid range)"""
    ast = parse_regex(r'[\d0-9]')
    assert ast is not None


def test_complex_character_class_with_validation():
    r"""Test complex class: [a-zA-Z\d_] should be accepted"""
    ast = parse_regex(r'[a-zA-Z\d_]')
    assert ast is not None


def test_negated_class_with_shorthand_range_rejected():
    r"""Test that [^a-\d] is also rejected"""
    with pytest.raises(InvalidCharacterClass):
        parse_regex(r'[^a-\d]')


def test_error_message_clear():
    """Test that error message is clear and helpful"""
    with pytest.raises(InvalidCharacterClass) as exc_info:
        parse_regex(r'[a-\d]')

    error_msg = str(exc_info.value)
    assert "shorthand" in error_msg.lower()
    assert "range" in error_msg.lower()


# =============================================================================
# Integration with other features
# =============================================================================

def test_shorthand_range_in_nested_pattern():
    """Test that validation works in nested patterns"""
    with pytest.raises(InvalidCharacterClass):
        parse_regex(r'(test[a-\d])')


def test_shorthand_range_in_lookaround():
    """Test that validation works in lookarounds"""
    with pytest.raises(InvalidCharacterClass):
        parse_regex(r'(?=[a-\w])')


def test_shorthand_range_in_conditional():
    """Test that validation works in conditionals"""
    with pytest.raises(InvalidCharacterClass):
        parse_regex(r'(a)(?(1)[b-\d]|c)')


def test_valid_class_in_all_contexts():
    """Test that valid character classes work in all contexts"""
    ast = parse_regex(r'(a)(?=[a-z])(?<=[0-9])(?(1)[A-Z]|[a-z])')
    assert ast is not None

