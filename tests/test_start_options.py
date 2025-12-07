"""Tests for PCRE2 start options, script runs, named callouts, and octal brace escapes."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from yapp.parse import parse_regex
from yapp.ast.serialize import to_serializable, regex_to_pattern
from yapp.ast.nodes import (
    NewlineConvention,
    UTFMode,
    OptimizationControl,
    LimitType,
)


# --- Newline convention tests ---


def test_newline_cr():
    ast = parse_regex(r"(*CR)abc")
    d = to_serializable(ast)
    assert d["__type__"] == "Regex"
    assert len(d["start_options"]) == 1
    assert d["start_options"][0]["__type__"] == "NewlineOption"
    assert d["start_options"][0]["convention"] == "CR"


def test_newline_lf():
    ast = parse_regex(r"(*LF)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["convention"] == "LF"


def test_newline_crlf():
    ast = parse_regex(r"(*CRLF)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["convention"] == "CRLF"


def test_newline_anycrlf():
    ast = parse_regex(r"(*ANYCRLF)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["convention"] == "ANYCRLF"


def test_newline_any():
    ast = parse_regex(r"(*ANY)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["convention"] == "ANY"


def test_newline_nul():
    ast = parse_regex(r"(*NUL)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["convention"] == "NUL"


# --- BSR options tests ---


def test_bsr_anycrlf():
    ast = parse_regex(r"(*BSR_ANYCRLF)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["__type__"] == "NewlineOption"
    assert d["start_options"][0]["convention"] == "BSR_ANYCRLF"


def test_bsr_unicode():
    ast = parse_regex(r"(*BSR_UNICODE)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["convention"] == "BSR_UNICODE"


# --- UTF/UCP options tests ---


def test_utf():
    ast = parse_regex(r"(*UTF)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["__type__"] == "UTFOption"
    assert d["start_options"][0]["mode"] == "UTF"


def test_utf8():
    ast = parse_regex(r"(*UTF8)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["mode"] == "UTF8"


def test_utf16():
    ast = parse_regex(r"(*UTF16)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["mode"] == "UTF16"


def test_utf32():
    ast = parse_regex(r"(*UTF32)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["mode"] == "UTF32"


def test_ucp():
    ast = parse_regex(r"(*UCP)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["mode"] == "UCP"


# --- Optimization options tests ---


def test_no_start_opt():
    ast = parse_regex(r"(*NO_START_OPT)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["__type__"] == "OptimizationOption"
    assert d["start_options"][0]["control"] == "NO_START_OPT"


def test_no_auto_possess():
    ast = parse_regex(r"(*NO_AUTO_POSSESS)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["control"] == "NO_AUTO_POSSESS"


# --- Limit options tests ---


def test_limit_heap():
    ast = parse_regex(r"(*LIMIT_HEAP=1000)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["__type__"] == "LimitOption"
    assert d["start_options"][0]["limit_type"] == "HEAP"
    assert d["start_options"][0]["value"] == 1000


def test_limit_match():
    ast = parse_regex(r"(*LIMIT_MATCH=500)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["limit_type"] == "MATCH"
    assert d["start_options"][0]["value"] == 500


def test_limit_depth():
    ast = parse_regex(r"(*LIMIT_DEPTH=100)abc")
    d = to_serializable(ast)
    assert d["start_options"][0]["limit_type"] == "DEPTH"
    assert d["start_options"][0]["value"] == 100


# --- Multiple start options tests ---


def test_multiple_start_options():
    ast = parse_regex(r"(*UTF)(*NO_START_OPT)(*LIMIT_MATCH=100)abc")
    d = to_serializable(ast)
    assert len(d["start_options"]) == 3
    assert d["start_options"][0]["__type__"] == "UTFOption"
    assert d["start_options"][1]["__type__"] == "OptimizationOption"
    assert d["start_options"][2]["__type__"] == "LimitOption"


def test_newline_and_utf_combined():
    ast = parse_regex(r"(*CR)(*UTF8)abc")
    d = to_serializable(ast)
    assert len(d["start_options"]) == 2
    assert d["start_options"][0]["convention"] == "CR"
    assert d["start_options"][1]["mode"] == "UTF8"


# --- Script runs tests ---


def test_script_run_sr():
    ast = parse_regex(r"(*sr:abc)")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][0]["__type__"] == "ScriptRun"
    assert seq["elements"][0]["atomic"] is False


def test_script_run_atomic():
    ast = parse_regex(r"(*asr:abc)")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][0]["__type__"] == "ScriptRun"
    assert seq["elements"][0]["atomic"] is True


def test_script_run_full_name():
    ast = parse_regex(r"(*script_run:abc)")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][0]["__type__"] == "ScriptRun"
    assert seq["elements"][0]["atomic"] is False


def test_script_run_atomic_full_name():
    ast = parse_regex(r"(*atomic_script_run:abc)")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][0]["__type__"] == "ScriptRun"
    assert seq["elements"][0]["atomic"] is True


def test_script_run_with_alternation():
    ast = parse_regex(r"(*sr:a|b)")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    script_run = seq["elements"][0]
    assert script_run["__type__"] == "ScriptRun"
    # Content should be an alternation with two branches
    assert len(script_run["content"]["branches"]) == 2


# --- Named callouts tests ---


def test_named_callout_single_quote():
    ast = parse_regex(r"a(?C'mycallout')b")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    callout = seq["elements"][1]
    assert callout["__type__"] == "Callout"
    assert callout["name"] == "mycallout"
    assert callout["quote_style"] == "'"


def test_named_callout_double_quote():
    ast = parse_regex(r'a(?C"mycallout")b')
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    callout = seq["elements"][1]
    assert callout["__type__"] == "Callout"
    assert callout["name"] == "mycallout"
    assert callout["quote_style"] == '"'


def test_named_callout_empty():
    ast = parse_regex(r"(?C'')")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    callout = seq["elements"][0]
    assert callout["__type__"] == "Callout"
    assert callout["name"] == ""


# --- Octal brace escape tests ---


def test_octal_brace_escape():
    ast = parse_regex(r"\o{101}")  # 101 octal = 'A'
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][0]["__type__"] == "Literal"
    assert seq["elements"][0]["value"] == r"\o{101}"
    assert seq["elements"][0]["kind"] == "OCTAL"


def test_octal_brace_escape_in_class():
    ast = parse_regex(r"[\o{101}]")
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    cc = seq["elements"][0]
    assert cc["__type__"] == "CharacterClass"
    assert cc["items"][0]["__type__"] == "Literal"
    assert cc["items"][0]["value"] == r"\o{101}"
    assert cc["items"][0]["kind"] == "OCTAL"


def test_octal_brace_escape_multiple_digits():
    ast = parse_regex(r"\o{177}")  # 177 octal = 127 = DEL
    d = to_serializable(ast)
    seq = d["alternation"]["branches"][0]
    assert seq["elements"][0]["value"] == r"\o{177}"
    assert seq["elements"][0]["kind"] == "OCTAL"


# --- Serialization round-trip tests ---


def test_roundtrip_newline_cr():
    pattern = r"(*CR)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_newline_lf():
    pattern = r"(*LF)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_newline_crlf():
    pattern = r"(*CRLF)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_newline_anycrlf():
    pattern = r"(*ANYCRLF)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_newline_any():
    pattern = r"(*ANY)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_newline_nul():
    pattern = r"(*NUL)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_bsr_anycrlf():
    pattern = r"(*BSR_ANYCRLF)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_bsr_unicode():
    pattern = r"(*BSR_UNICODE)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_utf():
    pattern = r"(*UTF)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_utf8():
    pattern = r"(*UTF8)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_ucp():
    pattern = r"(*UCP)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_no_start_opt():
    pattern = r"(*NO_START_OPT)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_no_auto_possess():
    pattern = r"(*NO_AUTO_POSSESS)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_limit_heap():
    pattern = r"(*LIMIT_HEAP=1000)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_limit_match():
    pattern = r"(*LIMIT_MATCH=500)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_limit_depth():
    pattern = r"(*LIMIT_DEPTH=100)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_multiple_options():
    pattern = r"(*UTF)(*NO_START_OPT)(*LIMIT_MATCH=100)abc"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_script_run():
    pattern = r"(*sr:abc)"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_atomic_script_run():
    pattern = r"(*asr:abc)"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_named_callout_single():
    pattern = r"(?C'test')"
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern


def test_roundtrip_named_callout_double():
    pattern = r'(?C"test")'
    ast = parse_regex(pattern)
    result = regex_to_pattern(ast)
    assert result == pattern
