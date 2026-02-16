"""
Lexical Rule to Python Regex Conversion

Convert tree-sitter grammar lexical rules (RuleNode structure) to Python regex-compatible
regular expressions.

Dependencies:
    pip install regex

Example usage:
    from stag.grammar.types import load_grammar_from_file
    from stag.analysis.terminal_adjacency import analyze_grammar
    from stag.analysis.lexical_to_regex import lexical_rules_to_regex
    
    grammar = load_grammar_from_file("grammar.json")
    analysis = analyze_grammar(grammar)
    lexical_rules = {rule: grammar.rules[rule] for rule in analysis['lexical_rules']}
    
    regex_patterns = lexical_rules_to_regex(lexical_rules)
    for rule_name, pattern in regex_patterns.items():
        print(f"{rule_name}: {pattern}")
"""

from typing import Dict
import re
from ..grammar.types import (
    RuleNode, StringNode, PatternNode, BlankNode, SymbolNode,
    RepeatNode, Repeat1Node, ChoiceNode, SeqNode,
    FieldNode, AliasNode, PrecNode, PrecDynamicNode,
    PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode
)


def is_blank(node: RuleNode) -> bool:
    """Check if node is BlankNode"""
    return isinstance(node, BlankNode)


def rule_to_regex(rule: RuleNode) -> str:
    """
    Recursively convert RuleNode to regex string.
    
    Args:
        rule: Rule node
        
    Returns:
        Regex string (regex library format, supports \\p{...})
        
    Notes:
        - STRING nodes are escaped (e.g., * → \\*)
        - PATTERN nodes use their value directly (preserving \\p{...} Unicode properties)
        - BLANK nodes return empty string
        - CHOICE containing BLANK means optional, converted to (?:...)?
        - Uses non-capturing groups (?:...) to avoid affecting match results
    """
    
    if isinstance(rule, StringNode):
        # Literal string, need to escape regex special characters
        return re.escape(rule.value)
    
    elif isinstance(rule, PatternNode):
        # Regex pattern, use directly (preserve \p{...} Unicode property classes)
        return rule.value
    
    elif isinstance(rule, BlankNode):
        # Empty node, represents optional or empty string
        return ""
    
    elif isinstance(rule, SeqNode):
        # Sequence: concatenate members in order
        parts = [rule_to_regex(member) for member in rule.members]
        # Filter empty strings
        parts = [p for p in parts if p]
        return "".join(parts)
    
    elif isinstance(rule, ChoiceNode):
        # Choice: connect with |, needs non-capturing group
        if not rule.members:
            return ""
        
        # Check if contains BLANK (indicates overall optional)
        has_blank = any(is_blank(member) for member in rule.members)
        
        # Convert non-blank members
        non_blank_members = [member for member in rule.members if not is_blank(member)]
        
        if not non_blank_members:
            # All BLANK, return empty
            return ""
        
        if len(non_blank_members) == 1 and not has_blank:
            # Only one option and no BLANK, return directly
            return rule_to_regex(non_blank_members[0])
        
        # Convert each option
        options = [rule_to_regex(member) for member in non_blank_members]
        options = [opt for opt in options if opt]  # Filter empty strings
        
        if not options:
            return ""
        
        if len(options) == 1:
            # Only one valid option
            pattern = options[0]
            if has_blank:
                # Has BLANK, means optional
                return f"(?:{pattern})?"
            return pattern
        
        # Multiple options
        pattern = f"(?:{'|'.join(options)})"
        if has_blank:
            # Has BLANK, overall optional
            pattern = f"{pattern}?"
        
        return pattern
    
    elif isinstance(rule, RepeatNode):
        # Repeat (zero or more)
        content = rule_to_regex(rule.content)
        if not content:
            return ""
        # If content is simple (single char class etc.), could skip parens, but for consistency add them
        return f"(?:{content})*"
    
    elif isinstance(rule, Repeat1Node):
        # Repeat (one or more)
        content = rule_to_regex(rule.content)
        if not content:
            return ""
        return f"(?:{content})+"
    
    elif isinstance(rule, (TokenNode, ImmediateTokenNode)):
        # Token wrapper, extract content
        return rule_to_regex(rule.content)
    
    elif isinstance(rule, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        # Precedence wrapper, extract content
        return rule_to_regex(rule.content)
    
    elif isinstance(rule, FieldNode):
        # Field wrapper, extract content
        return rule_to_regex(rule.content)
    
    elif isinstance(rule, AliasNode):
        # Alias wrapper, extract content
        return rule_to_regex(rule.content)
    
    elif isinstance(rule, SymbolNode):
        # Symbol reference (should not appear in pure lexical rules)
        # Return placeholder for debugging
        return f"<SYMBOL:{rule.name}>"
    
    else:
        # Unknown node type
        return f"<UNKNOWN:{type(rule).__name__}>"


def lexical_rules_to_regex(lexical_rules: Dict[str, RuleNode]) -> Dict[str, str]:
    """
    Batch convert lexical rules to regex dictionary.
    
    Args:
        lexical_rules: Lexical rule dictionary {rule_name: RuleNode}
        
    Returns:
        Regex dictionary {rule_name: regex_pattern}
        
    Example:
        >>> patterns = lexical_rules_to_regex(lexical_rules)
        >>> patterns['identifier']
        '[_\\\\p{XID_Start}][_\\\\p{XID_Continue}]*'
        >>> patterns['true']
        'True'
    """
    return {
        rule_name: rule_to_regex(rule_node)
        for rule_name, rule_node in lexical_rules.items()
    }


def compile_lexical_rules(lexical_rules: Dict[str, RuleNode]):
    """
    Compile lexical rules to regex.Pattern objects.
    
    Args:
        lexical_rules: Lexical rule dictionary
        
    Returns:
        Compiled regex object dictionary {rule_name: regex.Pattern}
        
    Note:
        Requires regex library: pip install regex
    """
    try:
        import regex
    except ImportError:
        raise ImportError(
            "The regex library is required for Unicode property class support (\\p{...}):\n"
            "    pip install regex"
        )
    
    patterns = lexical_rules_to_regex(lexical_rules)
    return {
        rule_name: regex.compile(pattern)
        for rule_name, pattern in patterns.items()
    }


if __name__ == "__main__":
    # Simple test
    from ..grammar.types import load_grammar_from_file, analyze_grammar
    
    grammar = load_grammar_from_file("grammar.json")
    analysis = analyze_grammar(grammar)
    lexical_rules = {rule: grammar.rules[rule] for rule in analysis['lexical_rules']}
    
    print("Lexical rules to regex:\n")
    regex_patterns = lexical_rules_to_regex(lexical_rules)
    
    for rule_name, pattern in regex_patterns.items():
        print(f"{rule_name:30s} → {pattern}")
