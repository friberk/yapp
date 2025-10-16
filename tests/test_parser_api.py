from yapp.core import PipelineStep
from yapp.parser import ParserOptions, parse_pattern, parse_regex, RegexParser
from yapp.ast.nodes import Regex


def test_parse_pattern_returns_parse_result():
    result = parse_pattern("a")
    assert isinstance(result.ast, Regex)
    assert result.pattern == "a"


def test_parse_pattern_to_serializable():
    result = parse_pattern("a")
    payload = result.to_serializable()
    assert payload["pattern"] == "a"
    assert payload["ast"]["__type__"] == "Regex"


def test_parser_options_additional_steps_executed():
    calls: list[str] = []

    def _custom_step(ast, ctx) -> None:
        calls.append("ran")

    options = ParserOptions(additional_steps=[PipelineStep("custom", _custom_step)])
    parse_pattern("a", options=options)
    assert calls == ["ran"]


def test_regex_parser_reuses_default_options():
    parser = RegexParser()
    result = parser.parse("b")
    assert isinstance(result.ast, Regex)
    assert result.pattern == "b"
    # ensure top-level helper still returns bare AST
    assert isinstance(parse_regex("b"), Regex)
