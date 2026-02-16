"""
TAG Grammar Transformation Module

Core transformation algorithms for converting grammars to token-efficient variants.
"""

from .grammar_transformer import (
    # Main transformer class
    GrammarTransformer,
    
    # Backward-compatible factory functions
    PythonGrammarTransformer,
    JavaGrammarTransformer,
    
    # Change tracking
    GrammarChangeLog,
    GlobalSymbolChange,
    RuleSymbolChange,
    SpecificRuleChange,
    
    # Helper functions
    replace_terminal_in_syntax_rules,
    delete_terminal_at_path,
    replace_terminal_at_path,
    add_terminal_in_node,
    inline_rule,
    
    # Main entry point
    transform_grammar,
)

__all__ = [
    # Transformer classes
    "GrammarTransformer",
    "PythonGrammarTransformer",
    "JavaGrammarTransformer",
    
    # Change tracking
    "GrammarChangeLog",
    "GlobalSymbolChange",
    "RuleSymbolChange",
    "SpecificRuleChange",
    
    # Helper functions
    "replace_terminal_in_syntax_rules",
    "delete_terminal_at_path",
    "replace_terminal_at_path",
    "add_terminal_in_node",
    "inline_rule",
    
    # Main entry point
    "transform_grammar",
]
