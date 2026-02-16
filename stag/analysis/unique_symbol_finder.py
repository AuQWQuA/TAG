"""
Unique Symbol Finder

Find unique symbols after terminals for grammar transformation.
"""

from ..grammar.types import *
from typing import Dict, Set, List, Optional, Tuple
from copy import deepcopy


def _compute_first_set(node: RuleNode, syntax_rules: Dict[str, RuleNode], 
                      visited: Optional[Set[str]] = None,
                      symbol_terminals: Optional[Set[Tuple[str, str]]] = None) -> Set[Tuple]:
    """
    Compute FIRST set for node (all terminals that can appear at the beginning).
    
    Args:
        node: Rule node
        syntax_rules: Syntax rule dictionary
        visited: Set of visited nonterminals (prevent cycles)
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
    
    Returns:
        FIRST set containing all possible starting terminals
    """
    if visited is None:
        visited = set()
    
    if symbol_terminals is None:
        symbol_terminals = set()
    
    unwrapped = _unwrap_node(node)
    first_set = set()
    
    # Terminals
    if isinstance(unwrapped, StringNode):
        first_set.add(('STRING', unwrapped.value))
    elif isinstance(unwrapped, PatternNode):
        first_set.add(('PATTERN', unwrapped.value))
    elif isinstance(unwrapped, BlankNode):
        # BLANK has no FIRST
        pass
    
    # Nonterminals
    elif isinstance(unwrapped, SymbolNode):
        symbol_name = unwrapped.name
        # Prevent cycles
        if symbol_name in visited:
            return first_set
        visited.add(symbol_name)
        
        # Find symbol definition
        if symbol_name in syntax_rules:
            first_set.update(_compute_first_set(syntax_rules[symbol_name], syntax_rules, visited, symbol_terminals))
        elif ('SYMBOL', symbol_name) in symbol_terminals:
            # In symbol_terminals, treat as terminal
            first_set.add(('SYMBOL', symbol_name))
        
        visited.discard(symbol_name)
    
    # SEQ: FIRST of first element, if first can be empty, include following
    elif isinstance(unwrapped, SeqNode):
        for member in unwrapped.members:
            member_first = _compute_first_set(member, syntax_rules, visited, symbol_terminals)
            first_set.update(member_first)
            # If this member is not optional (must appear), stop
            # Even if member_first is empty (possibly due to recursion), stop to avoid
            # incorrectly including following members
            if not _is_optional(member):
                break
    
    # CHOICE: Union of all branches' FIRST
    elif isinstance(unwrapped, ChoiceNode):
        for member in unwrapped.members:
            first_set.update(_compute_first_set(member, syntax_rules, visited, symbol_terminals))
    
    # REPEAT/REPEAT1: FIRST of content
    elif isinstance(unwrapped, (RepeatNode, Repeat1Node)):
        first_set.update(_compute_first_set(unwrapped.content, syntax_rules, visited, symbol_terminals))
    
    return first_set


def _compute_last_set(node: RuleNode, syntax_rules: Dict[str, RuleNode], 
                     visited: Optional[Set[str]] = None,
                     symbol_terminals: Optional[Set[Tuple[str, str]]] = None) -> Set[Tuple]:
    """
    Compute LAST set for node (all terminals that can appear at the end).
    
    Args:
        node: Rule node
        syntax_rules: Syntax rule dictionary
        visited: Set of visited nonterminals (prevent cycles)
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
    
    Returns:
        LAST set containing all possible ending terminals
    """
    if visited is None:
        visited = set()
    
    if symbol_terminals is None:
        symbol_terminals = set()
    
    unwrapped = _unwrap_node(node)
    last_set = set()
    
    # Terminals
    if isinstance(unwrapped, StringNode):
        last_set.add(('STRING', unwrapped.value))
    elif isinstance(unwrapped, PatternNode):
        last_set.add(('PATTERN', unwrapped.value))
    elif isinstance(unwrapped, BlankNode):
        # BLANK has no LAST
        pass
    
    # Nonterminals
    elif isinstance(unwrapped, SymbolNode):
        symbol_name = unwrapped.name
        # Prevent cycles
        if symbol_name in visited:
            return last_set
        visited.add(symbol_name)
        
        # Find symbol definition
        if symbol_name in syntax_rules:
            last_set.update(_compute_last_set(syntax_rules[symbol_name], syntax_rules, visited, symbol_terminals))
        elif ('SYMBOL', symbol_name) in symbol_terminals:
            # In symbol_terminals, treat as terminal
            last_set.add(('SYMBOL', symbol_name))
        
        visited.discard(symbol_name)
    
    # SEQ: Start from last element, if optional continue backwards
    elif isinstance(unwrapped, SeqNode):
        for member in reversed(unwrapped.members):
            member_last = _compute_last_set(member, syntax_rules, visited, symbol_terminals)
            last_set.update(member_last)
            # If this member is not optional (must appear), stop
            # Even if member_last is empty (possibly due to recursion), stop to avoid
            # incorrectly including preceding members
            if not _is_optional(member):
                break
    
    # CHOICE: Union of all branches' LAST
    elif isinstance(unwrapped, ChoiceNode):
        for member in unwrapped.members:
            last_set.update(_compute_last_set(member, syntax_rules, visited, symbol_terminals))
    
    # REPEAT/REPEAT1: LAST of content
    elif isinstance(unwrapped, (RepeatNode, Repeat1Node)):
        last_set.update(_compute_last_set(unwrapped.content, syntax_rules, visited, symbol_terminals))
    
    return last_set


def compute_prefix_last_set(
    prefix_sequence: Optional[SeqNode],
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]]
) -> Set[Tuple]:
    """
    Compute LAST set for prefix_sequence (all possible last symbols).
    
    Args:
        prefix_sequence: Prefix sequence (SeqNode)
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals
    
    Returns:
        LAST set containing all terminals that can end prefix_sequence
        If prefix_sequence is None or empty, returns empty set
    """
    if prefix_sequence is None:
        return set()
    
    return _compute_last_set(prefix_sequence, syntax_rules, None, symbol_terminals)


def _unwrap_node(node: RuleNode) -> RuleNode:
    """
    Unwrap wrapper nodes to extract core content.
    
    Args:
        node: Rule node
    
    Returns:
        Unwrapped core node
    """
    if isinstance(node, (FieldNode, AliasNode, PrecNode, PrecDynamicNode,
                        PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode)):
        return _unwrap_node(node.content)
    return node


def _is_optional(node: RuleNode) -> bool:
    """
    Determine if node is optional (may not appear).
    
    Args:
        node: Rule node
    
    Returns:
        True if node is optional
    """
    unwrapped = _unwrap_node(node)
    
    # BLANK is optional
    if isinstance(unwrapped, BlankNode):
        return True
    
    # REPEAT can be 0 times
    if isinstance(unwrapped, RepeatNode):
        return True
    
    # CHOICE containing BLANK is optional
    if isinstance(unwrapped, ChoiceNode):
        for member in unwrapped.members:
            if isinstance(_unwrap_node(member), BlankNode):
                return True
    
    return False


def _extract_symbol_from_node(node: RuleNode) -> Optional[Tuple]:
    """
    Extract symbol (terminal or nonterminal) from node.
    
    Args:
        node: Rule node
    
    Returns:
        Symbol tuple ('SYMBOL', name) / ('STRING', value) / ('PATTERN', value)
        Returns None if cannot extract
    """
    unwrapped = _unwrap_node(node)
    
    if isinstance(unwrapped, SymbolNode):
        return ('SYMBOL', unwrapped.name)
    elif isinstance(unwrapped, StringNode):
        return ('STRING', unwrapped.value)
    elif isinstance(unwrapped, PatternNode):
        return ('PATTERN', unwrapped.value)
    elif isinstance(unwrapped, ChoiceNode):
        # For CHOICE, extract non-BLANK option (if all options are same)
        non_blank_symbols = []
        for member in unwrapped.members:
            if not isinstance(_unwrap_node(member), BlankNode):
                sym = _extract_symbol_from_node(member)
                if sym:
                    non_blank_symbols.append(sym)
        
        # If all non-BLANK options are the same symbol, return it
        if non_blank_symbols and all(s == non_blank_symbols[0] for s in non_blank_symbols):
            return non_blank_symbols[0]
    
    return None


def _count_nonterminal_usage(nonterminal_name: str, syntax_rules: Dict[str, RuleNode]) -> int:
    """
    Count how many times a nonterminal is used across all syntax rules.
    
    Args:
        nonterminal_name: Nonterminal name
        syntax_rules: Syntax rule dictionary
    
    Returns:
        Usage count
    """
    count = 0
    for rule_node in syntax_rules.values():
        referenced = extract_nonterminals(rule_node)
        if nonterminal_name in referenced:
            count += 1
    return count


def _find_terminal_in_seq(members: List[RuleNode], terminal: Tuple) -> Optional[int]:
    """
    Find position of terminal in SEQ member list.
    
    Args:
        members: SEQ node member list
        terminal: Terminal to find ('STRING', value) etc.
    
    Returns:
        Index in list, or None if not found
    """
    for i, member in enumerate(members):
        unwrapped = _unwrap_node(member)
        
        # Direct match
        if terminal[0] == 'STRING' and isinstance(unwrapped, StringNode) and unwrapped.value == terminal[1]:
            return i
        elif terminal[0] == 'PATTERN' and isinstance(unwrapped, PatternNode) and unwrapped.value == terminal[1]:
            return i
        elif terminal[0] == 'SYMBOL' and isinstance(unwrapped, SymbolNode) and unwrapped.name == terminal[1]:
            return i
        
        # Search in nested SEQ
        if isinstance(unwrapped, SeqNode):
            nested_idx = _find_terminal_in_seq(unwrapped.members, terminal)
            if nested_idx is not None:
                return i  # Return outer index
        
        # Search in CHOICE
        if isinstance(unwrapped, ChoiceNode):
            for choice_member in unwrapped.members:
                if _matches_terminal(_unwrap_node(choice_member), terminal):
                    return i
    
    return None


def _matches_terminal(node: RuleNode, terminal: Tuple) -> bool:
    """
    Check if node matches given terminal.
    
    Args:
        node: Rule node
        terminal: Terminal tuple
    
    Returns:
        True if matches
    """
    if terminal[0] == 'STRING' and isinstance(node, StringNode) and node.value == terminal[1]:
        return True
    elif terminal[0] == 'PATTERN' and isinstance(node, PatternNode) and node.value == terminal[1]:
        return True
    elif terminal[0] == 'SYMBOL' and isinstance(node, SymbolNode) and node.name == terminal[1]:
        return True
    return False


def find_unique_symbol_after_terminal(
    rule_name: str,
    terminal: Tuple,
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]],
    occurrence: int = 1
) -> Optional[Dict]:
    """
    Find unique symbol after given terminal and the mandatory non-empty sequence before it.
    
    Args:
        rule_name: Rule name
        terminal: Starting terminal, format ('STRING', 'def') or ('SYMBOL', 'name') etc.
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals)
        occurrence: Find the Nth unique symbol, default 1 (first)
    
    Returns:
        Dictionary containing:
        - 'unique_symbol': Unique symbol tuple
        - 'unique_symbol_node': Unique symbol's corresponding node
        - 'unique_symbol_path': Path to unique symbol [('SEQ', 4), ('FIELD', 0), ...]
        - 'is_terminal': Whether it's a terminal
        - 'prefix_sequence': Prefix sequence (SeqNode, preserving original structure)
        - 'prefix_last_set': LAST set of prefix_sequence (all possible last terminals)
        - 'following_first_set': FIRST set of symbols immediately following unique symbol
        
        Returns None if not found
    
    Example:
        For function_definition + 'def':
        {
            'unique_symbol': ('SYMBOL', 'parameters'),
            'unique_symbol_node': SymbolNode(name='parameters'),
            'unique_symbol_path': [('SEQ', 4), ('FIELD', 0)],
            'is_terminal': False,
            'prefix_sequence': SeqNode(members=[
                SymbolNode(name='identifier'),
                ChoiceNode(members=[SymbolNode(name='type_parameter'), BlankNode()])
            ]),
            'following_first_set': {('STRING', '->'), ('STRING', ':')}
        }
    """
    if rule_name not in syntax_rules:
        return None
    
    rule_node = syntax_rules[rule_name]
    unwrapped = _unwrap_node(rule_node)
    
    # Support SEQ type rules (after unwrapping)
    if not isinstance(unwrapped, SeqNode):
        return None
    
    # Find terminal position
    terminal_idx = _find_terminal_in_seq(unwrapped.members, terminal)
    if terminal_idx is None:
        return None
    
    # Search for Nth unique terminal starting from after terminal position
    # Use list wrapper for occurrence_count to share in recursion
    occurrence_count = [0]
    
    # Construct temporary SeqNode with only members after terminal
    remaining_seq = SeqNode(members=unwrapped.members[terminal_idx + 1:])
    
    # Call helper function to find
    result = _find_terminals_in_seq(
        remaining_seq,
        syntax_rules,
        symbol_terminals,
        [],  # Initial path is empty
        [],  # Initial prefix is empty
        occurrence,
        occurrence_count
    )
    
    if result is None:
        return None
    
    # Get path prefix from rule root to unwrapped node (e.g., PREC_RIGHT etc.)
    unwrap_path = _get_unwrap_path(rule_node)
    
    # Adjust path and index since we passed truncated seq
    # Need to offset index by terminal_idx + 1
    if result['unique_symbol_path'] and result['unique_symbol_path'][0][0] == 'SEQ':
        path_type, path_idx = result['unique_symbol_path'][0]
        result['unique_symbol_path'][0] = (path_type, path_idx + terminal_idx + 1)
    
    # Add unwrap path prefix to path
    result['unique_symbol_path'] = unwrap_path + result['unique_symbol_path']
    
    unique_symbol = result['unique_symbol']
    unique_symbol_node = result['unique_symbol_node']
    unique_symbol_path = result['unique_symbol_path']
    unique_symbol_is_terminal = result['is_terminal']
    inner_seq_node = result['seq_node']
    inner_symbol_idx = result['unique_symbol_idx']
    prefix_members = result['prefix_members']
    
    # If prefix_members is empty (terminal and unique_symbol are adjacent),
    # add member at terminal position to prefix_sequence
    if not prefix_members:
        prefix_members = [deepcopy(unwrapped.members[terminal_idx])]
    
    # Build prefix sequence SeqNode (preserving original syntax structure)
    prefix_sequence = SeqNode(members=prefix_members)
    
    # Compute following_first_set: FIRST set after unique_symbol in inner_seq_node
    following_first_set = set()
    has_following_in_inner = False
    
    for j in range(inner_symbol_idx + 1, len(inner_seq_node.members)):
        m = inner_seq_node.members[j]
        m_first = _compute_first_set(m, syntax_rules, None, symbol_terminals)
        following_first_set.update(m_first)
        
        if not _is_optional(m):
            has_following_in_inner = True
            break
    
    # If no following content in inner (or all optional), continue searching outer rule
    if not has_following_in_inner:
        # Check if entered nonterminal from unique_symbol_path
        outer_nonterminal_idx = None
        for i, path_item in enumerate(unique_symbol_path):
            if path_item[0] == 'SYMBOL':
                # Found nonterminal entry marker, look back for nearest SEQ index
                for j in range(i - 1, -1, -1):
                    if unique_symbol_path[j][0] == 'SEQ':
                        outer_nonterminal_idx = unique_symbol_path[j][1]
                        break
                break
        
        if outer_nonterminal_idx is not None:
            # Found inside nonterminal, check content after outer nonterminal
            has_required_after = False
            for j in range(outer_nonterminal_idx + 1, len(unwrapped.members)):
                m = unwrapped.members[j]
                m_first = _compute_first_set(m, syntax_rules, None, symbol_terminals)
                following_first_set.update(m_first)
                
                if not _is_optional(m):
                    has_required_after = True
                    break
            
            # If outer following is all optional, need global FOLLOW set for this rule
            if not has_required_after:
                follow_set = compute_follow_set(rule_name, syntax_rules, symbol_terminals)
                following_first_set.update(follow_set)
        else:
            # Found in outer (didn't enter nonterminal), check content after in outer
            adjusted_idx = inner_symbol_idx + terminal_idx + 1
            has_required_after = False
            for j in range(adjusted_idx + 1, len(unwrapped.members)):
                m = unwrapped.members[j]
                m_first = _compute_first_set(m, syntax_rules, None, symbol_terminals)
                following_first_set.update(m_first)
                
                if not _is_optional(m):
                    has_required_after = True
                    break
            
            # If rule's internal following is all optional, need global FOLLOW set
            if not has_required_after:
                follow_set = compute_follow_set(rule_name, syntax_rules, symbol_terminals)
                following_first_set.update(follow_set)
    
    # Compute prefix_last_set
    prefix_last_set = compute_prefix_last_set(prefix_sequence, syntax_rules, symbol_terminals)
    
    # Check if prefix_sequence is completely optional (all members may not appear)
    # If so, terminal itself should also be in prefix_last_set
    prefix_all_optional = all(_is_optional(m) for m in prefix_sequence.members)
    if prefix_all_optional:
        # Add terminal itself
        prefix_last_set.add(terminal)
    
    return {
        'unique_symbol': unique_symbol,
        'unique_symbol_node': unique_symbol_node,
        'unique_symbol_path': unique_symbol_path,
        'is_terminal': unique_symbol_is_terminal,
        'prefix_sequence': prefix_sequence,
        'prefix_last_set': prefix_last_set,
        'following_first_set': following_first_set
    }


def _get_unwrap_path(node: RuleNode) -> List[Tuple]:
    """
    Get path from rule root to unwrapped core node.
    
    Args:
        node: Rule node
    
    Returns:
        Path list, e.g., [('PREC_RIGHT', 0), ('FIELD', 0)]
        Returns empty list if no wrapper nodes
    """
    path = []
    current = node
    
    while isinstance(current, (FieldNode, AliasNode, PrecNode, PrecDynamicNode,
                               PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode)):
        if isinstance(current, FieldNode):
            path.append(('FIELD', 0))
        elif isinstance(current, AliasNode):
            path.append(('ALIAS', 0))
        elif isinstance(current, PrecNode):
            path.append(('PREC', 0))
        elif isinstance(current, PrecDynamicNode):
            path.append(('PREC_DYNAMIC', 0))
        elif isinstance(current, PrecLeftNode):
            path.append(('PREC_LEFT', 0))
        elif isinstance(current, PrecRightNode):
            path.append(('PREC_RIGHT', 0))
        elif isinstance(current, TokenNode):
            path.append(('TOKEN', 0))
        elif isinstance(current, ImmediateTokenNode):
            path.append(('IMMEDIATE_TOKEN', 0))
        
        current = current.content
    
    return path


def _find_terminals_in_seq(
    seq_node: SeqNode,
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]],
    current_path: List[Tuple],
    prefix_members: List[RuleNode],
    occurrence: int,
    occurrence_count: List[int]  # Use list to share state in recursion
) -> Optional[Dict]:
    """
    Find Nth unique terminal in SeqNode (recursively enter nonterminals).
    
    Args:
        seq_node: SEQ node
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals
        current_path: Current path
        prefix_members: Accumulated prefix member list
        occurrence: Find Nth unique terminal
        occurrence_count: Current unique terminal count found (list form for recursive sharing)
    
    Returns:
        Dictionary containing:
        - unique_symbol, unique_symbol_node, unique_symbol_path, prefix_members
        - unique_symbol_idx: Index of found symbol in current seq_node
        - seq_node: Reference to current seq_node
        Returns None if not found
    """
    for i, member in enumerate(seq_node.members):
        unwrapped_member = _unwrap_node(member)
        symbol = _extract_symbol_from_node(member)
        
        if symbol is None:
            prefix_members.append(deepcopy(member))
            continue
        
        if _is_optional(member):
            prefix_members.append(deepcopy(member))
            continue
        
        # Check if it's a terminal
        if symbol[0] in ('STRING', 'PATTERN'):
            # Found terminal, increment count
            occurrence_count[0] += 1
            
            if occurrence_count[0] == occurrence:
                # Found Nth unique terminal
                path_to_symbol = current_path + [('SEQ', i)]
                current = member
                path_stack = []
                while current != unwrapped_member:
                    if isinstance(current, FieldNode):
                        path_stack.append(('FIELD', 0))
                        current = current.content
                    elif isinstance(current, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
                        path_stack.append((current.type, 0))
                        current = current.content
                    elif isinstance(current, AliasNode):
                        path_stack.append(('ALIAS', 0))
                        current = current.content
                    elif isinstance(current, (TokenNode, ImmediateTokenNode)):
                        path_stack.append((current.type, 0))
                        current = current.content
                    else:
                        break
                path_to_symbol.extend(path_stack)
                
                return {
                    'unique_symbol': symbol,
                    'unique_symbol_node': unwrapped_member,
                    'unique_symbol_path': path_to_symbol,
                    'is_terminal': True,
                    'prefix_members': prefix_members,
                    'unique_symbol_idx': i,
                    'seq_node': seq_node
                }
            else:
                # Haven't reached specified count, add to prefix and continue
                prefix_members.append(deepcopy(member))
        
        elif symbol[0] == 'SYMBOL':
            # Nonterminal, check if should recursively enter
            if symbol[1] not in syntax_rules:
                prefix_members.append(deepcopy(member))
                continue
            
            # Check if nonterminal is globally unique (only used by one rule)
            if _count_nonterminal_usage(symbol[1], syntax_rules) > 1:
                # Not globally unique, skip recursion, add to prefix and continue
                prefix_members.append(deepcopy(member))
                continue
            
            nonterminal_rule = syntax_rules[symbol[1]]
            unwrapped_nt = _unwrap_node(nonterminal_rule)
            
            if not isinstance(unwrapped_nt, SeqNode):
                prefix_members.append(deepcopy(member))
                continue
            
            # Build path entering nonterminal
            path_to_nt = current_path + [('SEQ', i)]
            current = member
            path_stack = []
            while current != unwrapped_member:
                if isinstance(current, FieldNode):
                    path_stack.append(('FIELD', 0))
                    current = current.content
                elif isinstance(current, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
                    path_stack.append((current.type, 0))
                    current = current.content
                elif isinstance(current, AliasNode):
                    path_stack.append(('ALIAS', 0))
                    current = current.content
                elif isinstance(current, (TokenNode, ImmediateTokenNode)):
                    path_stack.append((current.type, 0))
                    current = current.content
                else:
                    break
            path_to_nt.extend(path_stack)
            path_to_nt.append(('SYMBOL', symbol[1]))
            
            # Recursive search
            result = _find_terminals_in_seq(
                unwrapped_nt,
                syntax_rules,
                symbol_terminals,
                path_to_nt,
                [],  # Nonterminal internal prefix starts empty
                occurrence,
                occurrence_count  # Share count
            )
            
            if result:
                # Found Nth terminal inside nonterminal
                # Only use outer prefix when inner prefix is empty
                if not result['prefix_members']:
                    result['prefix_members'] = prefix_members
                return result
            else:
                # Not found inside nonterminal (traversed completely),
                # add to prefix and continue outer search
                prefix_members.append(deepcopy(member))
    
    return None


def _find_nonterminal_usages(
    nonterminal: str,
    syntax_rules: Dict[str, RuleNode]
) -> List[Tuple[str, Optional[SeqNode], int, Optional[RuleNode]]]:
    """
    Find all usage locations of nonterminal in all rules.
    
    Returns:
        List [(rule_name, containing SeqNode or None, index in SEQ or -1, repeat_content or None), ...]
        - When SeqNode is None, nonterminal is directly in rule's CHOICE/top-level
        - When repeat_content is not None, nonterminal is in REPEAT,
          can be followed by FIRST of repeat_content
    """
    usages = []
    
    def search_in_node(node: RuleNode, parent_seq: SeqNode = None, seq_idx: int = -1, 
                       in_repeat: RuleNode = None):
        unwrapped = _unwrap_node(node)
        
        if isinstance(unwrapped, SymbolNode):
            if unwrapped.name == nonterminal:
                # Record usage location (including repeat info)
                usages.append((rule_name, parent_seq, seq_idx, in_repeat))
        
        elif isinstance(unwrapped, SeqNode):
            for i, member in enumerate(unwrapped.members):
                search_in_node(member, unwrapped, i, in_repeat)
        
        elif isinstance(unwrapped, ChoiceNode):
            for member in unwrapped.members:
                search_in_node(member, parent_seq, seq_idx, in_repeat)
        
        elif isinstance(unwrapped, (RepeatNode, Repeat1Node)):
            # Pass REPEAT content, indicating can be followed by its own FIRST
            search_in_node(unwrapped.content, parent_seq, seq_idx, unwrapped.content)
    
    for rule_name, rule_node in syntax_rules.items():
        search_in_node(rule_node)
    
    return usages


def compute_follow_set(
    nonterminal: str,
    syntax_rules: Dict[str, RuleNode],
    symbol_terminals: Set[Tuple[str, str]],
    max_iterations: int = 100
) -> Set[Tuple]:
    """
    Compute FOLLOW set for nonterminal using fixed-point iteration.
    
    Args:
        nonterminal: Nonterminal name
        syntax_rules: Syntax rule dictionary
        symbol_terminals: Set of SYMBOL type terminals
        max_iterations: Maximum iterations (prevent infinite loops)
    
    Returns:
        FOLLOW set containing all terminals that can follow the nonterminal
    """
    # Precompute all nonterminal usage locations
    all_usages = {}
    for nt in syntax_rules.keys():
        all_usages[nt] = _find_nonterminal_usages(nt, syntax_rules)
    
    # Initialize all FOLLOW sets to empty
    follow_sets = {nt: set() for nt in syntax_rules.keys()}
    
    # Fixed-point iteration
    for _ in range(max_iterations):
        changed = False
        
        for nt, usages in all_usages.items():
            for rule_name, parent_seq, seq_idx, repeat_content in usages:
                old_size = len(follow_sets[nt])
                
                # If in REPEAT, can be followed by FIRST of REPEAT content
                if repeat_content is not None:
                    repeat_first = _compute_first_set(repeat_content, syntax_rules, None, symbol_terminals)
                    follow_sets[nt].update(repeat_first)
                
                if parent_seq is None:
                    # Nonterminal directly in rule's CHOICE/top-level, inherit rule's FOLLOW
                    if rule_name in follow_sets:
                        follow_sets[nt].update(follow_sets[rule_name])
                else:
                    # Compute FIRST set after seq_idx
                    all_optional_after = True
                    for j in range(seq_idx + 1, len(parent_seq.members)):
                        m = parent_seq.members[j]
                        m_first = _compute_first_set(m, syntax_rules, None, symbol_terminals)
                        follow_sets[nt].update(m_first)
                        
                        if not _is_optional(m):
                            all_optional_after = False
                            break
                    
                    # If all following are optional, add rule's FOLLOW
                    if all_optional_after and rule_name in follow_sets:
                        follow_sets[nt].update(follow_sets[rule_name])
                
                if len(follow_sets[nt]) > old_size:
                    changed = True
        
        if not changed:
            break
    
    return follow_sets.get(nonterminal, set())
