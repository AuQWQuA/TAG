"""
Unique Prefix Finder

Find grammar rules with unique prefixes that can be used for disambiguation.
"""

from ..grammar.types import *
from typing import Dict, Set, List
from copy import deepcopy


def _contains_immediate_symbol(node: RuleNode) -> bool:
    """
    Determine if node directly contains SYMBOL/TOKEN (would be encountered immediately).
    Used to determine whether to stop collecting prefixes.
    
    Args:
        node: Rule node
    
    Returns:
        True if node would immediately encounter SYMBOL/TOKEN
    """
    if isinstance(node, (SymbolNode, TokenNode, ImmediateTokenNode)):
        return True
    
    # For wrapper nodes, check content
    if isinstance(node, (FieldNode, AliasNode, PrecNode, PrecDynamicNode,
                        PrecLeftNode, PrecRightNode)):
        return _contains_immediate_symbol(node.content)
    
    # CHOICE: Only counts if all branches would encounter SYMBOL
    # If any branch doesn't contain SYMBOL (like BLANK), it doesn't count
    if isinstance(node, ChoiceNode):
        if not node.members:
            return False
        return all(_contains_immediate_symbol(m) for m in node.members)
    
    # REPEAT: May not execute, so doesn't count
    if isinstance(node, RepeatNode):
        return False
    
    # REPEAT1: Executes at least once, check content
    if isinstance(node, Repeat1Node):
        return _contains_immediate_symbol(node.content)
    
    # SEQ: Check first member
    if isinstance(node, SeqNode):
        if node.members:
            return _contains_immediate_symbol(node.members[0])
        return False
    
    return False


def extract_prefix_strings(node: RuleNode, stopped: bool = False) -> Set[str]:
    """
    Extract all STRING values that may appear before the first SYMBOL/TOKEN.
    
    Args:
        node: Rule node
        stopped: Whether SYMBOL/TOKEN has been encountered (internal recursion param)
    
    Returns:
        Set of all possible prefix strings
    """
    if stopped:
        return set()
    
    # Stop when encountering SYMBOL, TOKEN, IMMEDIATE_TOKEN
    if isinstance(node, (SymbolNode, TokenNode, ImmediateTokenNode)):
        return set()
    
    # Collect STRING when encountered
    if isinstance(node, StringNode):
        return {node.value}
    
    # BLANK, PATTERN are not the strings we want, skip
    if isinstance(node, (BlankNode, PatternNode)):
        return set()
    
    # SEQ: Collect sequentially, stop after encountering SYMBOL
    if isinstance(node, SeqNode):
        result = set()
        for member in node.members:
            if _contains_immediate_symbol(member):
                break
            result.update(extract_prefix_strings(member, False))
        return result
    
    # CHOICE: Collect union of all branches
    if isinstance(node, ChoiceNode):
        result = set()
        for member in node.members:
            result.update(extract_prefix_strings(member, False))
        return result
    
    # REPEAT/REPEAT1: Include content (because it may appear)
    if isinstance(node, (RepeatNode, Repeat1Node)):
        return extract_prefix_strings(node.content, False)
    
    # Wrapper nodes: Recursively process content
    if isinstance(node, (FieldNode, AliasNode, PrecNode, PrecDynamicNode, 
                        PrecLeftNode, PrecRightNode)):
        return extract_prefix_strings(node.content, False)
    
    return set()


def extract_mandatory_prefix_strings(node: RuleNode) -> Set[str]:
    """
    Extract prefix strings that must appear in all paths.
    
    Args:
        node: Rule node
    
    Returns:
        Set of mandatory prefix strings
    """
    # Stop when encountering SYMBOL, TOKEN, IMMEDIATE_TOKEN
    if isinstance(node, (SymbolNode, TokenNode, ImmediateTokenNode)):
        return set()
    
    # STRING is mandatory when encountered
    if isinstance(node, StringNode):
        return {node.value}
    
    # BLANK, PATTERN are not strings
    if isinstance(node, (BlankNode, PatternNode)):
        return set()
    
    # SEQ: Collect mandatory strings sequentially, stop after SYMBOL
    if isinstance(node, SeqNode):
        result = set()
        for member in node.members:
            # Stop at nodes containing SYMBOL/TOKEN
            if _contains_immediate_symbol(member):
                break
            
            mandatory = extract_mandatory_prefix_strings(member)
            result.update(mandatory)
            
            # Continue collecting mandatory prefixes of following members
            # Don't stop because of CHOICE/REPEAT
            # Because there may still be mandatory strings after
            # (e.g., seq(choice('async', BLANK), 'def', $.id))
        return result
    
    # CHOICE: Intersection of all branches (must appear in all)
    if isinstance(node, ChoiceNode):
        if not node.members:
            return set()
        result = extract_mandatory_prefix_strings(node.members[0])
        for member in node.members[1:]:
            result &= extract_mandatory_prefix_strings(member)
        return result
    
    # REPEAT: May not appear, not mandatory
    if isinstance(node, RepeatNode):
        return set()
    
    # REPEAT1: Appears at least once
    if isinstance(node, Repeat1Node):
        return extract_mandatory_prefix_strings(node.content)
    
    # Wrapper nodes: Recursively process content
    if isinstance(node, (FieldNode, AliasNode, PrecNode, PrecDynamicNode, 
                        PrecLeftNode, PrecRightNode)):
        return extract_mandatory_prefix_strings(node.content)
    
    return set()


def _collect_all_strings(node: RuleNode) -> Set[str]:
    """
    Recursively collect all STRING values in node (any position).
    
    Args:
        node: Rule node
    
    Returns:
        Set of all strings
    """
    result = set()
    
    if isinstance(node, StringNode):
        result.add(node.value)
    
    elif isinstance(node, (RepeatNode, Repeat1Node, PrecNode, PrecDynamicNode,
                          PrecLeftNode, PrecRightNode, TokenNode, ImmediateTokenNode)):
        result.update(_collect_all_strings(node.content))
    
    elif isinstance(node, (ChoiceNode, SeqNode)):
        for member in node.members:
            result.update(_collect_all_strings(member))
    
    elif isinstance(node, FieldNode):
        result.update(_collect_all_strings(node.content))
    
    elif isinstance(node, AliasNode):
        result.update(_collect_all_strings(node.content))
    
    return result


def find_unique_prefix_rules(syntax_rules: Dict[str, RuleNode]) -> List[str]:
    """
    Find syntax rules with unique prefixes.
    
    A rule has a unique prefix if:
    - There are STRING values before the first SYMBOL/TOKEN
    - At least one STRING must appear in this rule
    - That STRING only appears in this rule across the entire grammar (globally unique)
    
    Args:
        syntax_rules: Syntax rule dictionary {rule_name: RuleNode}
    
    Returns:
        List of rule names that can be specially identified
        
    Example:
        For function_definition: seq(choice('async', BLANK), 'def', $.identifier, ...)
        - Mandatory prefixes: {'def'}
        - If 'def' only appears in this rule, it can be specially identified
    """
    # First pass: Extract mandatory prefixes for each rule
    rule_mandatory_prefixes = {}
    for rule_name, rule_node in syntax_rules.items():
        mandatory = extract_mandatory_prefix_strings(rule_node)
        if mandatory:  # Only record rules with mandatory prefixes
            rule_mandatory_prefixes[rule_name] = mandatory
    
    # Second pass: Count global occurrences of each string
    string_to_rules = {}
    for rule_name, rule_node in syntax_rules.items():
        all_strings = _collect_all_strings(rule_node)
        for s in all_strings:
            string_to_rules.setdefault(s, set()).add(rule_name)
    
    # Third pass: Find rules with globally unique mandatory prefix strings
    result = []
    for rule_name, mandatory_strs in rule_mandatory_prefixes.items():
        # Check if at least one mandatory prefix string is globally unique
        has_unique = False
        for s in mandatory_strs:
            if len(string_to_rules.get(s, set())) == 1:
                has_unique = True
                break
        
        if has_unique:
            result.append(rule_name)
    
    return result


def find_unique_prefix_rules_with_details(syntax_rules: Dict[str, RuleNode]) -> Dict[str, Dict[str, any]]:
    """
    Find syntax rules with unique prefixes and return detailed information.
    
    Args:
        syntax_rules: Syntax rule dictionary {rule_name: RuleNode}
    
    Returns:
        Detail dictionary:
        {
            rule_name: {
                'mandatory_prefixes': Set[str],  # All mandatory prefixes
                'unique_strings': Set[str],      # Globally unique mandatory prefixes
                'possible_prefixes': Set[str]    # All possible prefixes
            }
        }
    """
    # First pass: Extract prefix information
    rule_info = {}
    for rule_name, rule_node in syntax_rules.items():
        mandatory = extract_mandatory_prefix_strings(rule_node)
        possible = extract_prefix_strings(rule_node)
        if mandatory:
            rule_info[rule_name] = {
                'mandatory_prefixes': mandatory,
                'possible_prefixes': possible,
                'unique_strings': set()
            }
    
    # Second pass: Count global occurrences
    string_to_rules = {}
    for rule_name, rule_node in syntax_rules.items():
        all_strings = _collect_all_strings(rule_node)
        for s in all_strings:
            string_to_rules.setdefault(s, set()).add(rule_name)
    
    # Third pass: Mark unique strings
    result = {}
    for rule_name, info in rule_info.items():
        unique_strs = set()
        for s in info['mandatory_prefixes']:
            if len(string_to_rules.get(s, set())) == 1:
                unique_strs.add(s)
        
        if unique_strs:
            result[rule_name] = {
                'mandatory_prefixes': info['mandatory_prefixes'],
                'unique_strings': unique_strs,
                'possible_prefixes': info['possible_prefixes']
            }
    
    return result


def _navigate_to_parent(node: RuleNode, path: List[Tuple], syntax_rules: Dict[str, RuleNode]) -> Tuple:
    """
    Navigate to parent node of target based on path.
    
    Args:
        node: Starting node
        path: Path list, e.g., [('SEQ', 4), ('FIELD', 0), ('SYMBOL', 'parameters'), ('SEQ', 2)]
        syntax_rules: Syntax rule dictionary
    
    Returns:
        (parent_node, step_type, step_value): 
            - parent_node: Parent node of target
            - step_type: Type of last step ('SEQ', 'FIELD', 'CHOICE', etc.)
            - step_value: Value of last step (index or name)
        If path is empty, returns (None, None, None)
    """
    if not path:
        return (None, None, None)
    
    current = node
    
    # Traverse to second-to-last step
    for step_type, step_value in path[:-1]:
        if step_type == 'SEQ':
            if isinstance(current, SeqNode):
                current = current.members[step_value]
            else:
                raise ValueError(f"Expected SeqNode but got {type(current)}")
        
        elif step_type == 'CHOICE':
            if isinstance(current, ChoiceNode):
                current = current.members[step_value]
            else:
                raise ValueError(f"Expected ChoiceNode but got {type(current)}")
        
        elif step_type == 'FIELD':
            if isinstance(current, FieldNode):
                current = current.content
            else:
                raise ValueError(f"Expected FieldNode but got {type(current)}")
        
        elif step_type == 'SYMBOL':
            # Enter symbol definition
            if step_value in syntax_rules:
                current = syntax_rules[step_value]
            else:
                raise ValueError(f"Symbol '{step_value}' not found in syntax_rules")
        
        elif step_type in ('PREC', 'PREC_LEFT', 'PREC_RIGHT', 'PREC_DYNAMIC'):
            if isinstance(current, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
                current = current.content
            else:
                raise ValueError(f"Expected Prec node but got {type(current)}")
        
        elif step_type == 'ALIAS':
            if isinstance(current, AliasNode):
                current = current.content
            else:
                raise ValueError(f"Expected AliasNode but got {type(current)}")
        
        elif step_type in ('TOKEN', 'IMMEDIATE_TOKEN'):
            if isinstance(current, (TokenNode, ImmediateTokenNode)):
                current = current.content
            else:
                raise ValueError(f"Expected Token node but got {type(current)}")
        
        elif step_type == 'REPEAT':
            if isinstance(current, RepeatNode):
                current = current.content
            else:
                raise ValueError(f"Expected RepeatNode but got {type(current)}")
        
        elif step_type == 'REPEAT1':
            if isinstance(current, Repeat1Node):
                current = current.content
            else:
                raise ValueError(f"Expected Repeat1Node but got {type(current)}")
        
        else:
            raise ValueError(f"Unknown step type: {step_type}")
    
    # Return parent node and last step info
    last_step = path[-1]
    return (current, last_step[0], last_step[1])


def delete_terminal_at_path(
    syntax_rules: Dict[str, RuleNode], 
    rule_name: str, 
    path: List[Tuple]
) -> Dict[str, RuleNode]:
    """
    Delete terminal at specified path position.
    
    Args:
        syntax_rules: Syntax rule dictionary
        rule_name: Rule name
        path: Path from find_unique_symbol_after_terminal's unique_symbol_path
    
    Returns:
        Modified syntax_rules (deep copy, original not modified)
    
    Example:
        >>> from stag.analysis.unique_symbol_finder import find_unique_symbol_after_terminal
        >>> result = find_unique_symbol_after_terminal(...)
        >>> new_rules = delete_terminal_at_path(
        ...     syntax_rules, 
        ...     'function_definition',
        ...     result['unique_symbol_path']
        ... )
    """
    # Deep copy to avoid modifying original
    new_rules = deepcopy(syntax_rules)
    
    if rule_name not in new_rules:
        raise ValueError(f"Rule '{rule_name}' not found in syntax_rules")
    
    # Navigate to parent node
    parent, step_type, step_value = _navigate_to_parent(new_rules[rule_name], path, new_rules)
    
    if parent is None:
        raise ValueError("Cannot delete root node")
    
    # Execute deletion based on parent node type
    if step_type == 'SEQ':
        if isinstance(parent, SeqNode):
            if 0 <= step_value < len(parent.members):
                parent.members.pop(step_value)
            else:
                raise ValueError(f"Index {step_value} out of range for SEQ node")
        else:
            raise ValueError(f"Expected SeqNode but got {type(parent)}")
    
    elif step_type == 'CHOICE':
        if isinstance(parent, ChoiceNode):
            if 0 <= step_value < len(parent.members):
                parent.members.pop(step_value)
            else:
                raise ValueError(f"Index {step_value} out of range for CHOICE node")
        else:
            raise ValueError(f"Expected ChoiceNode but got {type(parent)}")
    
    else:
        raise ValueError(f"Cannot delete from node type: {step_type}")
    
    return new_rules


def replace_terminal_at_path(
    syntax_rules: Dict[str, RuleNode], 
    rule_name: str, 
    path: List[Tuple],
    new_terminal: Tuple
) -> Dict[str, RuleNode]:
    """
    Replace terminal at specified path position with another terminal.
    
    Args:
        syntax_rules: Syntax rule dictionary
        rule_name: Rule name
        path: Path from find_unique_symbol_after_terminal's unique_symbol_path
        new_terminal: New terminal, format ('STRING', value) or ('PATTERN', value)
    
    Returns:
        Modified syntax_rules (deep copy, original not modified)
    
    Example:
        >>> from stag.analysis.unique_symbol_finder import find_unique_symbol_after_terminal
        >>> result = find_unique_symbol_after_terminal(...)
        >>> new_rules = replace_terminal_at_path(
        ...     syntax_rules,
        ...     'function_definition',
        ...     result['unique_symbol_path'],
        ...     ('STRING', ';')  # Replace ) with ;
        ... )
    """
    # Deep copy to avoid modifying original
    new_rules = deepcopy(syntax_rules)
    
    if rule_name not in new_rules:
        raise ValueError(f"Rule '{rule_name}' not found in syntax_rules")
    
    # Create new terminal node
    if new_terminal[0] == 'STRING':
        new_node = StringNode(value=new_terminal[1])
    elif new_terminal[0] == 'PATTERN':
        new_node = PatternNode(value=new_terminal[1])
    elif new_terminal[0] == 'SYMBOL':
        new_node = SymbolNode(name=new_terminal[1])
    else:
        raise ValueError(f"Unsupported terminal type: {new_terminal[0]}")
    
    # Navigate to parent node
    parent, step_type, step_value = _navigate_to_parent(new_rules[rule_name], path, new_rules)
    
    if parent is None:
        # If path is empty, replace entire rule
        new_rules[rule_name] = new_node
        return new_rules
    
    # Execute replacement based on parent node type
    if step_type == 'SEQ':
        if isinstance(parent, SeqNode):
            if 0 <= step_value < len(parent.members):
                parent.members[step_value] = new_node
            else:
                raise ValueError(f"Index {step_value} out of range for SEQ node")
        else:
            raise ValueError(f"Expected SeqNode but got {type(parent)}")
    
    elif step_type == 'CHOICE':
        if isinstance(parent, ChoiceNode):
            if 0 <= step_value < len(parent.members):
                parent.members[step_value] = new_node
            else:
                raise ValueError(f"Index {step_value} out of range for CHOICE node")
        else:
            raise ValueError(f"Expected ChoiceNode but got {type(parent)}")
    
    elif step_type == 'FIELD':
        if isinstance(parent, FieldNode):
            parent.content = new_node
        else:
            raise ValueError(f"Expected FieldNode but got {type(parent)}")
    
    elif step_type in ('PREC', 'PREC_LEFT', 'PREC_RIGHT', 'PREC_DYNAMIC'):
        if isinstance(parent, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
            parent.content = new_node
        else:
            raise ValueError(f"Expected Prec node but got {type(parent)}")
    
    elif step_type == 'ALIAS':
        if isinstance(parent, AliasNode):
            parent.content = new_node
        else:
            raise ValueError(f"Expected AliasNode but got {type(parent)}")
    
    elif step_type in ('TOKEN', 'IMMEDIATE_TOKEN'):
        if isinstance(parent, (TokenNode, ImmediateTokenNode)):
            parent.content = new_node
        else:
            raise ValueError(f"Expected Token node but got {type(parent)}")
    
    elif step_type == 'REPEAT':
        if isinstance(parent, RepeatNode):
            parent.content = new_node
        else:
            raise ValueError(f"Expected RepeatNode but got {type(parent)}")
    
    elif step_type == 'REPEAT1':
        if isinstance(parent, Repeat1Node):
            parent.content = new_node
        else:
            raise ValueError(f"Expected Repeat1Node but got {type(parent)}")
    
    else:
        raise ValueError(f"Cannot replace in node type: {step_type}")
    
    return new_rules


def _is_angle_bracket_string(s: str) -> bool:
    """
    Check if a string is wrapped with angle brackets or square-pipe brackets.
    
    Supports both styles:
    - <keyword>  (Python style)
    - [|keyword|]  (Java style)
    """
    return ((s.startswith('<') and s.endswith('>')) or 
            (s.startswith('[|') and s.endswith('|]')))


def _extract_mandatory_string_sequences_with_path(
    node: RuleNode, 
    current_path: List[Tuple[str, int]] = None
) -> List[Dict]:
    """
    Extract mandatory string sequences with their paths.
    
    Args:
        node: Rule node
        current_path: Current path in the rule tree
        
    Returns:
        List of dicts with 'strings' and 'paths' keys
    """
    if current_path is None:
        current_path = []
    
    results = []
    
    if isinstance(node, StringNode):
        return [{'strings': [node.value], 'paths': [current_path[:]]}]
    
    if isinstance(node, (SymbolNode, TokenNode, ImmediateTokenNode, PatternNode, BlankNode)):
        return []
    
    if isinstance(node, SeqNode):
        current_strings = []
        current_paths = []
        
        for i, member in enumerate(node.members):
            member_results = _extract_mandatory_string_sequences_with_path(
                member, current_path + [('SEQ', i)])
            
            if isinstance(member, StringNode):
                current_strings.append(member.value)
                current_paths.append(current_path + [('SEQ', i)])
            elif member_results:
                # If we have accumulated strings, save them
                if current_strings:
                    results.append({'strings': current_strings[:], 
                                   'paths': current_paths[:]})
                    current_strings = []
                    current_paths = []
                # Add the member results
                results.extend(member_results)
            else:
                # Non-string, non-sequence element breaks the chain
                if current_strings:
                    results.append({'strings': current_strings[:], 
                                   'paths': current_paths[:]})
                    current_strings = []
                    current_paths = []
        
        # Don't forget any remaining strings
        if current_strings:
            results.append({'strings': current_strings, 'paths': current_paths})
        
        return results
    
    if isinstance(node, ChoiceNode):
        # For CHOICE, we only return sequences that appear in ALL branches
        # This is complex, so we simplify by not tracking through CHOICE
        return []
    
    if isinstance(node, (RepeatNode, Repeat1Node)):
        # REPEAT can be 0 or more, so nothing is mandatory
        return []
    
    if isinstance(node, FieldNode):
        return _extract_mandatory_string_sequences_with_path(
            node.content, current_path + [('FIELD', 0)])
    
    if isinstance(node, AliasNode):
        return _extract_mandatory_string_sequences_with_path(
            node.content, current_path + [('ALIAS', 0)])
    
    if isinstance(node, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
        return _extract_mandatory_string_sequences_with_path(
            node.content, current_path + [(node.type, 0)])
    
    return []


def find_rules_with_consecutive_angle_bracket_strings(
    syntax_rules: Dict[str, RuleNode]
) -> Dict[str, Dict]:
    """
    Find rules that have consecutive angle-bracket or bracket-pipe wrapped strings.
    
    These can be merged into a single string for token efficiency.
    
    Args:
        syntax_rules: Dictionary of syntax rules
        
    Returns:
        Dictionary mapping rule names to info about consecutive wrapped strings:
        {
            'rule_name': {
                'consecutive_strings': ['<a>', '<b>'],
                'paths': [[('SEQ', 0)], [('SEQ', 1)]]
            }
        }
    """
    results = {}
    
    for rule_name, rule_node in syntax_rules.items():
        sequences = _extract_mandatory_string_sequences_with_path(rule_node)
        
        for seq_info in sequences:
            strings = seq_info['strings']
            paths = seq_info['paths']
            
            # Find consecutive wrapped strings
            consecutive_start = None
            consecutive_strings = []
            consecutive_paths = []
            
            for i, s in enumerate(strings):
                if _is_angle_bracket_string(s):
                    if consecutive_start is None:
                        consecutive_start = i
                    consecutive_strings.append(s)
                    consecutive_paths.append(paths[i])
                else:
                    # Check if we found a sequence of 2+ consecutive
                    if len(consecutive_strings) >= 2:
                        results[rule_name] = {
                            'consecutive_strings': consecutive_strings,
                            'paths': consecutive_paths
                        }
                        break
                    consecutive_start = None
                    consecutive_strings = []
                    consecutive_paths = []
            
            # Check at the end too
            if len(consecutive_strings) >= 2 and rule_name not in results:
                results[rule_name] = {
                    'consecutive_strings': consecutive_strings,
                    'paths': consecutive_paths
                }
    
    return results


def merge_consecutive_angle_bracket_strings(
    syntax_rules: Dict[str, RuleNode],
    rule_name: str,
    info: Dict
) -> Dict[str, RuleNode]:
    """
    Merge consecutive angle-bracket strings into a single string.
    
    Args:
        syntax_rules: Dictionary of syntax rules
        rule_name: Name of the rule to modify
        info: Info dict from find_rules_with_consecutive_angle_bracket_strings
              containing 'consecutive_strings' and 'paths'
              
    Returns:
        Modified syntax rules
    """
    new_rules = deepcopy(syntax_rules)
    
    if rule_name not in new_rules:
        return new_rules
    
    strings = info['consecutive_strings']
    paths = info['paths']
    
    if not strings or len(strings) < 2:
        return new_rules
    
    # Determine delimiter style
    first_str = strings[0]
    if first_str.startswith('[|'):
        # Java style: [|a|][|b|] -> [|ab|]
        merged = '[|' + ''.join(s[2:-2] for s in strings) + '|]'
    else:
        # Python style: <a><b> -> <ab>
        merged = '<' + ''.join(s[1:-1] for s in strings) + '>'
    
    # Navigate to first string and replace it with merged
    # Then delete the subsequent strings
    
    # First, replace the first string with the merged one
    first_path = paths[0]
    new_rules = replace_terminal_at_path(new_rules, rule_name, first_path, ('STRING', merged))
    
    # Then delete the rest (in reverse order to maintain path validity)
    for path in reversed(paths[1:]):
        new_rules = delete_terminal_at_path(new_rules, rule_name, path)
    
    return new_rules
