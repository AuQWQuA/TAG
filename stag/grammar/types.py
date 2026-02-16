"""
Grammar type definitions and manipulation utilities.

This module provides dataclass definitions for grammar nodes and functions
for parsing, serializing, and analyzing context-free grammars.
"""

from dataclasses import dataclass, field
from typing import Union, List, Dict, Optional, Any, Set, Tuple
from copy import deepcopy


@dataclass
class SymbolNode:
    type: str = "SYMBOL"
    name: str = ""


@dataclass
class StringNode:
    type: str = "STRING"
    value: str = ""


@dataclass
class BlankNode:
    type: str = "BLANK"


@dataclass
class PatternNode:
    type: str = "PATTERN"
    value: str = ""


@dataclass
class RepeatNode:
    type: str = "REPEAT"
    content: 'RuleNode' = None


@dataclass
class Repeat1Node:
    type: str = "REPEAT1"
    content: 'RuleNode' = None


@dataclass
class ChoiceNode:
    type: str = "CHOICE"
    members: List['RuleNode'] = field(default_factory=list)


@dataclass
class SeqNode:
    type: str = "SEQ"
    members: List['RuleNode'] = field(default_factory=list)


@dataclass
class FieldNode:
    type: str = "FIELD"
    name: str = ""
    content: 'RuleNode' = None


@dataclass
class AliasNode:
    type: str = "ALIAS"
    content: 'RuleNode' = None
    named: bool = False
    value: str = ""


@dataclass
class PrecNode:
    type: str = "PREC"
    value: int = 0
    content: 'RuleNode' = None


@dataclass
class PrecDynamicNode:
    type: str = "PREC_DYNAMIC"
    value: int = 0
    content: 'RuleNode' = None


@dataclass
class PrecLeftNode:
    type: str = "PREC_LEFT"
    value: int = 0
    content: 'RuleNode' = None


@dataclass
class PrecRightNode:
    type: str = "PREC_RIGHT"
    value: int = 0
    content: 'RuleNode' = None


@dataclass
class TokenNode:
    type: str = "TOKEN"
    content: 'RuleNode' = None


@dataclass
class ImmediateTokenNode:
    type: str = "IMMEDIATE_TOKEN"
    content: 'RuleNode' = None


RuleNode = Union[
    SymbolNode,
    StringNode,
    BlankNode,
    PatternNode,
    RepeatNode,
    Repeat1Node,
    ChoiceNode,
    SeqNode,
    FieldNode,
    AliasNode,
    PrecNode,
    PrecDynamicNode,
    PrecLeftNode,
    PrecRightNode,
    TokenNode,
    ImmediateTokenNode
]


@dataclass
class Grammar:
    name: str = ""
    word: str = ""
    rules: Dict[str, RuleNode] = field(default_factory=dict)
    extras: List[RuleNode] = field(default_factory=list)
    conflicts: List[List[str]] = field(default_factory=list)
    precedences: List[List[str]] = field(default_factory=list)
    externals: List[RuleNode] = field(default_factory=list)
    inline: List[str] = field(default_factory=list)
    supertypes: List[str] = field(default_factory=list)
    PREC: Dict[str, int] = field(default_factory=dict)


def parse_rule_node(data: Any) -> RuleNode:
    """Parse a dictionary into a RuleNode."""
    if not isinstance(data, dict):
        raise ValueError(f"Expected dict, got {type(data)}")
    
    node_type = data.get("type")
    
    if node_type == "SYMBOL":
        return SymbolNode(name=data.get("name", ""))
    
    elif node_type == "STRING":
        return StringNode(value=data.get("value", ""))
    
    elif node_type == "BLANK":
        return BlankNode()
    
    elif node_type == "PATTERN":
        return PatternNode(value=data.get("value", ""))
    
    elif node_type == "REPEAT":
        return RepeatNode(content=parse_rule_node(data.get("content")))
    
    elif node_type == "REPEAT1":
        return Repeat1Node(content=parse_rule_node(data.get("content")))
    
    elif node_type == "CHOICE":
        return ChoiceNode(
            members=[parse_rule_node(m) for m in data.get("members", [])]
        )
    
    elif node_type == "SEQ":
        return SeqNode(
            members=[parse_rule_node(m) for m in data.get("members", [])]
        )
    
    elif node_type == "FIELD":
        return FieldNode(
            name=data.get("name", ""),
            content=parse_rule_node(data.get("content"))
        )
    
    elif node_type == "ALIAS":
        return AliasNode(
            content=parse_rule_node(data.get("content")),
            named=data.get("named", False),
            value=data.get("value", "")
        )
    
    elif node_type == "PREC":
        return PrecNode(
            value=data.get("value", 0),
            content=parse_rule_node(data.get("content"))
        )
    
    elif node_type == "PREC_DYNAMIC":
        return PrecDynamicNode(
            value=data.get("value", 0),
            content=parse_rule_node(data.get("content"))
        )
    
    elif node_type == "PREC_LEFT":
        return PrecLeftNode(
            value=data.get("value", 0),
            content=parse_rule_node(data.get("content"))
        )
    
    elif node_type == "PREC_RIGHT":
        return PrecRightNode(
            value=data.get("value", 0),
            content=parse_rule_node(data.get("content"))
        )
    
    elif node_type == "TOKEN":
        return TokenNode(content=parse_rule_node(data.get("content")))
    
    elif node_type == "IMMEDIATE_TOKEN":
        return ImmediateTokenNode(content=parse_rule_node(data.get("content")))
    
    else:
        raise ValueError(f"Unknown node type: {node_type}")


def serialize_rule_node(node: RuleNode) -> Dict[str, Any]:
    """Serialize a RuleNode into a dictionary."""
    if isinstance(node, SymbolNode):
        return {"type": "SYMBOL", "name": node.name}
    
    elif isinstance(node, StringNode):
        return {"type": "STRING", "value": node.value}
    
    elif isinstance(node, BlankNode):
        return {"type": "BLANK"}
    
    elif isinstance(node, PatternNode):
        return {"type": "PATTERN", "value": node.value}
    
    elif isinstance(node, RepeatNode):
        return {"type": "REPEAT", "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, Repeat1Node):
        return {"type": "REPEAT1", "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, ChoiceNode):
        return {"type": "CHOICE", "members": [serialize_rule_node(m) for m in node.members]}
    
    elif isinstance(node, SeqNode):
        return {"type": "SEQ", "members": [serialize_rule_node(m) for m in node.members]}
    
    elif isinstance(node, FieldNode):
        return {"type": "FIELD", "name": node.name, "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, AliasNode):
        return {
            "type": "ALIAS",
            "content": serialize_rule_node(node.content),
            "named": node.named,
            "value": node.value
        }
    
    elif isinstance(node, PrecNode):
        return {"type": "PREC", "value": node.value, "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, PrecDynamicNode):
        return {"type": "PREC_DYNAMIC", "value": node.value, "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, PrecLeftNode):
        return {"type": "PREC_LEFT", "value": node.value, "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, PrecRightNode):
        return {"type": "PREC_RIGHT", "value": node.value, "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, TokenNode):
        return {"type": "TOKEN", "content": serialize_rule_node(node.content)}
    
    elif isinstance(node, ImmediateTokenNode):
        return {"type": "IMMEDIATE_TOKEN", "content": serialize_rule_node(node.content)}
    
    else:
        raise ValueError(f"Unknown node type: {type(node)}")


def serialize_grammar(grammar: Grammar) -> Dict[str, Any]:
    """Serialize a Grammar object into a dictionary."""
    return {
        "name": grammar.name,
        "word": grammar.word,
        "rules": {
            rule_name: serialize_rule_node(rule_node)
            for rule_name, rule_node in grammar.rules.items()
        },
        "extras": [serialize_rule_node(e) for e in grammar.extras],
        "conflicts": grammar.conflicts,
        "precedences": grammar.precedences,
        "externals": [serialize_rule_node(e) for e in grammar.externals],
        "inline": grammar.inline,
        "supertypes": grammar.supertypes,
        "PREC": grammar.PREC
    }


def parse_grammar(data: Dict[str, Any]) -> Grammar:
    """Parse a dictionary into a Grammar object."""
    grammar = Grammar(
        name=data.get("name", ""),
        word=data.get("word", ""),
        rules={
            rule_name: parse_rule_node(rule_data)
            for rule_name, rule_data in data.get("rules", {}).items()
        },
        extras=[parse_rule_node(e) for e in data.get("extras", [])],
        conflicts=data.get("conflicts", []),
        precedences=data.get("precedences", []),
        externals=[parse_rule_node(e) for e in data.get("externals", [])],
        inline=data.get("inline", []),
        supertypes=data.get("supertypes", []),
        PREC=data.get("PREC", {})
    )
    return grammar


def load_grammar_from_file(filepath: str) -> Grammar:
    """Load a grammar from a JSON file."""
    import json
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return parse_grammar(data)


def save_grammar_to_file(grammar: Grammar, filepath: str) -> None:
    """Save a grammar to a JSON file."""
    import json
    data = serialize_grammar(grammar)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def is_terminal(node: RuleNode) -> bool:
    """
    Check if a node is a terminal symbol.
    
    Terminals include: STRING (string literals), PATTERN (regex patterns), BLANK (empty).
    """
    return isinstance(node, (StringNode, PatternNode, BlankNode))


def is_nonterminal(node: RuleNode) -> bool:
    """
    Check if a node is a nonterminal reference.
    
    Nonterminals are referenced via SYMBOL nodes.
    """
    return isinstance(node, SymbolNode)


def extract_terminals(node: RuleNode, terminals: set = None) -> set:
    """
    Extract all terminal symbols from a rule node.
    
    Returns a set of terminal tuples: ('STRING', value) or ('PATTERN', value).
    """
    if terminals is None:
        terminals = set()
    
    if isinstance(node, StringNode):
        terminals.add(('STRING', node.value))
    elif isinstance(node, PatternNode):
        terminals.add(('PATTERN', node.value))
    elif isinstance(node, BlankNode):
        terminals.add(('BLANK', ''))
    elif isinstance(node, (RepeatNode, Repeat1Node, PrecNode, PrecDynamicNode, 
                          PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode)):
        extract_terminals(node.content, terminals)
    elif isinstance(node, (ChoiceNode, SeqNode)):
        for member in node.members:
            extract_terminals(member, terminals)
    elif isinstance(node, FieldNode):
        extract_terminals(node.content, terminals)
    elif isinstance(node, AliasNode):
        extract_terminals(node.content, terminals)
    
    return terminals


def extract_nonterminals(node: RuleNode, nonterminals: set = None) -> set:
    """
    Extract all nonterminal references from a rule node.
    
    Returns a set of referenced nonterminal names.
    """
    if nonterminals is None:
        nonterminals = set()
    
    if isinstance(node, SymbolNode):
        nonterminals.add(node.name)
    elif isinstance(node, (RepeatNode, Repeat1Node, PrecNode, PrecDynamicNode, 
                          PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode)):
        extract_nonterminals(node.content, nonterminals)
    elif isinstance(node, (ChoiceNode, SeqNode)):
        for member in node.members:
            extract_nonterminals(member, nonterminals)
    elif isinstance(node, FieldNode):
        extract_nonterminals(node.content, nonterminals)
    elif isinstance(node, AliasNode):
        extract_nonterminals(node.content, nonterminals)
    
    return nonterminals


def get_all_terminals(grammar: Grammar) -> set:
    """Get all terminal symbols in the grammar."""
    all_terminals = set()
    for rule_node in grammar.rules.values():
        extract_terminals(rule_node, all_terminals)
    return all_terminals


def get_all_nonterminals(grammar: Grammar) -> set:
    """Get all nonterminal symbols (defined rule names) in the grammar."""
    return set(grammar.rules.keys())


def is_syntax_wrapper(node: RuleNode) -> bool:
    """
    Check if a node is a syntactic wrapper.
    
    Syntactic wrappers include: PREC, PREC_LEFT, PREC_RIGHT, PREC_DYNAMIC, FIELD, ALIAS.
    These indicate the rule has syntactic significance, not just lexical definition.
    """
    return isinstance(node, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode, 
                            FieldNode, AliasNode))


def is_lexical_wrapper(node: RuleNode) -> bool:
    """
    Check if a node is a lexical wrapper.
    
    Lexical wrappers include: TOKEN, IMMEDIATE_TOKEN.
    These are used to define lexical units.
    """
    return isinstance(node, (TokenNode, ImmediateTokenNode))


def is_pure_lexical(node: RuleNode) -> bool:
    """Check if a node is a pure lexical definition (terminal)."""
    return isinstance(node, (StringNode, PatternNode, BlankNode))


def is_lexical_rule(rule_name: str, grammar: Grammar) -> bool:
    """
    Check if a rule is a lexical rule (defines token form).
    
    Criteria for lexical rules (based on structure, not name):
    1. Top-level is a pure lexical element: PATTERN, STRING, BLANK
    2. Or top-level is a lexical wrapper: TOKEN, IMMEDIATE_TOKEN
    3. Does not reference any SYMBOL (nonterminal)
    4. Does not use syntactic wrappers: PREC*, FIELD, ALIAS
    """
    if rule_name not in grammar.rules:
        return False
    
    rule_node = grammar.rules[rule_name]
    
    # If top-level is a syntactic wrapper, it's a syntax rule
    if is_syntax_wrapper(rule_node):
        return False
    
    # Check if it references other rules (SYMBOL)
    referenced = extract_nonterminals(rule_node)
    if len(referenced) > 0:
        # References other rules, not a pure lexical rule
        return False
    
    # Top-level is pure lexical or lexical wrapper, and doesn't reference other rules
    if is_pure_lexical(rule_node) or is_lexical_wrapper(rule_node):
        return True
    
    # Other cases (e.g., SEQ, CHOICE, REPEAT at top-level, but no SYMBOL references)
    # are also considered lexical rules (like integer, float definitions)
    return True


def classify_rules(grammar: Grammar) -> Dict[str, List[str]]:
    """
    Classify grammar rules into:
    1. Lexical rules: define token forms (terminals)
    2. Syntax rules: define syntactic structures (nonterminals)
    
    Returns lists instead of sets to preserve original order (Python 3.7+ dict order).
    """
    lexical_rules = []
    syntax_rules = []
    
    for rule_name in grammar.rules:
        if is_lexical_rule(rule_name, grammar):
            lexical_rules.append(rule_name)
        else:
            syntax_rules.append(rule_name)
    
    return {
        'lexical_rules': lexical_rules,
        'syntax_rules': syntax_rules
    }


def is_terminal_tuple(symbol: Tuple[str, str], symbol_terminals: Set[Tuple[str, str]]) -> bool:
    """
    Check if a symbol tuple is a terminal.
    
    Rules:
    - STRING, PATTERN: is a terminal
    - BLANK: not a terminal (is epsilon)
    - SYMBOL: check if in symbol_terminals (lexical rules + externals)
    
    Args:
        symbol: Symbol tuple, format ('STRING', value) / ('PATTERN', value) / ('SYMBOL', name) / ('BLANK', '')
        symbol_terminals: Set of SYMBOL-type terminals (lexical rules + externals)
        
    Returns:
        True if it's a terminal
    """
    symbol_type = symbol[0]
    
    if symbol_type in ('STRING', 'PATTERN'):
        return True
    elif symbol_type == 'BLANK':
        return False  # BLANK is empty, not a terminal
    elif symbol_type == 'SYMBOL':
        return symbol in symbol_terminals
    
    return False


def analyze_grammar(grammar: Grammar) -> Dict[str, Any]:
    """
    Analyze the grammar, returning terminal and nonterminal statistics.
    
    Core logic:
    1. Classification: lexical rules vs syntax rules
    2. Nonterminals = syntax rules
    3. Terminals = lexical rules (SYMBOL) + externals (SYMBOL) + inline STRING/PATTERN
    4. symbol_terminals = lexical rules (SYMBOL) + externals (SYMBOL)
    """
    # Step 1: Classification (returns lists to preserve order)
    classification = classify_rules(grammar)
    lexical_rules = classification['lexical_rules']
    syntax_rules = classification['syntax_rules']
    
    # Step 2: Nonterminals = syntax rules
    nonterminal_symbols = {('SYMBOL', rule) for rule in syntax_rules}
    
    # Step 3: Extract inline terminals (STRING, PATTERN, BLANK)
    inline_terminals = set()
    for rule_node in grammar.rules.values():
        extract_terminals(rule_node, inline_terminals)
    
    # Step 4: Collect SYMBOL from externals
    external_symbols = set()
    for ext_node in grammar.externals:
        if isinstance(ext_node, SymbolNode):
            external_symbols.add(('SYMBOL', ext_node.name))
    
    # Step 5: Build symbol_terminals
    # symbol_terminals = lexical rule SYMBOLs + external SYMBOLs
    lexical_terminals = {('SYMBOL', rule) for rule in lexical_rules}
    symbol_terminals = lexical_terminals | external_symbols
    
    # Step 6: All terminals (unified tuple format, excluding BLANK)
    # terminals = symbol_terminals + STRING + PATTERN
    all_terminals = symbol_terminals | {t for t in inline_terminals if t[0] != 'BLANK'}
    
    return {
        # Rule classification
        'lexical_rules': lexical_rules,
        'syntax_rules': syntax_rules,
        
        # Nonterminals (syntax rules)
        'nonterminals': nonterminal_symbols,
        
        # Terminals (excluding BLANK)
        'terminals': all_terminals,
        
        # SYMBOL-type terminals (lexical rules + externals)
        'symbol_terminals': symbol_terminals,
    }


def get_reachable_rules(rules: Dict[str, RuleNode], 
                       start_node: RuleNode) -> Dict[str, RuleNode]:
    """
    Get all reachable rules from a given RuleNode.
    
    Args:
        rules: Rule dictionary {rule_name: RuleNode}
        start_node: Starting RuleNode object (can be any node, not necessarily in rules dict)
    
    Returns:
        Dictionary of reachable rules {rule_name: RuleNode}
    """
    nonterminals = {('SYMBOL', name) for name in rules.keys()}
    
    reachable = {}
    
    referenced = extract_nonterminals(start_node)
    
    to_visit = list(referenced)
    visited = set()
    
    while to_visit:
        current = to_visit.pop()
        if current in visited:
            continue
        
        visited.add(current)
        
        if current not in rules:
            continue
        
        reachable[current] = rules[current]
        
        referenced = extract_nonterminals(rules[current])
        
        for symbol in referenced:
            if symbol not in visited and ('SYMBOL', symbol) in nonterminals:
                to_visit.append(symbol)
    
    return reachable


def get_node_at_path(rule_node: RuleNode, path: List[Tuple[str, int]]) -> RuleNode:
    """Get the node at the specified path within a rule node."""
    current = rule_node
    for step_type, step_value in path:
        if step_type in ('SEQ', 'CHOICE'):
            if isinstance(current, SeqNode) and step_type == 'SEQ':
                current = current.members[step_value]
            elif isinstance(current, ChoiceNode) and step_type == 'CHOICE':
                current = current.members[step_value]
            else:
                raise ValueError(f"Path mismatch: expected {step_type} node")
        elif step_type in ('REPEAT', 'REPEAT1', 'FIELD', 'ALIAS', 'PREC', 'PREC_DYNAMIC', 
                          'PREC_LEFT', 'PREC_RIGHT', 'TOKEN', 'IMMEDIATE_TOKEN'):
            current = current.content
        else:
            raise ValueError(f"Unknown step type: {step_type}")
    return current


def set_node_at_path(rule_node: RuleNode, path: List[Tuple[str, int]], new_node: RuleNode) -> RuleNode:
    """Set a node at the specified path within a rule node."""
    if not path:
        return new_node
    
    rule_node = deepcopy(rule_node)
    
    current = rule_node
    for i, (step_type, step_value) in enumerate(path[:-1]):
        if step_type == 'SEQ':
            current = current.members[step_value]
        elif step_type == 'CHOICE':
            current = current.members[step_value]
        elif step_type in ('REPEAT', 'REPEAT1', 'FIELD', 'ALIAS', 'PREC', 'PREC_DYNAMIC',
                          'PREC_LEFT', 'PREC_RIGHT', 'TOKEN', 'IMMEDIATE_TOKEN'):
            current = current.content
    
    last_type, last_value = path[-1]
    if last_type == 'SEQ':
        current.members[last_value] = new_node
    elif last_type == 'CHOICE':
        current.members[last_value] = new_node
    elif last_type in ('REPEAT', 'REPEAT1', 'FIELD', 'ALIAS', 'PREC', 'PREC_DYNAMIC',
                      'PREC_LEFT', 'PREC_RIGHT', 'TOKEN', 'IMMEDIATE_TOKEN'):
        current.content = new_node
    
    return rule_node


def replace_terminal_in_node(node: RuleNode, 
                            terminal_from: tuple, 
                            terminal_to: tuple,
                            terminals: Optional[Set[tuple]] = None) -> RuleNode:
    """
    Replace a terminal in a rule node.
    
    Args:
        node: Rule node to process
        terminal_from: Terminal to replace, format ('SYMBOL'|'STRING'|'PATTERN', value)
        terminal_to: Replacement terminal, format ('SYMBOL'|'STRING'|'PATTERN', value)
        terminals: Optional set of terminals for SYMBOL validation
    
    Returns:
        New node with replacement applied
    """
    def _create_node_from_terminal(terminal: tuple) -> RuleNode:
        if terminal[0] == 'SYMBOL':
            return SymbolNode(name=terminal[1])
        elif terminal[0] == 'STRING':
            return StringNode(value=terminal[1])
        elif terminal[0] == 'PATTERN':
            return PatternNode(value=terminal[1])
        else:
            raise ValueError(f"Invalid terminal type: {terminal[0]}")
    
    if isinstance(node, SymbolNode):
        should_replace = (
            terminal_from[0] == 'SYMBOL' and 
            node.name == terminal_from[1] and
            (terminals is None or ('SYMBOL', node.name) in terminals)
        )
        if should_replace:
            return _create_node_from_terminal(terminal_to)
        return deepcopy(node)
    
    elif isinstance(node, StringNode):
        if terminal_from[0] == 'STRING' and node.value == terminal_from[1]:
            return _create_node_from_terminal(terminal_to)
        return deepcopy(node)
    
    elif isinstance(node, PatternNode):
        if terminal_from[0] == 'PATTERN' and node.value == terminal_from[1]:
            return _create_node_from_terminal(terminal_to)
        return deepcopy(node)
    
    elif isinstance(node, BlankNode):
        return deepcopy(node)
    
    elif isinstance(node, (RepeatNode, Repeat1Node)):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        if isinstance(node, RepeatNode):
            return RepeatNode(content=new_content)
        else:
            return Repeat1Node(content=new_content)
    
    elif isinstance(node, ChoiceNode):
        new_members = [replace_terminal_in_node(m, terminal_from, terminal_to, terminals) for m in node.members]
        return ChoiceNode(members=new_members)
    
    elif isinstance(node, SeqNode):
        new_members = [replace_terminal_in_node(m, terminal_from, terminal_to, terminals) for m in node.members]
        return SeqNode(members=new_members)
    
    elif isinstance(node, FieldNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return FieldNode(name=node.name, content=new_content)
    
    elif isinstance(node, AliasNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return AliasNode(content=new_content, named=node.named, value=node.value)
    
    elif isinstance(node, PrecNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return PrecNode(value=node.value, content=new_content)
    
    elif isinstance(node, PrecDynamicNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return PrecDynamicNode(value=node.value, content=new_content)
    
    elif isinstance(node, PrecLeftNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return PrecLeftNode(value=node.value, content=new_content)
    
    elif isinstance(node, PrecRightNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return PrecRightNode(value=node.value, content=new_content)
    
    elif isinstance(node, TokenNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return TokenNode(content=new_content)
    
    elif isinstance(node, ImmediateTokenNode):
        new_content = replace_terminal_in_node(node.content, terminal_from, terminal_to, terminals)
        return ImmediateTokenNode(content=new_content)
    
    else:
        return deepcopy(node)
