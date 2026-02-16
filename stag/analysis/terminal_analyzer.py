"""
Terminal Analyzer

Analyze grammar terminals and classify rules into lexical and syntax rules.
"""

from typing import Dict, List, Set, Tuple
from collections import defaultdict
from ..grammar.types import (
    RuleNode, StringNode, PatternNode, BlankNode, SymbolNode,
    RepeatNode, Repeat1Node, ChoiceNode, SeqNode,
    FieldNode, AliasNode, PrecNode, PrecDynamicNode,
    PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode,
    is_terminal_tuple
)


def contains_terminal(node: RuleNode, terminal: Tuple[str, str], symbol_terminals: Set[Tuple[str, str]]) -> bool:
    """
    Check if node contains the specified terminal.
    
    Args:
        node: Rule node
        terminal: Terminal to find, format ('STRING', value) or ('PATTERN', value) or ('SYMBOL', name)
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Whether the terminal is contained
    """
    if isinstance(node, StringNode):
        t = ('STRING', node.value)
        if is_terminal_tuple(t, symbol_terminals) and t == terminal:
            return True
    elif isinstance(node, PatternNode):
        t = ('PATTERN', node.value)
        if is_terminal_tuple(t, symbol_terminals) and t == terminal:
            return True
    elif isinstance(node, SymbolNode):
        t = ('SYMBOL', node.name)
        if is_terminal_tuple(t, symbol_terminals) and t == terminal:
            return True
    elif isinstance(node, (RepeatNode, Repeat1Node, PrecNode, PrecDynamicNode, 
                          PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode)):
        return contains_terminal(node.content, terminal, symbol_terminals)
    elif isinstance(node, (ChoiceNode, SeqNode)):
        for member in node.members:
            if contains_terminal(member, terminal, symbol_terminals):
                return True
    elif isinstance(node, FieldNode):
        return contains_terminal(node.content, terminal, symbol_terminals)
    elif isinstance(node, AliasNode):
        return contains_terminal(node.content, terminal, symbol_terminals)
    
    return False


def find_unique_terminals(rules: Dict[str, RuleNode], terminals: List, symbol_terminals: Set[Tuple[str, str]]) -> Dict:
    """
    Find terminals that appear uniquely in only one rule.
    
    Args:
        rules: Rule dictionary, same format as grammar.rules (Dict[str, RuleNode])
        terminals: Terminal list, elements in format ('STRING', value) or ('PATTERN', value) or ('SYMBOL', name)
                   Can also be string list, will be auto-converted to ('STRING', value) format
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Dictionary, key is terminal (tuple format), value is the unique rule name containing it
    """
    normalized_terminals = []
    for terminal in terminals:
        if isinstance(terminal, str):
            normalized_terminals.append(('STRING', terminal))
        else:
            normalized_terminals.append(terminal)
    
    terminal_to_rules = defaultdict(set)
    
    for terminal in normalized_terminals:
        for rule_name, rule_node in rules.items():
            if contains_terminal(rule_node, terminal, symbol_terminals):
                terminal_to_rules[terminal].add(rule_name)
    
    unique_terminals = {}
    
    for terminal in normalized_terminals:
        if len(terminal_to_rules[terminal]) == 1:
            unique_rule = list(terminal_to_rules[terminal])[0]
            unique_terminals[terminal] = unique_rule
    
    return unique_terminals


def get_first_terminals(node: RuleNode, symbol_terminals: Set[Tuple[str, str]]) -> Set[Tuple[str, str]]:
    """
    Extract the set of terminals that must appear at the beginning of the rule node.
    
    Args:
        node: Rule node
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Set of terminals that must appear at the beginning
    """
    if isinstance(node, StringNode):
        t = ('STRING', node.value)
        if is_terminal_tuple(t, symbol_terminals):
            return {t}
        return set()
    
    elif isinstance(node, PatternNode):
        t = ('PATTERN', node.value)
        if is_terminal_tuple(t, symbol_terminals):
            return {t}
        return set()
    
    elif isinstance(node, BlankNode):
        return set()
    
    elif isinstance(node, SymbolNode):
        t = ('SYMBOL', node.name)
        if is_terminal_tuple(t, symbol_terminals):
            return {t}
        return set()
    
    elif isinstance(node, SeqNode):
        if node.members:
            return get_first_terminals(node.members[0], symbol_terminals)
        return set()
    
    elif isinstance(node, ChoiceNode):
        if not node.members:
            return set()
        first_sets = [get_first_terminals(member, symbol_terminals) for member in node.members]
        if not first_sets:
            return set()
        result = first_sets[0]
        for s in first_sets[1:]:
            result = result & s
        return result
    
    elif isinstance(node, RepeatNode):
        return set()
    
    elif isinstance(node, Repeat1Node):
        return get_first_terminals(node.content, symbol_terminals)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        return get_first_terminals(node.content, symbol_terminals)
    
    elif isinstance(node, (FieldNode, AliasNode)):
        return get_first_terminals(node.content, symbol_terminals)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        return get_first_terminals(node.content, symbol_terminals)
    
    return set()


def find_unique_begin_terminals(rules: Dict[str, RuleNode], terminals: List, symbol_terminals: Set[Tuple[str, str]]) -> Dict:
    """
    Find terminals that only appear at the beginning of one rule.
    
    Conditions:
    1. The terminal only appears in one rule (any position)
    2. The terminal is at the beginning of that rule
    3. The rule must begin with that terminal
    
    Args:
        rules: Rule dictionary, same format as grammar.rules (Dict[str, RuleNode])
        terminals: Terminal list, elements in format ('STRING', value) or ('PATTERN', value) or ('SYMBOL', name)
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Dictionary, key is terminal (tuple format), value is the unique rule name containing it
    """
    normalized_terminals = []
    for terminal in terminals:
        if isinstance(terminal, str):
            normalized_terminals.append(('STRING', terminal))
        else:
            normalized_terminals.append(terminal)
    
    unique_terminals = find_unique_terminals(rules, normalized_terminals, symbol_terminals)
    
    unique_begin_terminals = {}
    
    for terminal, rule_name in unique_terminals.items():
        rule_node = rules[rule_name]
        first_terminals = get_first_terminals(rule_node, symbol_terminals)
        
        if terminal in first_terminals:
            unique_begin_terminals[terminal] = rule_name
    
    return unique_begin_terminals
