import os
import sys
from dataclasses import replace

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from yapp.ast.nodes import LiteralKind
from yapp.ast.serialize import regex_to_pattern
from yapp.ast.traverse import NodeTransformer, NodeVisitor, iter_child_nodes
from yapp.parse import parse_regex


def test_node_visitor_collects_types():
    class Collector(NodeVisitor):
        def __init__(self):
            self.seen = []

        def generic_visit(self, node):
            self.seen.append(type(node).__name__)
            return super().generic_visit(node)

    ast = parse_regex(r"([a-z]+)\1")
    collector = Collector()
    collector.visit(ast)

    assert "Regex" in collector.seen
    assert "Sequence" in collector.seen
    assert "Backref" in collector.seen


def test_iter_child_nodes_exposes_first_level_children():
    ast = parse_regex(r"a")
    child_types = {type(child).__name__ for child in iter_child_nodes(ast)}
    assert "Alternation" in child_types or "Sequence" in child_types


def test_node_transformer_removes_comments():
    class CommentRemover(NodeTransformer):
        def visit_Comment(self, node):
            return None

    ast = parse_regex(r"a(?#note)b")
    transformed = CommentRemover().visit(ast)
    assert regex_to_pattern(transformed) == "ab"


def test_node_transformer_updates_literals():
    class UppercaseLiterals(NodeTransformer):
        def visit_Literal(self, node):
            if node.kind is LiteralKind.RAW and node.value.isalpha():
                return replace(node, value=node.value.upper())
            return node

    ast = parse_regex(r"ab\d")
    transformed = UppercaseLiterals().visit(ast)
    assert regex_to_pattern(transformed) == r"AB\d"
