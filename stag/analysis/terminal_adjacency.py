"""
Terminal Adjacency Analysis

Compute terminal adjacency relationships for grammar transformation.
"""

from typing import Dict, Set, Tuple, List
from collections import defaultdict
from ..grammar.types import (
    RuleNode, StringNode, PatternNode, BlankNode, SymbolNode,
    RepeatNode, Repeat1Node, ChoiceNode, SeqNode,
    FieldNode, AliasNode, PrecNode, PrecDynamicNode,
    PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode,
    is_terminal_tuple
)


def is_terminal_symbol(symbol: Tuple[str, str], symbol_terminals: Set[Tuple[str, str]]) -> bool:
    """
    Determine if a symbol is a terminal.
    
    Args:
        symbol: Symbol tuple, format ('SYMBOL', name) or ('STRING', value) etc.
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Whether it's a terminal
    """
    return is_terminal_tuple(symbol, symbol_terminals)


def compute_nullable(
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]]
) -> Dict[str, bool]:
    """
    Compute whether each nonterminal is nullable.
    
    Args:
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Dictionary, key is nonterminal name, value is whether nullable
    """
    # Derive nonterminals from syntax_rules
    nonterminals_set = {('SYMBOL', rule) for rule in syntax_rules.keys()}
    
    nullable = {}
    nonterminal_names = {name for _, name in nonterminals_set}
    
    for name in nonterminal_names:
        nullable[name] = False
    
    changed = True
    while changed:
        changed = False
        for rule_name, rule_node in syntax_rules.items():
            if rule_name not in nonterminal_names:
                continue
            
            old_value = nullable[rule_name]
            new_value = is_nullable_node(rule_node, nullable, symbol_terminals, nonterminals_set)
            
            if new_value and not old_value:
                nullable[rule_name] = True
                changed = True
    
    return nullable


def is_nullable_node(
    node: RuleNode,
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]]
) -> bool:
    """
    Determine if a node is nullable.
    """
    if isinstance(node, (StringNode, PatternNode)):
        return False
    
    elif isinstance(node, BlankNode):
        return True
    
    elif isinstance(node, SymbolNode):
        symbol = ('SYMBOL', node.name)
        if is_terminal_tuple(symbol, symbol_terminals):
            return False
        elif symbol in nonterminals_set:
            return nullable.get(node.name, False)
        return False
    
    elif isinstance(node, SeqNode):
        return all(is_nullable_node(m, nullable, symbol_terminals, nonterminals_set) for m in node.members)
    
    elif isinstance(node, ChoiceNode):
        return any(is_nullable_node(m, nullable, symbol_terminals, nonterminals_set) for m in node.members)
    
    elif isinstance(node, RepeatNode):
        return True
    
    elif isinstance(node, Repeat1Node):
        return is_nullable_node(node.content, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        return is_nullable_node(node.content, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (FieldNode, AliasNode)):
        return is_nullable_node(node.content, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        return is_nullable_node(node.content, nullable, symbol_terminals, nonterminals_set)
    
    return False


def compute_first_sets(
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]],
    nullable: Dict[str, bool]
) -> Dict[str, Set[Tuple[str, str]]]:
    """
    Compute FIRST set for each nonterminal.
    FIRST(X) = set of all terminals that can begin derivations of X.
    
    Args:
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        nullable: Nullable dictionary
        
    Returns:
        Dictionary, key is nonterminal name, value is FIRST set
    """
    # Derive nonterminals from syntax_rules
    nonterminals_set = {('SYMBOL', rule) for rule in syntax_rules.keys()}
    
    first_sets = {}
    nonterminal_names = {name for _, name in nonterminals_set}
    
    for name in nonterminal_names:
        first_sets[name] = set()
    
    changed = True
    while changed:
        changed = False
        for rule_name, rule_node in syntax_rules.items():
            if rule_name not in nonterminal_names:
                continue
            
            old_set = first_sets[rule_name].copy()
            new_terminals = get_first_set_from_node(rule_node, first_sets, nullable, symbol_terminals, nonterminals_set)
            first_sets[rule_name].update(new_terminals)
            
            if first_sets[rule_name] != old_set:
                changed = True
    
    return first_sets


def get_first_set_from_node(
    node: RuleNode,
    first_sets: Dict[str, Set[Tuple[str, str]]],
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]]
) -> Set[Tuple[str, str]]:
    """
    Get FIRST set from node.
    """
    if isinstance(node, StringNode):
        terminal = ('STRING', node.value)
        return {terminal}
    
    elif isinstance(node, PatternNode):
        terminal = ('PATTERN', node.value)
        return {terminal}
    
    elif isinstance(node, BlankNode):
        return set()
    
    elif isinstance(node, SymbolNode):
        symbol = ('SYMBOL', node.name)
        if is_terminal_tuple(symbol, symbol_terminals):
            return {symbol}
        elif symbol in nonterminals_set:
            return first_sets.get(node.name, set()).copy()
        return set()
    
    elif isinstance(node, SeqNode):
        result = set()
        for member in node.members:
            result.update(get_first_set_from_node(member, first_sets, nullable, symbol_terminals, nonterminals_set))
            if not is_nullable_node(member, nullable, symbol_terminals, nonterminals_set):
                break
        return result
    
    elif isinstance(node, ChoiceNode):
        result = set()
        for member in node.members:
            result.update(get_first_set_from_node(member, first_sets, nullable, symbol_terminals, nonterminals_set))
        return result
    
    elif isinstance(node, RepeatNode):
        return get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, Repeat1Node):
        return get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        return get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (FieldNode, AliasNode)):
        return get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        return get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
    
    return set()


def compute_last_sets(
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]],
    nullable: Dict[str, bool]
) -> Dict[str, Set[Tuple[str, str]]]:
    """
    Compute LAST set for each nonterminal.
    LAST(X) = set of all terminals that can end derivations of X.
    
    Args:
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        nullable: Nullable dictionary
        
    Returns:
        Dictionary, key is nonterminal name, value is LAST set
    """
    # Derive nonterminals from syntax_rules
    nonterminals_set = {('SYMBOL', rule) for rule in syntax_rules.keys()}
    
    last_sets = {}
    nonterminal_names = {name for _, name in nonterminals_set}
    
    for name in nonterminal_names:
        last_sets[name] = set()
    
    changed = True
    while changed:
        changed = False
        for rule_name, rule_node in syntax_rules.items():
            if rule_name not in nonterminal_names:
                continue
            
            old_set = last_sets[rule_name].copy()
            new_terminals = get_last_set_from_node(rule_node, last_sets, nullable, symbol_terminals, nonterminals_set)
            last_sets[rule_name].update(new_terminals)
            
            if last_sets[rule_name] != old_set:
                changed = True
    
    return last_sets


def get_last_set_from_node(
    node: RuleNode,
    last_sets: Dict[str, Set[Tuple[str, str]]],
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]]
) -> Set[Tuple[str, str]]:
    """
    Get LAST set from node.
    """
    if isinstance(node, StringNode):
        terminal = ('STRING', node.value)
        return {terminal}
    
    elif isinstance(node, PatternNode):
        terminal = ('PATTERN', node.value)
        return {terminal}
    
    elif isinstance(node, BlankNode):
        return set()
    
    elif isinstance(node, SymbolNode):
        symbol = ('SYMBOL', node.name)
        if is_terminal_tuple(symbol, symbol_terminals):
            return {symbol}
        elif symbol in nonterminals_set:
            return last_sets.get(node.name, set()).copy()
        return set()
    
    elif isinstance(node, SeqNode):
        result = set()
        for member in reversed(node.members):
            result.update(get_last_set_from_node(member, last_sets, nullable, symbol_terminals, nonterminals_set))
            if not is_nullable_node(member, nullable, symbol_terminals, nonterminals_set):
                break
        return result
    
    elif isinstance(node, ChoiceNode):
        result = set()
        for member in node.members:
            result.update(get_last_set_from_node(member, last_sets, nullable, symbol_terminals, nonterminals_set))
        return result
    
    elif isinstance(node, RepeatNode):
        return get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, Repeat1Node):
        return get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        return get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (FieldNode, AliasNode)):
        return get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        return get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    return set()


def analyze_terminal_adjacency(
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]]
) -> Dict[Tuple[Tuple[str, str], Tuple[str, str]], bool]:
    """
    Analyze adjacency relationships between terminals.
    
    Args:
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Dictionary, key is (terminal1, terminal2) tuple pair, 
        value is True (indicating terminal1 may appear before terminal2)
    """
    # Derive nonterminals from syntax_rules
    nonterminals_set = {('SYMBOL', rule) for rule in syntax_rules.keys()}
    
    nullable = compute_nullable(syntax_rules, symbol_terminals)
    first_sets = compute_first_sets(syntax_rules, symbol_terminals, nullable)
    last_sets = compute_last_sets(syntax_rules, symbol_terminals, nullable)
    
    adjacency = defaultdict(bool)
    
    for rule_name, rule_node in syntax_rules.items():
        analyze_adjacency_in_node(
            rule_node,
            adjacency,
            first_sets,
            last_sets,
            nullable,
            symbol_terminals,
            nonterminals_set
        )
    
    return dict(adjacency)


def analyze_adjacency_in_node(
    node: RuleNode,
    adjacency: Dict[Tuple[Tuple[str, str], Tuple[str, str]], bool],
    first_sets: Dict[str, Set[Tuple[str, str]]],
    last_sets: Dict[str, Set[Tuple[str, str]]],
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]]
):
    """
    Analyze adjacency in node.
    """
    if isinstance(node, SeqNode):
        for i in range(len(node.members)):
            current = node.members[i]
            
            current_last = get_last_set_from_node(current, last_sets, nullable, symbol_terminals, nonterminals_set)
            
            j = i + 1
            while j < len(node.members):
                next_node = node.members[j]
                next_first = get_first_set_from_node(next_node, first_sets, nullable, symbol_terminals, nonterminals_set)
                
                for last_terminal in current_last:
                    for first_terminal in next_first:
                        adjacency[(last_terminal, first_terminal)] = True
                
                if not is_nullable_node(next_node, nullable, symbol_terminals, nonterminals_set):
                    break
                
                next_last = get_last_set_from_node(next_node, last_sets, nullable, symbol_terminals, nonterminals_set)
                current_last = current_last | next_last
                
                j += 1
        
        for member in node.members:
            analyze_adjacency_in_node(member, adjacency, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, ChoiceNode):
        for member in node.members:
            analyze_adjacency_in_node(member, adjacency, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (RepeatNode, Repeat1Node)):
        content_first = get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
        content_last = get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
        
        for last_terminal in content_last:
            for first_terminal in content_first:
                adjacency[(last_terminal, first_terminal)] = True
        
        analyze_adjacency_in_node(node.content, adjacency, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        analyze_adjacency_in_node(node.content, adjacency, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (FieldNode, AliasNode)):
        analyze_adjacency_in_node(node.content, adjacency, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        analyze_adjacency_in_node(node.content, adjacency, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)


def get_adjacency_matrix(
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]]
) -> Dict[Tuple[Tuple[str, str], Tuple[str, str]], bool]:
    """
    Get terminal adjacency matrix (lookup table).
    
    Args:
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        
    Returns:
        Adjacency matrix as dictionary, key is (terminal1, terminal2),
        value True means terminal1 may appear before terminal2
    """
    return analyze_terminal_adjacency(syntax_rules, symbol_terminals)


def format_path(path: List[Tuple[str, int]]) -> str:
    """
    Format path to readable string.
    
    Args:
        path: Path list, e.g., [('SEQ', 0), ('FIELD', 0), ('CHOICE', 1)]
        
    Returns:
        Formatted string, e.g., "SEQ[0] -> FIELD[0] -> CHOICE[1]"
    """
    if not path:
        return "<root>"
    return " -> ".join(f"{node_type}[{idx}]" for node_type, idx in path)


def format_terminal(terminal: Tuple[str, str]) -> str:
    """
    Format terminal to readable string.
    
    Args:
        terminal: Terminal tuple, format ('STRING', value) or ('PATTERN', value) etc.
        
    Returns:
        Formatted string
    """
    type_name, value = terminal
    if type_name == 'STRING':
        return f'"{value}"'
    elif type_name == 'PATTERN':
        return f'/{value}/'
    elif type_name == 'BLANK':
        return '<BLANK>'
    elif type_name == 'SYMBOL':
        return value
    else:
        return f'{type_name}:{value}'


def export_adjacency_to_csv(
    adjacency: Dict[Tuple[Tuple[str, str], Tuple[str, str]], bool],
    terminals: Set[Tuple[str, str]],
    output_file: str
):
    """
    Export terminal adjacency matrix to CSV file.
    
    Args:
        adjacency: Adjacency matrix dictionary
        terminals: Terminal set
        output_file: Output CSV file path
    """
    import csv
    
    terminal_list = sorted(list(terminals), key=lambda t: (t[0], t[1]))
    
    with open(output_file, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        
        header = ['prev\\next'] + [format_terminal(t) for t in terminal_list]
        writer.writerow(header)
        
        for term1 in terminal_list:
            row = [format_terminal(term1)]
            for term2 in terminal_list:
                if adjacency.get((term1, term2), False):
                    row.append('1')
                else:
                    row.append('')
            writer.writerow(row)


def find_rules_producing_adjacency(
    sym1: Tuple[str, str],
    sym2: Tuple[str, str],
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]]
) -> List[str]:
    """
    Find rules that directly produce two consecutive symbols.
    
    Example:
        S -> A
        A -> BC
        B -> d
        C -> e
        Input (d, e) should return ['A'], because A directly produces BC,
        where B derives d and C derives e.
        Does not return S, because S only produces A, the consecutive d e
        is not directly in S's production.
    
    Args:
        sym1: First symbol (terminal)
        sym2: Second symbol (terminal)
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals
        
    Returns:
        List of rule names that can produce these two consecutive symbols
    """
    # Derive nonterminals from syntax_rules
    nonterminals_set = {('SYMBOL', rule) for rule in syntax_rules.keys()}
    
    # Compute necessary sets
    nullable = compute_nullable(syntax_rules, symbol_terminals)
    first_sets = compute_first_sets(syntax_rules, symbol_terminals, nullable)
    last_sets = compute_last_sets(syntax_rules, symbol_terminals, nullable)
    
    result_rules = []
    
    # Iterate over each rule
    for rule_name, rule_node in syntax_rules.items():
        if check_node_produces_adjacency(
            rule_node,
            sym1,
            sym2,
            first_sets,
            last_sets,
            nullable,
            symbol_terminals,
            nonterminals_set
        ):
            result_rules.append(rule_name)
    
    return result_rules


def check_node_produces_adjacency(
    node: RuleNode,
    sym1: Tuple[str, str],
    sym2: Tuple[str, str],
    first_sets: Dict[str, Set[Tuple[str, str]]],
    last_sets: Dict[str, Set[Tuple[str, str]]],
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]]
) -> bool:
    """
    Check if node can produce consecutive symbols (sym1, sym2).
    
    Args:
        node: Node to check
        sym1: First symbol
        sym2: Second symbol
        first_sets: FIRST set dictionary
        last_sets: LAST set dictionary
        nullable: Nullable dictionary
        symbol_terminals: Set of SYMBOL type terminals
        nonterminals_set: Nonterminal set
        
    Returns:
        Whether this node can produce consecutive (sym1, sym2)
    """
    if isinstance(node, SeqNode):
        # Check if adjacent positions in sequence can produce (sym1, sym2)
        for i in range(len(node.members)):
            current = node.members[i]
            
            # Get current member's LAST set
            current_last = get_last_set_from_node(current, last_sets, nullable, symbol_terminals, nonterminals_set)
            
            # Check following members
            j = i + 1
            while j < len(node.members):
                next_node = node.members[j]
                next_first = get_first_set_from_node(next_node, first_sets, nullable, symbol_terminals, nonterminals_set)
                
                # Check if sym1 in current_last and sym2 in next_first
                if sym1 in current_last and sym2 in next_first:
                    return True
                
                # If next member is not nullable, stop
                if not is_nullable_node(next_node, nullable, symbol_terminals, nonterminals_set):
                    break
                
                # If next member is nullable, merge its LAST set into current_last
                next_last = get_last_set_from_node(next_node, last_sets, nullable, symbol_terminals, nonterminals_set)
                current_last = current_last | next_last
                
                j += 1
        
        # Recursively check each member in sequence
        for member in node.members:
            if check_node_produces_adjacency(member, sym1, sym2, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set):
                return True
        
        return False
    
    elif isinstance(node, ChoiceNode):
        # Return True if any choice can produce
        for member in node.members:
            if check_node_produces_adjacency(member, sym1, sym2, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set):
                return True
        return False
    
    elif isinstance(node, (RepeatNode, Repeat1Node)):
        # Check repeat content's LAST and FIRST sets
        content_first = get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
        content_last = get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
        
        # Repeat node can produce multiple repetitions, so LAST and FIRST can be adjacent
        if sym1 in content_last and sym2 in content_first:
            return True
        
        # Recursively check repeat content itself
        return check_node_produces_adjacency(node.content, sym1, sym2, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        # Recursively check content
        return check_node_produces_adjacency(node.content, sym1, sym2, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (FieldNode, AliasNode)):
        # Recursively check content
        return check_node_produces_adjacency(node.content, sym1, sym2, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        # Recursively check content
        return check_node_produces_adjacency(node.content, sym1, sym2, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    # For terminals and other nodes, cannot produce adjacency
    return False


def get_node_description(node: RuleNode) -> str:
    """
    Get a descriptive string for a node.
    
    Args:
        node: The node to describe
        
    Returns:
        Description string for the node
    """
    if isinstance(node, SymbolNode):
        return node.name
    elif isinstance(node, StringNode):
        return f'"{node.value}"'
    elif isinstance(node, PatternNode):
        return f'/{node.value}/'
    elif isinstance(node, BlankNode):
        return '<blank>'
    elif isinstance(node, SeqNode):
        return f'seq({len(node.members)} members)'
    elif isinstance(node, ChoiceNode):
        return f'choice({len(node.members)} options)'
    elif isinstance(node, RepeatNode):
        return f'repeat({get_node_description(node.content)})'
    elif isinstance(node, Repeat1Node):
        return f'repeat1({get_node_description(node.content)})'
    elif isinstance(node, (FieldNode, AliasNode)):
        return get_node_description(node.content)
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        return f'token({get_node_description(node.content)})'
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        return get_node_description(node.content)
    else:
        return str(type(node).__name__)


def expand_choice_branches(
    node: RuleNode,
    sym: Tuple[str, str],
    use_first: bool,
    first_sets: Dict[str, Set[Tuple[str, str]]],
    last_sets: Dict[str, Set[Tuple[str, str]]],
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]]
) -> List[Tuple[str, str]]:
    """
    Expand choice nodes and return all branches that can produce the specified symbol.
    
    Args:
        node: The node to expand
        sym: Target symbol
        use_first: True to use FIRST set, False to use LAST set
        
    Returns:
        List of (description, path) tuples
        Example: [("identifier", "branch 0"), ("_reserved_identifier", "branch 0 > branch 1")]
    """
    # Handle wrapper nodes first
    if isinstance(node, (FieldNode, AliasNode, PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode)):
        return expand_choice_branches(
            node.content, sym, use_first, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set
        )
    
    if isinstance(node, ChoiceNode):
        results = []
        for branch_idx, branch in enumerate(node.members):
            # Check if this branch can produce the target symbol
            if use_first:
                branch_set = get_first_set_from_node(branch, first_sets, nullable, symbol_terminals, nonterminals_set)
            else:
                branch_set = get_last_set_from_node(branch, last_sets, nullable, symbol_terminals, nonterminals_set)
            
            if sym in branch_set:
                # Recursively expand this branch
                sub_branches = expand_choice_branches(
                    branch, sym, use_first, first_sets, last_sets, nullable, symbol_terminals, nonterminals_set
                )
                
                if sub_branches:
                    # If sub-branches have expansion results, add current branch index to path
                    for desc, path in sub_branches:
                        new_path = f"branch {branch_idx}" + (f" > {path}" if path else "")
                        results.append((desc, new_path))
                else:
                    # Otherwise, use description of current branch
                    results.append((get_node_description(branch), f"branch {branch_idx}"))
        
        return results
    else:
        # Non-choice node, return its description
        return [(get_node_description(node), "")]


def find_terminal_paths(
    node: RuleNode,
    sym: Tuple[str, str],
    use_first: bool,
    first_sets: Dict[str, Set[Tuple[str, str]]],
    last_sets: Dict[str, Set[Tuple[str, str]]],
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]],
    current_path: List[Tuple[str, int]] = None
) -> List[Tuple[str, List[Tuple[str, int]]]]:
    """
    Find all paths in a node that can produce the specified symbol.
    
    Args:
        node: The node to search
        sym: Target symbol
        use_first: True to use FIRST set, False to use LAST set
        current_path: Current path, format like [('SEQ', 0), ('FIELD', 0), ('CHOICE', 0)]
        
    Returns:
        List of (symbol_description, path) tuples
    """
    if current_path is None:
        current_path = []
    
    # Check if current node can produce target symbol
    if use_first:
        node_set = get_first_set_from_node(node, first_sets, nullable, symbol_terminals, nonterminals_set)
    else:
        node_set = get_last_set_from_node(node, last_sets, nullable, symbol_terminals, nonterminals_set)
    
    if sym not in node_set:
        return []
    
    results = []
    
    # Handle different node types
    if isinstance(node, (StringNode, PatternNode)):
        # Terminal node, return directly
        results.append((get_node_description(node), current_path.copy()))
    
    elif isinstance(node, SymbolNode):
        # Symbol node
        symbol = ('SYMBOL', node.name)
        if is_terminal_tuple(symbol, symbol_terminals):
            # Is terminal
            results.append((get_node_description(node), current_path.copy()))
        else:
            # Is nonterminal, record symbol name
            results.append((get_node_description(node), current_path.copy()))
    
    elif isinstance(node, SeqNode):
        # Sequence node, find the member that can produce the symbol
        if use_first:
            # Use FIRST: search from left to right for the first that can produce
            for i, member in enumerate(node.members):
                member_set = get_first_set_from_node(member, first_sets, nullable, symbol_terminals, nonterminals_set)
                if sym in member_set:
                    sub_results = find_terminal_paths(
                        member, sym, use_first, first_sets, last_sets, nullable, 
                        symbol_terminals, nonterminals_set, current_path + [('SEQ', i)]
                    )
                    results.extend(sub_results)
                
                # If not nullable, stop
                if not is_nullable_node(member, nullable, symbol_terminals, nonterminals_set):
                    break
        else:
            # Use LAST: search from right to left for the last that can produce
            for i in range(len(node.members) - 1, -1, -1):
                member = node.members[i]
                member_set = get_last_set_from_node(member, last_sets, nullable, symbol_terminals, nonterminals_set)
                if sym in member_set:
                    sub_results = find_terminal_paths(
                        member, sym, use_first, first_sets, last_sets, nullable,
                        symbol_terminals, nonterminals_set, current_path + [('SEQ', i)]
                    )
                    results.extend(sub_results)
                
                # If not nullable, stop
                if not is_nullable_node(member, nullable, symbol_terminals, nonterminals_set):
                    break
    
    elif isinstance(node, ChoiceNode):
        # Choice node, find all branches that can produce the symbol
        for i, branch in enumerate(node.members):
            branch_set = get_first_set_from_node(branch, first_sets, nullable, symbol_terminals, nonterminals_set) if use_first \
                        else get_last_set_from_node(branch, last_sets, nullable, symbol_terminals, nonterminals_set)
            if sym in branch_set:
                sub_results = find_terminal_paths(
                    branch, sym, use_first, first_sets, last_sets, nullable,
                    symbol_terminals, nonterminals_set, current_path + [('CHOICE', i)]
                )
                results.extend(sub_results)
    
    elif isinstance(node, (RepeatNode, Repeat1Node)):
        # Repeat node
        node_type = 'REPEAT' if isinstance(node, RepeatNode) else 'REPEAT1'
        sub_results = find_terminal_paths(
            node.content, sym, use_first, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [(node_type, 0)]
        )
        results.extend(sub_results)
    
    elif isinstance(node, FieldNode):
        # Field node
        sub_results = find_terminal_paths(
            node.content, sym, use_first, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [('FIELD', 0)]
        )
        results.extend(sub_results)
    
    elif isinstance(node, AliasNode):
        # Alias node
        sub_results = find_terminal_paths(
            node.content, sym, use_first, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [('ALIAS', 0)]
        )
        results.extend(sub_results)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        # Precedence node
        node_type = 'PREC'
        sub_results = find_terminal_paths(
            node.content, sym, use_first, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [(node_type, 0)]
        )
        results.extend(sub_results)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        # Token node
        node_type = 'TOKEN' if isinstance(node, TokenNode) else 'IMMEDIATE_TOKEN'
        sub_results = find_terminal_paths(
            node.content, sym, use_first, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [(node_type, 0)]
        )
        results.extend(sub_results)
    
    elif isinstance(node, BlankNode):
        # Blank node
        pass
    
    return results


def collect_adjacency_productions(
    node: RuleNode,
    sym1: Tuple[str, str],
    sym2: Tuple[str, str],
    first_sets: Dict[str, Set[Tuple[str, str]]],
    last_sets: Dict[str, Set[Tuple[str, str]]],
    nullable: Dict[str, bool],
    symbol_terminals: Set[Tuple[str, str]],
    nonterminals_set: Set[Tuple[str, str]],
    current_path: List[Tuple[str, int]] = None
) -> List[Dict]:
    """
    Collect detailed information about productions that can produce consecutive symbols.
    
    Args:
        current_path: Current path
        
    Returns:
        List of production information dictionaries
    """
    if current_path is None:
        current_path = []
    
    productions = []
    
    if isinstance(node, SeqNode):
        # Check if adjacent positions in sequence can produce (sym1, sym2)
        for i in range(len(node.members)):
            current_node = node.members[i]
            current_last = get_last_set_from_node(current_node, last_sets, nullable, symbol_terminals, nonterminals_set)
            
            # Only continue if current node's LAST contains sym1
            if sym1 not in current_last:
                continue
            
            # Find all paths that can produce sym1
            left_paths = find_terminal_paths(
                current_node, sym1, False,  # False = use LAST set
                first_sets, last_sets, nullable, symbol_terminals, nonterminals_set,
                current_path + [('SEQ', i)]
            )
            
            # Find subsequent nodes that can produce sym2
            j = i + 1
            while j < len(node.members):
                next_node = node.members[j]
                next_first = get_first_set_from_node(next_node, first_sets, nullable, symbol_terminals, nonterminals_set)
                
                # Check if next_node can produce sym2
                if sym2 in next_first:
                    # Find all paths that can produce sym2
                    right_paths = find_terminal_paths(
                        next_node, sym2, True,  # True = use FIRST set
                        first_sets, last_sets, nullable, symbol_terminals, nonterminals_set,
                        current_path + [('SEQ', j)]
                    )
                    
                    # Create a production for each left-right path combination
                    for left_desc, left_path in left_paths:
                        for right_desc, right_path in right_paths:
                            productions.append({
                                'left_symbol': left_desc,
                                'right_symbol': right_desc,
                                'pattern': 'seq',
                                'left_path': left_path,
                                'right_path': right_path
                            })
                
                # If next member is not nullable, stop
                if not is_nullable_node(next_node, nullable, symbol_terminals, nonterminals_set):
                    break
                
                j += 1
        
        # Recursively check each member in the sequence
        for i, member in enumerate(node.members):
            sub_productions = collect_adjacency_productions(
                member, sym1, sym2, first_sets, last_sets, nullable, 
                symbol_terminals, nonterminals_set, current_path + [('SEQ', i)]
            )
            productions.extend(sub_productions)
    
    elif isinstance(node, ChoiceNode):
        # Check each choice branch
        for i, member in enumerate(node.members):
            sub_productions = collect_adjacency_productions(
                member, sym1, sym2, first_sets, last_sets, nullable,
                symbol_terminals, nonterminals_set, current_path + [('CHOICE', i)]
            )
            productions.extend(sub_productions)
    
    elif isinstance(node, (RepeatNode, Repeat1Node)):
        # Check LAST and FIRST sets of repeat content
        content_first = get_first_set_from_node(node.content, first_sets, nullable, symbol_terminals, nonterminals_set)
        content_last = get_last_set_from_node(node.content, last_sets, nullable, symbol_terminals, nonterminals_set)
        
        # Repeat node can produce multiple repetitions, so LAST and FIRST can be adjacent
        if sym1 in content_last and sym2 in content_first:
            node_type = 'REPEAT' if isinstance(node, RepeatNode) else 'REPEAT1'
            
            # Find all paths that can produce sym1
            left_paths = find_terminal_paths(
                node.content, sym1, False,  # False = LAST
                first_sets, last_sets, nullable, symbol_terminals, nonterminals_set,
                current_path + [(node_type, 0)]
            )
            
            # Find all paths that can produce sym2
            right_paths = find_terminal_paths(
                node.content, sym2, True,  # True = FIRST
                first_sets, last_sets, nullable, symbol_terminals, nonterminals_set,
                current_path + [(node_type, 0)]
            )
            
            for left_desc, left_path in left_paths:
                for right_desc, right_path in right_paths:
                    productions.append({
                        'left_symbol': left_desc,
                        'right_symbol': right_desc,
                        'pattern': 'repeat' if isinstance(node, RepeatNode) else 'repeat1',
                        'left_path': left_path,
                        'right_path': right_path
                    })
        
        # Recursively check repeat content itself
        node_type = 'REPEAT' if isinstance(node, RepeatNode) else 'REPEAT1'
        sub_productions = collect_adjacency_productions(
            node.content, sym1, sym2, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [(node_type, 0)]
        )
        productions.extend(sub_productions)
    
    elif isinstance(node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        # Recursively check content
        sub_productions = collect_adjacency_productions(
            node.content, sym1, sym2, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [('PREC', 0)]
        )
        productions.extend(sub_productions)
    
    elif isinstance(node, (FieldNode, AliasNode)):
        # Recursively check content
        node_type = 'FIELD' if isinstance(node, FieldNode) else 'ALIAS'
        sub_productions = collect_adjacency_productions(
            node.content, sym1, sym2, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [(node_type, 0)]
        )
        productions.extend(sub_productions)
    
    elif isinstance(node, (TokenNode, ImmediateTokenNode)):
        # Recursively check content
        node_type = 'TOKEN' if isinstance(node, TokenNode) else 'IMMEDIATE_TOKEN'
        sub_productions = collect_adjacency_productions(
            node.content, sym1, sym2, first_sets, last_sets, nullable,
            symbol_terminals, nonterminals_set, current_path + [(node_type, 0)]
        )
        productions.extend(sub_productions)
    
    return productions


def find_rules_producing_adjacency_detailed(
    sym1: Tuple[str, str],
    sym2: Tuple[str, str],
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]]
) -> List[Dict]:
    """
    Find rules that directly produce two consecutive symbols and return detailed information.
    
    Example:
        S -> A
        A -> BC
        B -> d
        C -> e
        Input (d, e) should return:
        [
            {
                'rule': 'A',
                'productions': [
                    {
                        'left_symbol': 'B',
                        'right_symbol': 'C',
                        'pattern': 'seq'
                    }
                ]
            }
        ]
    
    Args:
        sym1: First symbol (terminal)
        sym2: Second symbol (terminal)
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals
        
    Returns:
        List of dictionaries with detailed information, each containing:
        - rule: Rule name
        - productions: List of productions, each containing:
          - left_symbol: Symbol/node description producing the first symbol
          - right_symbol: Symbol/node description producing the second symbol
          - pattern: Pattern type ('seq', 'repeat', 'choice', etc.)
    """
    # Derive nonterminals from syntax_rules
    nonterminals_set = {('SYMBOL', rule) for rule in syntax_rules.keys()}
    
    # Compute necessary sets
    nullable = compute_nullable(syntax_rules, symbol_terminals)
    first_sets = compute_first_sets(syntax_rules, symbol_terminals, nullable)
    last_sets = compute_last_sets(syntax_rules, symbol_terminals, nullable)
    
    result_rules = []
    
    # Iterate over each rule
    for rule_name, rule_node in syntax_rules.items():
        productions = collect_adjacency_productions(
            rule_node,
            sym1,
            sym2,
            first_sets,
            last_sets,
            nullable,
            symbol_terminals,
            nonterminals_set
        )
        
        if productions:
            result_rules.append({
                'rule': rule_name,
                'productions': productions
            })
    
    return result_rules
