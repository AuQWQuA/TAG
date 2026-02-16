"""
TAG Grammar Module

Grammar node types and utilities for working with tree-sitter grammars.
"""

from .types import (
    # Base types
    Grammar,
    RuleNode,
    
    # Node types
    SymbolNode,
    StringNode,
    PatternNode,
    BlankNode,
    SeqNode,
    ChoiceNode,
    RepeatNode,
    Repeat1Node,
    FieldNode,
    AliasNode,
    PrecNode,
    PrecLeftNode,
    PrecRightNode,
    PrecDynamicNode,
    TokenNode,
    ImmediateTokenNode,
    
    # Utility functions
    load_grammar_from_file,
    save_grammar_to_file,
    parse_grammar,
    serialize_grammar,
    analyze_grammar,
    is_terminal_tuple,
    is_terminal,
    is_nonterminal,
    extract_terminals,
    extract_nonterminals,
    classify_rules,
)

__all__ = [
    # Base types
    "Grammar",
    "RuleNode",
    
    # Node types
    "SymbolNode",
    "StringNode",
    "PatternNode",
    "BlankNode",
    "SeqNode",
    "ChoiceNode",
    "RepeatNode",
    "Repeat1Node",
    "FieldNode",
    "AliasNode",
    "PrecNode",
    "PrecLeftNode",
    "PrecRightNode",
    "PrecDynamicNode",
    "TokenNode",
    "ImmediateTokenNode",
    
    # Utility functions
    "load_grammar_from_file",
    "save_grammar_to_file",
    "parse_grammar",
    "serialize_grammar",
    "analyze_grammar",
    "is_terminal_tuple",
    "is_terminal",
    "is_nonterminal",
    "extract_terminals",
    "extract_nonterminals",
    "classify_rules",
]
