#!/usr/bin/env python3
"""
TAG Grammar Transformer

A unified, language-agnostic grammar transformation pipeline.
Language-specific behavior is driven by configuration, not subclassing.

Usage:
    transformer = GrammarTransformer("grammar.json", language="python")
    transformer.transform()
    transformer.save("newgrammar.json", "exchange.json")
"""

from copy import deepcopy
from typing import Dict, Set, List, Tuple, Optional, Any
from dataclasses import dataclass, field
from tqdm import tqdm

from ..grammar.types import (
    Grammar, RuleNode, SymbolNode, StringNode, BlankNode, PatternNode,
    SeqNode, ChoiceNode, RepeatNode, Repeat1Node, FieldNode, AliasNode,
    PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode, TokenNode,
    ImmediateTokenNode, load_grammar_from_file, save_grammar_to_file,
    analyze_grammar, replace_terminal_in_node, get_node_at_path
)


# ============================================================================
# Change tracking classes
# ============================================================================

@dataclass
class GlobalSymbolChange:
    """Record of a global symbol replacement."""
    from_symbol: Tuple[str, str]
    to_symbol: Tuple[str, str]
    description: str = ""
    sequence_id: int = 0


@dataclass
class RuleSymbolChange:
    """Record of a rule-specific symbol replacement."""
    rule_name: str
    from_symbol: Tuple[str, str]
    to_symbol: Tuple[str, str]
    description: str = ""
    sequence_id: int = 0


@dataclass
class SpecificRuleChange:
    """Record of a path-specific change within a rule."""
    rule_name: str
    path: List[Tuple[str, int]]
    operation: str  # 'replace', 'delete', 'add'
    from_symbol: Optional[Tuple[str, str]] = None
    to_symbol: Optional[Tuple[str, str]] = None
    description: str = ""
    sequence_id: int = 0


@dataclass
class GrammarChangeLog:
    """Tracks all changes made during grammar transformation."""
    global_changes: List[GlobalSymbolChange] = field(default_factory=list)
    rule_changes: List[RuleSymbolChange] = field(default_factory=list)
    specific_changes: List[SpecificRuleChange] = field(default_factory=list)
    _next_sequence_id: int = 0
    
    def add_global_change(self, from_symbol, to_symbol, description=""):
        change = GlobalSymbolChange(
            from_symbol=from_symbol, to_symbol=to_symbol,
            description=description, sequence_id=self._next_sequence_id
        )
        self._next_sequence_id += 1
        self.global_changes.append(change)
    
    def add_rule_change(self, rule_name, from_symbol, to_symbol, description=""):
        change = RuleSymbolChange(
            rule_name=rule_name, from_symbol=from_symbol, to_symbol=to_symbol,
            description=description, sequence_id=self._next_sequence_id
        )
        self._next_sequence_id += 1
        self.rule_changes.append(change)
    
    def add_specific_change(self, rule_name, path, operation,
                          from_symbol=None, to_symbol=None, description=""):
        if operation not in ('replace', 'delete', 'add', 'modify'):
            raise ValueError(f"Invalid operation: {operation}")
        change = SpecificRuleChange(
            rule_name=rule_name, path=path, operation=operation,
            from_symbol=from_symbol, to_symbol=to_symbol,
            description=description, sequence_id=self._next_sequence_id
        )
        self._next_sequence_id += 1
        self.specific_changes.append(change)
    
    def optimize_and_export(self, original_grammar, output_path):
        """Export optimized exchange configuration."""
        import json
        
        analysis = analyze_grammar(original_grammar)
        terminals = analysis['terminals']
        lexical_rules_set = set(analysis['lexical_rules'])
        
        all_changes = []
        all_changes.extend(self.global_changes)
        all_changes.extend(self.rule_changes)
        all_changes.extend(self.specific_changes)
        all_changes.sort(key=lambda c: c.sequence_id)
        
        affected_rules = set()
        for change in self.rule_changes:
            affected_rules.add(change.rule_name)
        for change in self.specific_changes:
            actual_rule = self._get_actual_rule_from_path(change.rule_name, change.path)
            affected_rules.add(actual_rule)
        
        optimized_log = GrammarChangeLog()
        optimized_log.global_changes = list(self.global_changes)
        
        for rule_name in affected_rules:
            if rule_name not in original_grammar.rules:
                continue
            if rule_name in lexical_rules_set:
                continue
            
            original_rule = original_grammar.rules[rule_name]
            rule_specific_changes = []
            for c in all_changes:
                if isinstance(c, RuleSymbolChange) and c.rule_name == rule_name:
                    rule_specific_changes.append(c)
                elif isinstance(c, SpecificRuleChange):
                    actual_rule = self._get_actual_rule_from_path(c.rule_name, c.path)
                    if actual_rule == rule_name:
                        actual_path = self._get_actual_path_in_rule(c.rule_name, c.path, original_grammar.rules)
                        adapted_change = SpecificRuleChange(
                            rule_name=actual_rule, path=actual_path,
                            operation=c.operation, from_symbol=c.from_symbol,
                            to_symbol=c.to_symbol, description=c.description,
                            sequence_id=c.sequence_id
                        )
                        rule_specific_changes.append(adapted_change)
                elif isinstance(c, GlobalSymbolChange):
                    rule_specific_changes.append(c)
            
            consolidated = _consolidate_rule_changes(
                original_rule, rule_name, rule_specific_changes, terminals
            )
            optimized_log.specific_changes.extend(consolidated)
        
        specific_changes_by_rule = {}
        for change in optimized_log.specific_changes:
            if change.rule_name not in specific_changes_by_rule:
                specific_changes_by_rule[change.rule_name] = []
            specific_changes_by_rule[change.rule_name].append(change)
        
        data = {
            'global_changes': [
                {
                    'from_symbol': list(c.from_symbol),
                    'to_symbol': list(c.to_symbol),
                    'description': c.description,
                    'sequence_id': c.sequence_id
                }
                for c in optimized_log.global_changes
            ],
            'rule_changes': [],
            'specific_changes_by_rule': {
                rule_name: [
                    {
                        'path': [list(p) for p in c.path],
                        'operation': c.operation,
                        'from_symbol': list(c.from_symbol) if c.from_symbol else None,
                        'to_symbol': list(c.to_symbol) if c.to_symbol else None,
                        'description': c.description,
                        'sequence_id': c.sequence_id
                    }
                    for c in changes
                ]
                for rule_name, changes in sorted(specific_changes_by_rule.items())
            }
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def _get_actual_rule_from_path(self, rule_name, path):
        symbol_index = -1
        for i, (step_type, step_value) in enumerate(path):
            if step_type == 'SYMBOL':
                symbol_index = i
        if symbol_index >= 0:
            return path[symbol_index][1]
        return rule_name
    
    def _get_actual_path_in_rule(self, original_rule_name, original_path, all_rules):
        symbol_index = -1
        for i, (step_type, step_value) in enumerate(original_path):
            if step_type == 'SYMBOL':
                symbol_index = i
        if symbol_index >= 0:
            return original_path[symbol_index + 1:]
        return original_path


# ============================================================================
# Node / path manipulation helpers
# ============================================================================

def _create_node_from_terminal(terminal):
    """Create a RuleNode from a terminal tuple."""
    if terminal[0] == 'SYMBOL':
        return SymbolNode(name=terminal[1])
    elif terminal[0] == 'STRING':
        return StringNode(value=terminal[1])
    elif terminal[0] == 'PATTERN':
        return PatternNode(value=terminal[1])
    else:
        raise ValueError(f"Invalid terminal type: {terminal[0]}")


def find_all_paths_for_symbol(rule_node, target_symbol, current_path=None):
    """Find all paths to a target symbol in a rule node tree."""
    if current_path is None:
        current_path = []
    
    paths = []
    
    if isinstance(rule_node, StringNode):
        if target_symbol[0] == 'STRING' and rule_node.value == target_symbol[1]:
            paths.append(current_path[:])
    elif isinstance(rule_node, SymbolNode):
        if target_symbol[0] == 'SYMBOL' and rule_node.name == target_symbol[1]:
            paths.append(current_path[:])
    elif isinstance(rule_node, PatternNode):
        if target_symbol[0] == 'PATTERN' and rule_node.value == target_symbol[1]:
            paths.append(current_path[:])
    elif isinstance(rule_node, SeqNode):
        for i, member in enumerate(rule_node.members):
            paths.extend(find_all_paths_for_symbol(member, target_symbol, current_path + [('SEQ', i)]))
    elif isinstance(rule_node, ChoiceNode):
        for i, member in enumerate(rule_node.members):
            paths.extend(find_all_paths_for_symbol(member, target_symbol, current_path + [('CHOICE', i)]))
    elif isinstance(rule_node, (RepeatNode, Repeat1Node)):
        node_type = 'REPEAT' if isinstance(rule_node, RepeatNode) else 'REPEAT1'
        paths.extend(find_all_paths_for_symbol(rule_node.content, target_symbol, current_path + [(node_type, 0)]))
    elif isinstance(rule_node, FieldNode):
        paths.extend(find_all_paths_for_symbol(rule_node.content, target_symbol, current_path + [('FIELD', 0)]))
    elif isinstance(rule_node, AliasNode):
        paths.extend(find_all_paths_for_symbol(rule_node.content, target_symbol, current_path + [('ALIAS', 0)]))
    elif isinstance(rule_node, (PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode)):
        paths.extend(find_all_paths_for_symbol(rule_node.content, target_symbol, current_path + [(rule_node.type, 0)]))
    elif isinstance(rule_node, (TokenNode, ImmediateTokenNode)):
        paths.extend(find_all_paths_for_symbol(rule_node.content, target_symbol, current_path + [(rule_node.type, 0)]))
    
    return paths


def set_node_at_path(rule_node, path, new_node):
    """Set a node at the given path."""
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


def delete_node_at_path(rule_node, path):
    """Delete a node at the given path."""
    if not path:
        raise ValueError("Cannot delete root node")
    
    rule_node = deepcopy(rule_node)
    current = rule_node
    for step_type, step_value in path[:-1]:
        if step_type == 'SEQ':
            current = current.members[step_value]
        elif step_type == 'CHOICE':
            current = current.members[step_value]
        elif step_type in ('REPEAT', 'REPEAT1', 'FIELD', 'ALIAS', 'PREC', 'PREC_DYNAMIC',
                          'PREC_LEFT', 'PREC_RIGHT', 'TOKEN', 'IMMEDIATE_TOKEN'):
            current = current.content
    
    last_type, last_value = path[-1]
    if last_type == 'SEQ':
        if isinstance(current, SeqNode):
            current.members.pop(last_value)
    elif last_type == 'CHOICE':
        if isinstance(current, ChoiceNode):
            current.members.pop(last_value)
    else:
        raise ValueError(f"Cannot delete from {last_type} node")
    
    return rule_node


def _consolidate_rule_changes(original_rule, rule_name, all_changes, terminals):
    """Consolidate changes for a single rule by replaying on original."""
    path_changes = {}
    current_rule = deepcopy(original_rule)
    
    for change in all_changes:
        if isinstance(change, GlobalSymbolChange):
            paths = find_all_paths_for_symbol(current_rule, change.from_symbol)
            for path in paths:
                try:
                    node = get_node_at_path(current_rule, path)
                    if isinstance(node, StringNode) and change.from_symbol == ('STRING', node.value):
                        new_node = _create_node_from_terminal(change.to_symbol)
                        current_rule = set_node_at_path(current_rule, path, new_node)
                        path_key = tuple(path)
                        orig_node = get_node_at_path(original_rule, path)
                        orig_symbol = _node_to_symbol(orig_node)
                        path_changes[path_key] = ('replace', orig_symbol, change.to_symbol)
                    elif isinstance(node, SymbolNode) and change.from_symbol == ('SYMBOL', node.name):
                        new_node = _create_node_from_terminal(change.to_symbol)
                        current_rule = set_node_at_path(current_rule, path, new_node)
                        path_key = tuple(path)
                        orig_node = get_node_at_path(original_rule, path)
                        orig_symbol = _node_to_symbol(orig_node)
                        path_changes[path_key] = ('replace', orig_symbol, change.to_symbol)
                except:
                    pass
        
        elif isinstance(change, RuleSymbolChange):
            paths = find_all_paths_for_symbol(current_rule, change.from_symbol)
            for path in paths:
                try:
                    node = get_node_at_path(current_rule, path)
                    if isinstance(node, StringNode) and change.from_symbol == ('STRING', node.value):
                        new_node = _create_node_from_terminal(change.to_symbol)
                        current_rule = set_node_at_path(current_rule, path, new_node)
                        path_key = tuple(path)
                        orig_node = get_node_at_path(original_rule, path)
                        orig_symbol = _node_to_symbol(orig_node)
                        path_changes[path_key] = ('replace', orig_symbol, change.to_symbol)
                    elif isinstance(node, SymbolNode) and change.from_symbol == ('SYMBOL', node.name):
                        new_node = _create_node_from_terminal(change.to_symbol)
                        current_rule = set_node_at_path(current_rule, path, new_node)
                        path_key = tuple(path)
                        orig_node = get_node_at_path(original_rule, path)
                        orig_symbol = _node_to_symbol(orig_node)
                        path_changes[path_key] = ('replace', orig_symbol, change.to_symbol)
                except:
                    pass
        
        elif isinstance(change, SpecificRuleChange):
            path = change.path
            try:
                if change.operation == 'delete':
                    orig_node = get_node_at_path(original_rule, path)
                    from_symbol = _node_to_symbol(orig_node)
                    current_rule = delete_node_at_path(current_rule, path)
                    path_changes[tuple(path)] = ('delete', from_symbol, None)
                elif change.operation == 'replace':
                    orig_node = get_node_at_path(original_rule, path)
                    from_symbol = _node_to_symbol(orig_node)
                    new_node = _create_node_from_terminal(change.to_symbol)
                    current_rule = set_node_at_path(current_rule, path, new_node)
                    path_changes[tuple(path)] = ('replace', from_symbol, change.to_symbol)
            except:
                pass
    
    result = []
    for path_key, (operation, from_sym, to_sym) in path_changes.items():
        result.append(SpecificRuleChange(
            rule_name=rule_name, path=list(path_key),
            operation=operation, from_symbol=from_sym,
            to_symbol=to_sym, description="", sequence_id=0
        ))
    return result


def _node_to_symbol(node):
    """Convert a node to a symbol tuple."""
    if isinstance(node, StringNode):
        return ('STRING', node.value)
    elif isinstance(node, SymbolNode):
        return ('SYMBOL', node.name)
    elif isinstance(node, PatternNode):
        return ('PATTERN', node.value)
    return None


# ============================================================================
# Grammar manipulation functions
# ============================================================================

def replace_terminal_in_syntax_rules(syntax_rules, terminal_from, terminal_to):
    """Replace a terminal globally in all syntax rules."""
    new_rules = {}
    for rule_name, rule_node in syntax_rules.items():
        new_rules[rule_name] = replace_terminal_in_node(rule_node, terminal_from, terminal_to)
    return new_rules


def _navigate_to_parent(node, path, syntax_rules):
    """Navigate to the parent node at the given path."""
    if not path:
        return None, None, None
    
    current = node
    for i, (step_type, step_value) in enumerate(path[:-1]):
        if step_type == 'SYMBOL':
            if step_value in syntax_rules:
                current = syntax_rules[step_value]
            else:
                raise ValueError(f"Rule '{step_value}' not found")
        elif step_type == 'SEQ':
            current = current.members[step_value]
        elif step_type == 'CHOICE':
            current = current.members[step_value]
        elif step_type == 'FIELD':
            current = current.content
        elif step_type in ('PREC', 'PREC_LEFT', 'PREC_RIGHT', 'PREC_DYNAMIC'):
            current = current.content
        elif step_type in ('REPEAT', 'REPEAT1'):
            current = current.content
        elif step_type == 'ALIAS':
            current = current.content
        elif step_type in ('TOKEN', 'IMMEDIATE_TOKEN'):
            current = current.content
    
    final_step = path[-1]
    return current, final_step[0], final_step[1]


def delete_terminal_at_path(syntax_rules, rule_name, path):
    """Delete a terminal at the specified path."""
    new_rules = deepcopy(syntax_rules)
    if rule_name not in new_rules:
        raise ValueError(f"Rule '{rule_name}' not found")
    
    parent, step_type, step_value = _navigate_to_parent(new_rules[rule_name], path, new_rules)
    if parent is None:
        raise ValueError("Cannot delete root node")
    
    if step_type == 'SEQ':
        if isinstance(parent, SeqNode):
            parent.members.pop(step_value)
    elif step_type == 'CHOICE':
        if isinstance(parent, ChoiceNode):
            parent.members.pop(step_value)
    else:
        raise ValueError(f"Cannot delete from node type: {step_type}")
    
    return new_rules


def replace_terminal_at_path(syntax_rules, rule_name, path, new_terminal):
    """Replace a terminal at the specified path with a new terminal."""
    new_rules = deepcopy(syntax_rules)
    if rule_name not in new_rules:
        raise ValueError(f"Rule '{rule_name}' not found")
    
    new_node = _create_node_from_terminal(new_terminal)
    parent, step_type, step_value = _navigate_to_parent(new_rules[rule_name], path, new_rules)
    
    if parent is None:
        new_rules[rule_name] = new_node
        return new_rules
    
    if step_type == 'SEQ':
        if isinstance(parent, SeqNode):
            parent.members[step_value] = new_node
    elif step_type == 'CHOICE':
        if isinstance(parent, ChoiceNode):
            parent.members[step_value] = new_node
    elif step_type == 'FIELD':
        if isinstance(parent, FieldNode):
            parent.content = new_node
    elif step_type in ('PREC', 'PREC_LEFT', 'PREC_RIGHT', 'PREC_DYNAMIC'):
        parent.content = new_node
    elif step_type == 'ALIAS':
        parent.content = new_node
    elif step_type in ('TOKEN', 'IMMEDIATE_TOKEN'):
        parent.content = new_node
    elif step_type in ('REPEAT', 'REPEAT1'):
        parent.content = new_node
    else:
        raise ValueError(f"Cannot replace in node type: {step_type}")
    
    return new_rules


def add_terminal_in_node(node, terminal, path, insert_position=0):
    """
    Add a terminal node at the specified position.
    
    If the target is a SeqNode/ChoiceNode, insert at insert_position.
    Otherwise, create a SeqNode wrapper around the target.
    """
    terminal_node = _create_node_from_terminal(terminal)
    
    if not path:
        target = node
    else:
        target = get_node_at_path(node, path)
    
    if isinstance(target, (SeqNode, ChoiceNode)):
        if insert_position < 0 or insert_position > len(target.members):
            raise ValueError(f"Position {insert_position} out of range [0, {len(target.members)}]")
        node = deepcopy(node)
        if not path:
            target = node
        else:
            target = get_node_at_path(node, path)
        target.members.insert(insert_position, terminal_node)
        return node
    else:
        if insert_position == 0:
            new_seq = SeqNode(members=[terminal_node, deepcopy(target)])
        elif insert_position == 1:
            new_seq = SeqNode(members=[deepcopy(target), terminal_node])
        else:
            raise ValueError(f"For non-Seq/Choice nodes, position must be 0 or 1, got {insert_position}")
        
        if not path:
            return new_seq
        return set_node_at_path(node, path, new_seq)


def inline_rule(parent_node, child_rule_name, child_rule_node):
    """
    Inline a rule reference with its content.
    Handles FieldNode removal and SeqNode flattening.
    """
    if isinstance(parent_node, SymbolNode):
        if parent_node.name == child_rule_name:
            return deepcopy(child_rule_node)
        return deepcopy(parent_node)
    
    elif isinstance(parent_node, (StringNode, PatternNode, BlankNode)):
        return deepcopy(parent_node)
    
    elif isinstance(parent_node, (RepeatNode, Repeat1Node)):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        if isinstance(parent_node, RepeatNode):
            return RepeatNode(content=new_content)
        else:
            return Repeat1Node(content=new_content)
    
    elif isinstance(parent_node, ChoiceNode):
        new_members = [inline_rule(m, child_rule_name, child_rule_node) for m in parent_node.members]
        return ChoiceNode(members=new_members)
    
    elif isinstance(parent_node, SeqNode):
        new_members = []
        for member in parent_node.members:
            if isinstance(member, SymbolNode) and member.name == child_rule_name:
                if isinstance(child_rule_node, SeqNode):
                    new_members.extend([deepcopy(m) for m in child_rule_node.members])
                else:
                    new_members.append(deepcopy(child_rule_node))
            elif isinstance(member, FieldNode) and isinstance(member.content, SymbolNode):
                if member.content.name == child_rule_name:
                    if isinstance(child_rule_node, SeqNode):
                        new_members.extend([deepcopy(m) for m in child_rule_node.members])
                    else:
                        new_members.append(deepcopy(child_rule_node))
                else:
                    new_members.append(inline_rule(member, child_rule_name, child_rule_node))
            else:
                new_members.append(inline_rule(member, child_rule_name, child_rule_node))
        return SeqNode(members=new_members)
    
    elif isinstance(parent_node, FieldNode):
        if isinstance(parent_node.content, SymbolNode) and parent_node.content.name == child_rule_name:
            return deepcopy(child_rule_node)
        else:
            new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
            return FieldNode(name=parent_node.name, content=new_content)
    
    elif isinstance(parent_node, AliasNode):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        return AliasNode(content=new_content, named=parent_node.named, value=parent_node.value)
    
    elif isinstance(parent_node, PrecNode):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        return PrecNode(value=parent_node.value, content=new_content)
    
    elif isinstance(parent_node, PrecDynamicNode):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        return PrecDynamicNode(value=parent_node.value, content=new_content)
    
    elif isinstance(parent_node, PrecLeftNode):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        return PrecLeftNode(value=parent_node.value, content=new_content)
    
    elif isinstance(parent_node, PrecRightNode):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        return PrecRightNode(value=parent_node.value, content=new_content)
    
    elif isinstance(parent_node, TokenNode):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        return TokenNode(content=new_content)
    
    elif isinstance(parent_node, ImmediateTokenNode):
        new_content = inline_rule(parent_node.content, child_rule_name, child_rule_node)
        return ImmediateTokenNode(content=new_content)
    
    else:
        return deepcopy(parent_node)


def _get_concat_conflict(term1, term2, regex_patterns, search_patterns):
    """Check if concatenating two terminals can match a search pattern."""
    from ..analysis.regex_intersection import can_match
    
    if term1[0] == 'STRING':
        pattern1 = term1[1]
        is_regex1 = False
    elif term1[0] == 'SYMBOL':
        pattern1 = regex_patterns.get(term1[1])
        is_regex1 = True
    else:
        return []
    
    if term2[0] == 'STRING':
        pattern2 = term2[1]
        is_regex2 = False
    elif term2[0] == 'SYMBOL':
        pattern2 = regex_patterns.get(term2[1])
        is_regex2 = True
    else:
        return []
    
    if not pattern1 or not pattern2:
        return []
    
    matched = []
    for target_term, target_pattern in search_patterns.items():
        try:
            if can_match(pattern1, pattern2, target_pattern, is_regex1, is_regex2):
                matched.append(target_term)
        except:
            pass
    
    return matched


# ============================================================================
# Language configuration
# ============================================================================

# Each entry defines how a specific language diverges from the generic pipeline.
# The transformer reads these at init time and dispatches accordingly.

_LANGUAGE_CONFIGS = {
    'python': {
        'left_delim': '<',
        'right_delim': '>',
        'grammar_name': None,                    # keep original name
        'use_finite_rules': False,
        'pre_conflict_insertions': [],            # no structural edits before conflict scan
        'type_identifier_spaces': False,          # no adjacency-based space insertion
        'special_replacements': [
            # (match_from, replace_to, log_from, log_to)
            (('STRING', ','),        ('STRING', ' '),          ('STRING', ','),        ('STRING', ' ')),
            (('SYMBOL', '_is_not'),  ('STRING', '<is not>'),   ('SYMBOL', '_is_not'),  ('STRING', '<is not>')),
            (('SYMBOL', '_not_in'),  ('STRING', '<not in>'),   ('SYMBOL', '_not_in'),  ('STRING', '<not in>')),
        ],
        'rule_disambiguations': [
            # (rule_name, from_terminal_value, to_terminal_value)
            ('for_statement',           '<for>',        '<for_stmt>'),
            ('if_statement',            '<if>',         '<if_stmt>'),
            ('else_clause',             '<else>',       '<else_stmt>'),
            ('future_import_statement', '<from>',       '<from_import>'),
            ('import_from_statement',   '<from>',       '<from_import>'),
        ],
        'inline_into': [],                        # no rule inlining
        'simplify_exclude_pattern': None,         # no name-based filter
        'simplify_skip_values': [],               # no extra skip values
        'simplify_skip_delimited': False,         # don't skip LEFT_DELIM-prefixed terminals
    },
    'java': {
        'left_delim': '[|',
        'right_delim': '|]',
        'grammar_name': 'java1',
        'use_finite_rules': True,
        'pre_conflict_insertions': [
            # (rule_name, terminal, path, position)
            ('marker_annotation', ('STRING', ' '), [], 2),
        ],
        'type_identifier_spaces': True,
        'special_replacements': [
            (('STRING', 'non-sealed'),    ('STRING', '[|non-sealed|]'),    ('SYMBOL', 'non-sealed'),    ('STRING', '[|non-sealed|]')),
            (('STRING', 'synchronized'),  ('STRING', '[|synchronized|]'), ('SYMBOL', 'synchronized'),  ('STRING', '[|synchronized|]')),
        ],
        'rule_disambiguations': [
            ('for_statement',           '[|for|]',          '[|for_stmt|]'),
            ('synchronized_statement',  '[|synchronized|]', '[|synchronized_stmt|]'),
            ('instanceof_expression',   ' ',                '[|id|]'),
            ('do_statement',            '[|while|]',        '[|do_while|]'),
        ],
        'inline_into': [
            # (child_rule_name, [parent_rule_names])
            ('parenthesized_expression', [
                'if_statement', 'while_statement', 'switch_expression',
                'do_statement', 'synchronized_statement',
            ]),
        ],
        'simplify_exclude_pattern': 'string',     # skip rules whose name contains this
        'simplify_skip_values': ['{', '}'],        # skip these terminal values
        'simplify_skip_delimited': True,           # also skip [|...|] wrapped terminals
    },
}


# ============================================================================
# Unified Grammar Transformer
# ============================================================================

class GrammarTransformer:
    """
    Language-agnostic grammar transformer.

    All language-specific behavior is driven by ``_LANGUAGE_CONFIGS``.
    The public API is identical regardless of language:

        t = GrammarTransformer("grammar.json", language="java")
        t.transform()
        t.save("out.json", "exchange.json")
    """

    def __init__(self, grammar_path: str, language: str = 'python'):
        cfg = _LANGUAGE_CONFIGS.get(language)
        if cfg is None:
            raise ValueError(f"Unsupported language: {language}. "
                             f"Available: {list(_LANGUAGE_CONFIGS.keys())}")

        self.language = language
        self._cfg = cfg
        self.LEFT_DELIM = cfg['left_delim']
        self.RIGHT_DELIM = cfg['right_delim']

        # Load grammar
        self.grammar_path = grammar_path
        self.grammar = load_grammar_from_file(grammar_path)
        if cfg['grammar_name'] is not None:
            self.grammar.name = cfg['grammar_name']
        self.original_grammar = deepcopy(self.grammar)
        self.log = GrammarChangeLog()
        self._analyze()

        # Finite (keyword) rules – only used by some languages
        self.finite_rules: Dict[str, RuleNode] = {}
        if cfg['use_finite_rules']:
            from ..analysis.check_finite_rule import is_finite_rule
            for rulename, node in self.lexical_rules.items():
                if is_finite_rule(node):
                    self.finite_rules[rulename] = node

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _analyze(self):
        self.external_symbols = set()
        for ext_node in self.grammar.externals:
            if isinstance(ext_node, SymbolNode):
                self.external_symbols.add(ext_node.name)

        analysis = analyze_grammar(self.grammar)
        self.lexical_rules = {r: self.grammar.rules[r] for r in analysis['lexical_rules']}
        self.syntax_rules  = {r: self.grammar.rules[r] for r in analysis['syntax_rules']}
        self.symbol_terminals = analysis['symbol_terminals']
        self.terminals = analysis['terminals']
        self.nonterminals = analysis['nonterminals']

    def _wrap_terminal(self, value: str) -> str:
        return f"{self.LEFT_DELIM}{value}{self.RIGHT_DELIM}"

    # ------------------------------------------------------------------
    # Transformation pipeline
    # ------------------------------------------------------------------

    def transform(self) -> Grammar:
        print(f"=== {self.language.title()} Grammar Transformation ===")

        # ---- 1. Pre-conflict structural insertions ----
        for rule_name, terminal, path, pos in self._cfg['pre_conflict_insertions']:
            if rule_name in self.syntax_rules:
                print(f"\n  Pre-conflict: inserting space in {rule_name}")
                self.syntax_rules[rule_name] = add_terminal_in_node(
                    self.syntax_rules[rule_name], terminal, path, pos)
                log_path = [('SEQ', pos)] if not path else path
                self.log.add_specific_change(rule_name, log_path, 'add', None, terminal)

        # ---- 2. Find conflicting terminal pairs ----
        print("\n  Analyzing terminal conflicts...")
        conflicts, changed_string, symbol_need_spaces = self._find_conflicts()

        # ---- 3. Insert spaces between adjacent symbols (e.g. type + id) ----
        if self._cfg['type_identifier_spaces'] and symbol_need_spaces:
            print("  Adding type-identifier spaces...")
            self._add_type_identifier_spaces(symbol_need_spaces)

        # ---- 4. Wrap conflicting STRING terminals ----
        print(f"  Wrapping {len(changed_string)} conflicting terminals...")
        self._wrap_conflicting_terminals(changed_string)

        # ---- 5. Language-specific special replacements ----
        print("  Applying special replacements...")
        self._apply_special_replacements()

        # ---- 6. Rule-specific disambiguations ----
        print("  Applying rule disambiguations...")
        self._apply_rule_disambiguations()

        # ---- 7. Intermediate save + re-analyze ----
        self.grammar.rules.update(self.syntax_rules)
        if self.finite_rules:
            self.grammar.rules.update(self.finite_rules)
        self._analyze()

        # ---- 8. Inline rules ----
        for child_name, parent_names in self._cfg['inline_into']:
            if child_name in self.syntax_rules:
                print(f"  Inlining {child_name}...")
                child_node = self.syntax_rules[child_name]
                for pname in parent_names:
                    if pname in self.syntax_rules:
                        self.syntax_rules[pname] = inline_rule(
                            self.syntax_rules[pname], child_name, child_node)

        # ---- 9. Merge consecutive bracket strings ----
        print("  Merging consecutive bracket strings...")
        self._merge_consecutive_strings()

        # ---- 10. Simplify unique-prefix rules ----
        print("  Simplifying unique-prefix rules...")
        self._simplify_unique_prefix_rules()

        print("\n=== Transformation Complete ===")
        return self.grammar

    def save(self, grammar_path: str, exchange_path: str):
        self.grammar.rules.update(self.syntax_rules)
        save_grammar_to_file(self.grammar, grammar_path)
        self.log.optimize_and_export(self.original_grammar, exchange_path)

    # ------------------------------------------------------------------
    # Pipeline stages
    # ------------------------------------------------------------------

    def _find_conflicts(self):
        from ..analysis.terminal_adjacency import get_adjacency_matrix
        from ..analysis.lexical_to_regex import lexical_rules_to_regex

        adjacency = get_adjacency_matrix(self.syntax_rules, self.symbol_terminals)
        self._regex_patterns = lexical_rules_to_regex(self.lexical_rules)

        conflicts = {}
        for item in tqdm(adjacency.keys(), desc="Checking conflicts"):
            if item[0][0] in self.external_symbols or item[1][0] in self.external_symbols:
                continue
            result = _get_concat_conflict(
                item[0], item[1], self._regex_patterns,
                {'identifier': self._regex_patterns['identifier']}
            )
            if result:
                conflicts[item] = result

        conflicts = {k: v for k, v in conflicts.items() if v}
        changed_string: set = set()
        symbol_need_spaces: list = []

        for key, value in conflicts.items():
            if key[0][0] == "STRING":
                changed_string.add(key[0])
            if key[1][0] == "STRING":
                changed_string.add(key[1])

            # Identify symbol-symbol pairs that need spaces (Java-style)
            if self.finite_rules:
                if (key[0][0] == "SYMBOL" and key[1][0] == "SYMBOL" and
                    key[0][1] not in self.finite_rules and key[1][1] not in self.finite_rules and
                    "string" not in key[0][1] and "string" not in key[1][1]):
                    symbol_need_spaces.append(key)

        # Add finite-rule generated texts to the wrapping set
        if self.finite_rules:
            from ..analysis.check_finite_rule import generate_finite_texts
            for key in conflicts:
                for side in (0, 1):
                    name = key[side][1]
                    if name in self.finite_rules:
                        texts = generate_finite_texts(self.finite_rules[name])
                        if texts:
                            for t in texts:
                                changed_string.add(('STRING', t))

        return conflicts, changed_string, symbol_need_spaces

    def _add_type_identifier_spaces(self, symbol_need_spaces):
        """Insert spaces where two symbol-type terminals are adjacent."""
        from ..analysis.terminal_adjacency import find_rules_producing_adjacency_detailed

        sym_pair = symbol_need_spaces[0]
        rules_need_spaces = find_rules_producing_adjacency_detailed(
            sym_pair[0], sym_pair[1], self.syntax_rules, self.symbol_terminals
        )

        for rule in rules_need_spaces:
            if rule['rule'] == '_method_header':
                continue
            print(f"    {rule['rule']}")
            for prod in rule['productions']:
                right_path = prod['right_path']
                self.syntax_rules[rule['rule']] = add_terminal_in_node(
                    self.syntax_rules[rule['rule']], ('STRING', ' '), right_path, 0)
                self.log.add_specific_change(rule['rule'], right_path, 'add', None, ('STRING', ' '))

        # Manual insertions for rules the automated scan cannot reach
        if '_method_declarator' in self.syntax_rules:
            path = [('SEQ', 0), ('FIELD', 0), ('CHOICE', 0)]
            self.syntax_rules['_method_declarator'] = add_terminal_in_node(
                self.syntax_rules['_method_declarator'], ('STRING', ' '), path, 0)
            self.log.add_specific_change('_method_declarator', path, 'add', None, ('STRING', ' '))

        if 'instanceof_expression' in self.syntax_rules:
            path = [('PREC', 0), ('SEQ', 3), ('CHOICE', 0), ('SEQ', 1),
                    ('CHOICE', 0), ('FIELD', 0), ('CHOICE', 1)]
            self.syntax_rules['instanceof_expression'] = add_terminal_in_node(
                self.syntax_rules['instanceof_expression'], ('STRING', ' '), path, 0)
            self.log.add_specific_change('instanceof_expression', path, 'add', None, ('STRING', ' '))

    def _wrap_conflicting_terminals(self, changed_string):
        for item in changed_string:
            new_value = self._wrap_terminal(item[1])
            self.syntax_rules = replace_terminal_in_syntax_rules(
                self.syntax_rules, item, (item[0], new_value))
            if self.finite_rules:
                self.finite_rules = replace_terminal_in_syntax_rules(
                    self.finite_rules, item, (item[0], new_value))
            self.log.add_global_change(item, (item[0], new_value))

    def _apply_special_replacements(self):
        for match_from, replace_to, log_from, log_to in self._cfg['special_replacements']:
            self.syntax_rules = replace_terminal_in_syntax_rules(
                self.syntax_rules, match_from, replace_to)
            self.log.add_global_change(log_from, log_to)

    def _apply_rule_disambiguations(self):
        for rule_name, from_val, to_val in self._cfg['rule_disambiguations']:
            if rule_name in self.syntax_rules:
                self.syntax_rules[rule_name] = replace_terminal_in_node(
                    self.syntax_rules[rule_name],
                    ('STRING', from_val), ('STRING', to_val))
                self.log.add_rule_change(
                    rule_name, ('STRING', from_val), ('STRING', to_val))

    def _merge_consecutive_strings(self):
        from ..analysis.unique_prefix_finder import (
            find_rules_with_consecutive_angle_bracket_strings,
            merge_consecutive_angle_bracket_strings,
        )

        ld, rd = self.LEFT_DELIM, self.RIGHT_DELIM
        ld_len, rd_len = len(ld), len(rd)

        result = find_rules_with_consecutive_angle_bracket_strings(self.syntax_rules)
        for rule_name, info in result.items():
            # Strip delimiters from each string, concatenate, re-wrap
            inner = "".join(s[ld_len : len(s) - rd_len] for s in info['consecutive_strings'])
            merged_value = f"{ld}{inner}{rd}"
            new_terminal = ('STRING', merged_value)

            self.log.add_specific_change(
                rule_name=rule_name, path=info['paths'][0],
                operation='replace',
                from_symbol=('STRING', info['consecutive_strings'][0]),
                to_symbol=new_terminal,
            )
            for i, item in enumerate(info['consecutive_strings'][1:]):
                self.log.add_specific_change(
                    rule_name=rule_name, path=info['paths'][i + 1],
                    operation='delete',
                    from_symbol=('STRING', item),
                )

            self.syntax_rules = merge_consecutive_angle_bracket_strings(
                self.syntax_rules, rule_name, info)

    def _simplify_unique_prefix_rules(self):
        from ..analysis.unique_prefix_finder import find_unique_prefix_rules_with_details
        from ..analysis.unique_symbol_finder import find_unique_symbol_after_terminal
        from ..analysis.lexical_to_regex import lexical_rules_to_regex
        from ..analysis.lr0_automaton import (
            LR0Builder, GrammarNormalizer, get_terminals_with_marked_states,
        )
        from ..grammar.types import get_reachable_rules

        unique_rules = find_unique_prefix_rules_with_details(self.syntax_rules)

        # Optional name-based filter
        exclude = self._cfg.get('simplify_exclude_pattern')
        if exclude:
            unique_rules = {k: v for k, v in unique_rules.items() if exclude not in k}

        regex_patterns = lexical_rules_to_regex(self.lexical_rules)
        skip_values = set(self._cfg.get('simplify_skip_values', []))
        skip_delimited = self._cfg.get('simplify_skip_delimited', False)

        for rule_name, metadata in unique_rules.items():
            if len(metadata['unique_strings']) != 1:
                break

            unique_string = list(metadata['unique_strings'])[0]
            changed = True

            while changed:
                changed = False
                occ_num = 1

                while True:
                    candidate = find_unique_symbol_after_terminal(
                        rule_name=rule_name,
                        terminal=('STRING', unique_string),
                        syntax_rules=self.syntax_rules,
                        symbol_terminals=self.symbol_terminals,
                        occurrence=occ_num,
                    )
                    if candidate is None:
                        break

                    sym_val = candidate['unique_symbol'][1]

                    # Skip terminals that should not be touched
                    if sym_val in skip_values or (skip_delimited and sym_val.startswith(self.LEFT_DELIM)):
                        occ_num += 1
                        continue

                    # Build LR(0) automaton for the prefix
                    reachable = get_reachable_rules(self.syntax_rules, candidate['prefix_sequence'])
                    custom_start = '_custom_start'
                    extended = {custom_start: candidate['prefix_sequence'], **reachable}
                    normalizer = GrammarNormalizer(extended, self.symbol_terminals)
                    productions = normalizer.normalize_all(('SYMBOL', custom_start))
                    lr0 = LR0Builder(productions, ('SYMBOL', custom_start), self.symbol_terminals).build()
                    lr1conflicts = set(get_terminals_with_marked_states(lr0).keys())

                    # Check deletion safety
                    can_delete = True
                    for last_sym in candidate['prefix_last_set']:
                        for first_sym in candidate['following_first_set']:
                            if _get_concat_conflict(last_sym, first_sym, regex_patterns,
                                                    {'identifier': regex_patterns['identifier']}):
                                can_delete = False
                                break

                    space_ok = (('STRING', ' ') not in lr1conflicts and
                                candidate['unique_symbol'] != ('STRING', ' '))

                    if can_delete:
                        if lr1conflicts.intersection(candidate['following_first_set']):
                            if space_ok:
                                self.syntax_rules = replace_terminal_at_path(
                                    self.syntax_rules, rule_name,
                                    candidate['unique_symbol_path'], ('STRING', ' '))
                                print(f"  replace {sym_val} in {rule_name}")
                                changed = True
                                self.log.add_specific_change(
                                    rule_name, candidate['unique_symbol_path'],
                                    'replace', candidate['unique_symbol'], ('STRING', ' '))
                            else:
                                occ_num += 1
                        else:
                            self.syntax_rules = delete_terminal_at_path(
                                self.syntax_rules, rule_name, candidate['unique_symbol_path'])
                            print(f"  delete {sym_val} in {rule_name}")
                            changed = True
                            self.log.add_specific_change(
                                rule_name, candidate['unique_symbol_path'],
                                'delete', candidate['unique_symbol'])
                    else:
                        if space_ok:
                            self.syntax_rules = replace_terminal_at_path(
                                self.syntax_rules, rule_name,
                                candidate['unique_symbol_path'], ('STRING', ' '))
                            print(f"  replace {sym_val} in {rule_name}")
                            changed = True
                            self.log.add_specific_change(
                                rule_name, candidate['unique_symbol_path'],
                                'replace', candidate['unique_symbol'], ('STRING', ' '))
                        else:
                            occ_num += 1


# ============================================================================
# Convenience wrappers (backward-compatible names)
# ============================================================================

def PythonGrammarTransformer(grammar_path: str) -> GrammarTransformer:
    """Create a transformer configured for Python grammars."""
    return GrammarTransformer(grammar_path, language='python')


def JavaGrammarTransformer(grammar_path: str) -> GrammarTransformer:
    """Create a transformer configured for Java grammars."""
    return GrammarTransformer(grammar_path, language='java')


# ============================================================================
# Main entry point
# ============================================================================

def transform_grammar(input_path: str, language: str,
                     output_grammar_path: str, output_exchange_path: str) -> None:
    """Transform a grammar file to TAG format."""
    transformer = GrammarTransformer(input_path, language=language)
    transformer.transform()
    transformer.save(output_grammar_path, output_exchange_path)
    
    print(f"\nSaved transformed grammar to: {output_grammar_path}")
    print(f"Saved exchange configuration to: {output_exchange_path}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="TAG Grammar Transformer")
    parser.add_argument("input", help="Input grammar.json file")
    parser.add_argument("-l", "--language", required=True,
                       choices=list(_LANGUAGE_CONFIGS.keys()),
                       help="Programming language")
    parser.add_argument("-o", "--output", required=True,
                       help="Output grammar file path")
    parser.add_argument("-e", "--exchange", required=True,
                       help="Output exchange configuration path")
    
    args = parser.parse_args()
    transform_grammar(args.input, args.language, args.output, args.exchange)
