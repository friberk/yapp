"""Tests for the insert function and construct classification."""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from yapp.util.construct import ConstructCategory, classify_construct, get_construct_info
from yapp.util.insert import (
    insert,
    InsertError,
    InvalidConstructError,
    NoValidPositionError,
)


# --- Construct classification tests ---


class TestClassifyConstruct:
    def test_start_options(self):
        assert classify_construct("(*CR)") == ConstructCategory.START_OPTION
        assert classify_construct("(*LF)") == ConstructCategory.START_OPTION
        assert classify_construct("(*CRLF)") == ConstructCategory.START_OPTION
        assert classify_construct("(*UTF)") == ConstructCategory.START_OPTION
        assert classify_construct("(*UTF8)") == ConstructCategory.START_OPTION
        assert classify_construct("(*UCP)") == ConstructCategory.START_OPTION
        assert classify_construct("(*NO_START_OPT)") == ConstructCategory.START_OPTION
        assert classify_construct("(*LIMIT_HEAP=1000)") == ConstructCategory.START_OPTION
        assert classify_construct("(*LIMIT_MATCH=500)") == ConstructCategory.START_OPTION

    def test_anchors(self):
        assert classify_construct("^") == ConstructCategory.ANCHOR
        assert classify_construct("$") == ConstructCategory.ANCHOR
        assert classify_construct(r"\A") == ConstructCategory.ANCHOR
        assert classify_construct(r"\Z") == ConstructCategory.ANCHOR
        assert classify_construct(r"\z") == ConstructCategory.ANCHOR
        assert classify_construct(r"\b") == ConstructCategory.ANCHOR
        assert classify_construct(r"\B") == ConstructCategory.ANCHOR

    def test_quantifiers(self):
        assert classify_construct("*") == ConstructCategory.QUANTIFIER
        assert classify_construct("+") == ConstructCategory.QUANTIFIER
        assert classify_construct("?") == ConstructCategory.QUANTIFIER
        assert classify_construct("*?") == ConstructCategory.QUANTIFIER
        assert classify_construct("+?") == ConstructCategory.QUANTIFIER
        assert classify_construct("*+") == ConstructCategory.QUANTIFIER
        assert classify_construct("{3}") == ConstructCategory.QUANTIFIER
        assert classify_construct("{3,}") == ConstructCategory.QUANTIFIER
        assert classify_construct("{3,5}") == ConstructCategory.QUANTIFIER
        assert classify_construct("{3,5}?") == ConstructCategory.QUANTIFIER

    def test_atoms(self):
        assert classify_construct(r"\d") == ConstructCategory.ATOM
        assert classify_construct(r"\D") == ConstructCategory.ATOM
        assert classify_construct(r"\w") == ConstructCategory.ATOM
        assert classify_construct(r"\W") == ConstructCategory.ATOM
        assert classify_construct(r"\s") == ConstructCategory.ATOM
        assert classify_construct(r"\S") == ConstructCategory.ATOM
        assert classify_construct(".") == ConstructCategory.ATOM
        assert classify_construct(r"\X") == ConstructCategory.ATOM
        assert classify_construct(r"\p{L}") == ConstructCategory.ATOM
        assert classify_construct(r"\P{Lu}") == ConstructCategory.ATOM
        assert classify_construct(r"\x41") == ConstructCategory.ATOM
        assert classify_construct(r"\x{1F600}") == ConstructCategory.ATOM
        assert classify_construct(r"\o{101}") == ConstructCategory.ATOM
        assert classify_construct(r"\cA") == ConstructCategory.ATOM
        assert classify_construct("a") == ConstructCategory.ATOM

    def test_modifiers(self):
        assert classify_construct("(?i)") == ConstructCategory.MODIFIER
        assert classify_construct("(?im)") == ConstructCategory.MODIFIER
        assert classify_construct("(?i-m)") == ConstructCategory.MODIFIER
        assert classify_construct("(?-i)") == ConstructCategory.MODIFIER

    def test_group_wrappers(self):
        assert classify_construct("(") == ConstructCategory.GROUP_WRAPPER
        assert classify_construct("(?:") == ConstructCategory.GROUP_WRAPPER
        assert classify_construct("(?>") == ConstructCategory.GROUP_WRAPPER
        assert classify_construct("(?|") == ConstructCategory.GROUP_WRAPPER
        assert classify_construct("(?<name>") == ConstructCategory.GROUP_WRAPPER
        assert classify_construct("(?'name'") == ConstructCategory.GROUP_WRAPPER
        assert classify_construct("(?P<name>") == ConstructCategory.GROUP_WRAPPER

    def test_lookarounds(self):
        assert classify_construct("(?=") == ConstructCategory.LOOKAROUND
        assert classify_construct("(?!") == ConstructCategory.LOOKAROUND
        assert classify_construct("(?<=") == ConstructCategory.LOOKAROUND
        assert classify_construct("(?<!") == ConstructCategory.LOOKAROUND

    def test_backrefs(self):
        assert classify_construct(r"\1") == ConstructCategory.BACKREF
        assert classify_construct(r"\9") == ConstructCategory.BACKREF
        assert classify_construct(r"\g{1}") == ConstructCategory.BACKREF
        assert classify_construct(r"\g{-1}") == ConstructCategory.BACKREF
        assert classify_construct(r"\k<name>") == ConstructCategory.BACKREF
        assert classify_construct(r"\k'name'") == ConstructCategory.BACKREF

    def test_backtrack_controls(self):
        assert classify_construct("(*ACCEPT)") == ConstructCategory.BACKTRACK_CONTROL
        assert classify_construct("(*FAIL)") == ConstructCategory.BACKTRACK_CONTROL
        assert classify_construct("(*F)") == ConstructCategory.BACKTRACK_CONTROL
        assert classify_construct("(*COMMIT)") == ConstructCategory.BACKTRACK_CONTROL
        assert classify_construct("(*MARK:name)") == ConstructCategory.BACKTRACK_CONTROL
        assert classify_construct("(*PRUNE)") == ConstructCategory.BACKTRACK_CONTROL
        assert classify_construct("(*SKIP:label)") == ConstructCategory.BACKTRACK_CONTROL

    def test_script_runs(self):
        assert classify_construct("(*sr:") == ConstructCategory.SCRIPT_RUN
        assert classify_construct("(*asr:") == ConstructCategory.SCRIPT_RUN
        assert classify_construct("(*script_run:") == ConstructCategory.SCRIPT_RUN

    def test_cc_wrappers(self):
        assert classify_construct("[") == ConstructCategory.CC_WRAPPER
        assert classify_construct("[^") == ConstructCategory.CC_WRAPPER

    def test_invalid(self):
        assert classify_construct("") == ConstructCategory.INVALID
        assert classify_construct("abc") == ConstructCategory.INVALID
        assert classify_construct("(?unknown)") == ConstructCategory.INVALID


class TestGetConstructInfo:
    def test_quantifier_info(self):
        info = get_construct_info("*?")
        assert info["category"] == ConstructCategory.QUANTIFIER
        assert info["is_lazy"] is True
        assert info["is_possessive"] is False

    def test_possessive_quantifier(self):
        info = get_construct_info("++")
        assert info["is_possessive"] is True
        assert info["is_lazy"] is False

    def test_group_info(self):
        info = get_construct_info("(")
        assert info["group_type"] == "capturing"

        info = get_construct_info("(?:")
        assert info["group_type"] == "non_capturing"

        info = get_construct_info("(?>")
        assert info["group_type"] == "atomic"

    def test_lookaround_info(self):
        info = get_construct_info("(?=")
        assert info["look_type"] == "ahead_positive"

        info = get_construct_info("(?<=")
        assert info["look_type"] == "behind_positive"


# --- Insert function tests ---


class TestInsertStartOptions:
    def test_insert_utf(self):
        result = insert("abc", "(*UTF)")
        assert result == "(*UTF)abc"

    def test_insert_cr(self):
        result = insert("abc", "(*CR)")
        assert result == "(*CR)abc"

    def test_insert_no_start_opt(self):
        result = insert("abc", "(*NO_START_OPT)")
        assert result == "(*NO_START_OPT)abc"

    def test_insert_limit(self):
        result = insert("abc", "(*LIMIT_MATCH=500)")
        assert result == "(*LIMIT_MATCH=500)abc"

    def test_insert_multiple_options(self):
        result = insert("abc", "(*UTF)")
        result = insert(result, "(*NO_START_OPT)")
        assert result == "(*UTF)(*NO_START_OPT)abc"


class TestInsertQuantifiers:
    def test_insert_star_first(self):
        result = insert("abc", "*", insert_strategy="first")
        assert result == "a*bc"

    def test_insert_star_last(self):
        result = insert("abc", "*", insert_strategy="last")
        assert result == "abc*"

    def test_insert_star_all(self):
        result = insert("abc", "*", insert_strategy="all")
        assert result == "a*b*c*"

    def test_insert_plus(self):
        result = insert("abc", "+", insert_strategy="first")
        assert result == "a+bc"

    def test_insert_question(self):
        result = insert("abc", "?", insert_strategy="first")
        assert result == "a?bc"

    def test_insert_lazy_quantifier(self):
        result = insert("abc", "*?", insert_strategy="first")
        assert result == "a*?bc"

    def test_insert_possessive_quantifier(self):
        result = insert("abc", "*+", insert_strategy="first")
        assert result == "a*+bc"

    def test_insert_range_quantifier(self):
        result = insert("abc", "{2,5}", insert_strategy="first")
        assert result == "a{2,5}bc"

    def test_insert_exact_quantifier(self):
        result = insert("abc", "{3}", insert_strategy="first")
        assert result == "a{3}bc"

    def test_no_double_quantify(self):
        # Already quantified atoms should be skipped
        result = insert("a+bc", "*", insert_strategy="first")
        assert result == "a+b*c"


class TestInsertAnchors:
    def test_insert_caret(self):
        result = insert("abc", "^", insert_strategy="first")
        assert result == "^abc"

    def test_insert_dollar(self):
        result = insert("abc", "$", insert_strategy="first")
        assert result == "abc$"

    def test_insert_start_of_subject(self):
        result = insert("abc", r"\A", insert_strategy="first")
        assert result == r"\Aabc"

    def test_insert_word_boundary(self):
        result = insert("abc", r"\b", insert_strategy="first")
        assert result == r"\babc"


class TestInsertAtoms:
    def test_insert_digit(self):
        result = insert("abc", r"\d", insert_strategy="first")
        assert result == r"abc\d"

    def test_insert_word_char(self):
        result = insert("abc", r"\w", insert_strategy="first")
        assert result == r"abc\w"

    def test_insert_dot(self):
        result = insert("abc", ".", insert_strategy="first")
        assert result == "abc."

    def test_insert_unicode_property(self):
        result = insert("abc", r"\p{L}", insert_strategy="first")
        assert result == r"abc\p{L}"


class TestInsertModifiers:
    def test_insert_caseless(self):
        result = insert("abc", "(?i)", insert_strategy="first")
        assert result == "(?i)abc"

    def test_insert_multiline(self):
        result = insert("abc", "(?m)", insert_strategy="first")
        assert result == "(?m)abc"

    def test_insert_combined_flags(self):
        result = insert("abc", "(?im)", insert_strategy="first")
        assert result == "(?im)abc"


class TestInsertGroupWrappers:
    def test_insert_capturing_group_first(self):
        result = insert("abc", "(", insert_strategy="first")
        assert result == "(a)bc"

    def test_insert_capturing_group_last(self):
        result = insert("abc", "(", insert_strategy="last")
        assert result == "ab(c)"

    def test_insert_capturing_group_all(self):
        result = insert("abc", "(", insert_strategy="all")
        assert result == "(a)(b)(c)"

    def test_insert_non_capturing_group(self):
        result = insert("abc", "(?:", insert_strategy="first")
        assert result == "(?:a)bc"

    def test_insert_atomic_group(self):
        result = insert("abc", "(?>", insert_strategy="first")
        assert result == "(?>a)bc"

    def test_insert_named_group(self):
        result = insert("abc", "(?<name>", insert_strategy="first")
        assert result == "(?<name>a)bc"


class TestInsertLookarounds:
    def test_insert_positive_lookahead(self):
        result = insert("abc", "(?=", insert_strategy="first")
        assert result == "(?=a)bc"

    def test_insert_negative_lookahead(self):
        result = insert("abc", "(?!", insert_strategy="first")
        assert result == "(?!a)bc"

    def test_insert_positive_lookbehind(self):
        result = insert("abc", "(?<=", insert_strategy="first")
        assert result == "(?<=a)bc"

    def test_insert_negative_lookbehind(self):
        result = insert("abc", "(?<!", insert_strategy="first")
        assert result == "(?<!a)bc"


class TestInsertScriptRuns:
    def test_insert_script_run(self):
        result = insert("abc", "(*sr:", insert_strategy="first")
        assert result == "(*sr:a)bc"

    def test_insert_atomic_script_run(self):
        result = insert("abc", "(*asr:", insert_strategy="first")
        assert result == "(*asr:a)bc"


class TestInsertBacktrackControls:
    def test_insert_accept(self):
        result = insert("abc", "(*ACCEPT)", insert_strategy="first")
        assert result == "abc(*ACCEPT)"

    def test_insert_fail(self):
        result = insert("abc", "(*FAIL)", insert_strategy="first")
        assert result == "abc(*FAIL)"

    def test_insert_mark_with_name(self):
        result = insert("abc", "(*MARK:label)", insert_strategy="first")
        assert result == "abc(*MARK:label)"


class TestInsertBackrefs:
    def test_insert_backref_existing_group(self):
        result = insert("(a)bc", r"\1", insert_strategy="first")
        assert result == r"(a)bc\1"

    def test_insert_backref_needs_dummy_group(self):
        # If we insert \2 into a pattern with only 1 group, we need a dummy
        result = insert("(a)bc", r"\2", insert_strategy="first")
        # Should have added a dummy group and the backref
        assert result == r"(.)(a)bc\2"

    def test_insert_named_backref(self):
        result = insert("(?<foo>a)bc", r"\k<foo>", insert_strategy="first")
        assert result == r"(?<foo>a)bc\k<foo>"


class TestInsertCCWrapper:
    def test_insert_character_class(self):
        result = insert("abc", "[", insert_strategy="first")
        assert result == "[a]bc"

    def test_insert_negated_character_class(self):
        result = insert("abc", "[^", insert_strategy="first")
        assert result == "[^a]bc"


class TestInsertErrors:
    def test_empty_construct(self):
        with pytest.raises(InvalidConstructError):
            insert("abc", "")

    def test_invalid_construct(self):
        with pytest.raises(InvalidConstructError):
            insert("abc", "(?unknown)")

    def test_no_atoms_for_quantifier(self):
        with pytest.raises(NoValidPositionError):
            insert("", "*")


class TestInsertStrategies:
    def test_first_strategy(self):
        result = insert("abc", "(", insert_strategy="first")
        assert result == "(a)bc"

    def test_last_strategy(self):
        result = insert("abc", "(", insert_strategy="last")
        assert result == "ab(c)"

    def test_all_strategy(self):
        result = insert("abc", "(", insert_strategy="all")
        assert result == "(a)(b)(c)"

    def test_random_strategy_group(self):
        # Random should pick one of the valid positions
        result = insert("abc", "(", insert_strategy="random")
        assert result in ("(a)bc", "a(b)c", "ab(c)")

    def test_random_strategy_quantifier(self):
        # Random should pick one unquantified atom
        result = insert("abc", "*", insert_strategy="random")
        assert result in ("a*bc", "ab*c", "abc*")

    def test_random_strategy_single_element(self):
        # With only one element, random should still work
        result = insert("a", "(", insert_strategy="random")
        assert result == "(a)"

    def test_random_strategy_anchor(self):
        # Random with alternation picks one branch
        result = insert("a|b|c", "^", insert_strategy="random")
        assert result in ("^a|b|c", "a|^b|c", "a|b|^c")

    def test_random_strategy_modifier(self):
        # Random with alternation picks one branch for modifier
        result = insert("a|b", "(?i)", insert_strategy="random")
        assert result in ("(?i)a|b", "a|(?i)b")


class TestComplexPatterns:
    def test_insert_into_alternation(self):
        result = insert("a|b|c", "(", insert_strategy="first")
        # Should wrap the first branch's first element
        assert result == "(a)|b|c"

    def test_insert_quantifier_into_group(self):
        result = insert("(ab)c", "*", insert_strategy="first")
        # The group should be quantified
        assert result == "(ab)*c"

    def test_preserve_existing_structure(self):
        # Complex pattern should maintain its structure
        result = insert("(?:a+|b*)c", "^", insert_strategy="first")
        assert result == "^(?:a+|b*)c"
