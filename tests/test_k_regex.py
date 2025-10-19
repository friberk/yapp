from yapp.util import is_k_regex


def test_is_k_regex_allows_simple_patterns():
    assert is_k_regex("a")
    assert is_k_regex("(ab|c)*")
    assert is_k_regex("a|b|c")


def test_is_k_regex_disallows_extended_features():
    assert not is_k_regex("a+")
    assert not is_k_regex("a?")
    assert not is_k_regex("[ab]")
    assert not is_k_regex("\\d*")


def test_is_k_regex_invalid_pattern():
    assert not is_k_regex("(")


def test_is_k_regex_requires_plain_kleene_star():
    assert not is_k_regex("a*?")
    assert not is_k_regex("a{2}")
    assert is_k_regex("(ab)*")
