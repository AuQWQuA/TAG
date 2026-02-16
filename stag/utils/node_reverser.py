"""
Tree-sitter node reverse translation matcher.

This module implements matching tree-sitter parsed nodes with grammar rules,
used to identify positions that need reverse translation.

Main features:
1. Match tree-sitter nodes with modified grammar rules
2. Identify difference points from original grammar rules
3. Generate change list needed for reverse translation

Core concepts:
- **Original grammar rules**: Grammar before changes (target to restore to)
- **Modified grammar rules**: Grammar after changes (used by tree-sitter for parsing)
- **Change configuration**: Records change paths and operations from original to modified
- **Expanded symbols**: inline, _-prefixed, and supertype symbols don't appear in tree, need expansion

Usage example:
    from node_reverser import analyze_node_changes
    
    # node is a tree-sitter parsed node
    changes = analyze_node_changes(
        node=node,
        rule_name='function_definition',
        original_grammar_path='grammar.json',
        modified_grammar_path='newgrammar.json',
        changes_path='exchange.json'
    )
    
    # changes is List[NodeChange], each containing:
    # - child_index: position in node.children
    # - operation: 'replace', 'insert', or 'delete'
    # - content: content to replace or insert
"""

from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict, Any, Set
import json

from ..grammar.types import (
    RuleNode, Grammar, SymbolNode, StringNode, BlankNode, PatternNode,
    SeqNode, ChoiceNode, RepeatNode, Repeat1Node, FieldNode, AliasNode,
    PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode, TokenNode,
    ImmediateTokenNode, parse_grammar, load_grammar_from_file
)


@dataclass
class NodeChange:
    """Represents a change to a node's child element."""
    child_index: int  # Position in node.children
    operation: str  # 'replace', 'insert', 'delete'
    content: Optional[str] = None  # For replace and insert, what to replace/insert with


class GrammarMatcher:
    """Match tree-sitter nodes with grammar rules, identify positions needing reverse translation."""
    
    def __init__(self, 
                 original_grammar: Grammar, 
                 modified_grammar: Grammar,
                 changes: Dict[str, List[Dict]]):
        """
        Args:
            original_grammar: Original grammar
            modified_grammar: Modified grammar
            changes: Change configuration, format is specific_changes_by_rule
        """
        self.original_grammar = original_grammar
        self.modified_grammar = modified_grammar
        self.changes = changes
        
        # Build inline and supertype sets
        self.inline_symbols = set(original_grammar.inline)
        self.supertype_symbols = set(original_grammar.supertypes)
        
        # Extras type set (node types to skip during matching)
        self.extras_types = {'comment', 'line_continuation'}
        
        # Build change path mapping for each rule
        self.change_map = self._build_change_map()
    
    def _build_change_map(self) -> Dict[str, Dict[Tuple, Dict]]:
        """
        Build change path mapping for each rule.
        Returns:
            {rule_name: {path_tuple: change_info}}
        """
        result = {}
        for rule_name, rule_changes in self.changes.items():
            path_map = {}
            for change in rule_changes:
                path_tuple = tuple(tuple(p) for p in change['path'])
                path_map[path_tuple] = change
            result[rule_name] = path_map
        return result
    
    def _should_expand_symbol(self, symbol_name: str) -> bool:
        """Check if a symbol should be expanded (inline, _-prefixed, or supertype)."""
        return (symbol_name.startswith('_') or 
                symbol_name in self.inline_symbols or
                symbol_name in self.supertype_symbols)
    
    def _build_filtered_children(self, children: List[Any]) -> Tuple[List[Any], List[int]]:
        """
        Filter extras nodes, return (filtered children list, original index mapping).
        
        Args:
            children: Original children list
            
        Returns:
            Tuple[List[Any], List[int]]: 
                - Filtered children list
                - Original index mapping: filtered_index -> original_index
        """
        filtered = []
        index_map = []
        for i, child in enumerate(children):
            if child.type not in self.extras_types:
                filtered.append(child)
                index_map.append(i)
        return filtered, index_map
    
    def match_node_to_rule(self, 
                          node: Any,  # tree-sitter Node
                          rule_name: str) -> List[NodeChange]:
        """
        Match tree-sitter node with grammar rule, return needed changes.
        
        Args:
            node: tree-sitter Node object
            rule_name: Rule name corresponding to the node
            
        Returns:
            List[NodeChange]: Changes needed for node.children
        """
        if rule_name not in self.modified_grammar.rules:
            return []
        
        # Get modified rule (rule tree-sitter uses for parsing)
        modified_rule = self.modified_grammar.rules[rule_name]
        
        # Get original rule (rule we want to restore to)
        if rule_name not in self.original_grammar.rules:
            return []
        original_rule = self.original_grammar.rules[rule_name]
        
        # Get change info for this rule
        rule_changes = self.change_map.get(rule_name, {})
        
        # Execute matching
        changes = []
        original_children = list(node.children)
        filtered_children, index_map = self._build_filtered_children(original_children)
        
        self._match_recursive(
            node=node,
            node_children=filtered_children,
            node_index=0,
            modified_rule=modified_rule,
            original_rule=original_rule,
            rule_path=[],
            rule_changes=rule_changes,
            changes=changes
        )
        
        # Convert filtered indices back to original indices
        for change in changes:
            if change.child_index < len(index_map):
                change.child_index = index_map[change.child_index]
        
        return changes
    
    def _match_recursive(self,
                        node: Any,
                        node_children: List[Any],
                        node_index: int,
                        modified_rule: RuleNode,
                        original_rule: RuleNode,
                        rule_path: List[Tuple[str, int]],
                        rule_changes: Dict[Tuple, Dict],
                        changes: List[NodeChange]) -> int:
        """
        Recursively match node and rule.
        
        Args:
            node: Current tree-sitter node being matched
            node_children: All children of current node
            node_index: Current position in node_children
            modified_rule: Modified rule (current rule fragment to match)
            original_rule: Original rule (corresponding original rule fragment)
            rule_path: Current rule path
            rule_changes: Rule's change mapping
            changes: Collected change list (output)
            
        Returns:
            int: Number of child nodes consumed
        """
        # Dispatch based on rule type
        if isinstance(modified_rule, SeqNode):
            return self._match_seq(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, ChoiceNode):
            return self._match_choice(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, FieldNode):
            return self._match_field(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, SymbolNode):
            return self._match_symbol(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, (RepeatNode, Repeat1Node)):
            return self._match_repeat(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
            return self._match_prec(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, AliasNode):
            return self._match_alias(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, (TokenNode, ImmediateTokenNode)):
            return self._match_token(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, (StringNode, PatternNode)):
            return self._match_terminal(
                node=node,
                node_children=node_children,
                node_index=node_index,
                modified_rule=modified_rule,
                original_rule=original_rule,
                rule_path=rule_path,
                rule_changes=rule_changes,
                changes=changes
            )
        elif isinstance(modified_rule, BlankNode):
            return 0  # BLANK doesn't consume any nodes
        
        return 0
    
    def _match_seq(self, node, node_children, node_index, modified_rule, original_rule,
                   rule_path, rule_changes, changes) -> int:
        """Match SEQ node, return number of child nodes consumed."""
        if not isinstance(modified_rule, SeqNode):
            return 0
        
        total_consumed = 0
        
        # Iterate through each SEQ member
        for i, modified_member in enumerate(modified_rule.members):
            new_path = rule_path + [('SEQ', i)]
            
            # Check if there's a change at this position
            path_tuple = tuple(new_path)
            if path_tuple in rule_changes:
                change_info = rule_changes[path_tuple]
                self._handle_change(
                    node_index=node_index + total_consumed,
                    change_info=change_info,
                    changes=changes
                )
                
                # For delete operation, original rule has content here but modified doesn't
                # Need to insert back, but don't consume nodes
                if change_info['operation'] == 'delete':
                    continue
            
            # Get corresponding original rule member
            original_member = None
            if isinstance(original_rule, SeqNode) and i < len(original_rule.members):
                original_member = original_rule.members[i]
            elif original_rule:
                original_member = original_rule
            
            # Recursively match and accumulate consumed nodes
            consumed = self._match_recursive(
                node=node,
                node_children=node_children,
                node_index=node_index + total_consumed,
                modified_rule=modified_member,
                original_rule=original_member,
                rule_path=new_path,
                rule_changes=rule_changes,
                changes=changes
            )
            total_consumed += consumed
        
        # Check if original rule has extra members (deleted members)
        if isinstance(original_rule, SeqNode):
            for i in range(len(modified_rule.members), len(original_rule.members)):
                new_path = rule_path + [('SEQ', i)]
                path_tuple = tuple(new_path)
                
                if path_tuple in rule_changes:
                    change_info = rule_changes[path_tuple]
                    self._handle_change(
                        node_index=node_index + total_consumed,
                        change_info=change_info,
                        changes=changes
                    )
        
        return total_consumed
    
    def _match_choice(self, node, node_children, node_index, modified_rule, original_rule,
                     rule_path, rule_changes, changes) -> int:
        """Match CHOICE node, return number of child nodes consumed."""
        if not isinstance(modified_rule, ChoiceNode):
            return 0
        
        # For CHOICE, we need to determine which branch actually matched
        # Strategy: try all possible branches, choose the one that consumes most nodes
        
        if node_index >= len(node_children):
            # No available child nodes, might be BLANK branch
            for i, modified_member in enumerate(modified_rule.members):
                if isinstance(modified_member, BlankNode):
                    new_path = rule_path + [('CHOICE', i)]
                    original_member = None
                    if isinstance(original_rule, ChoiceNode) and i < len(original_rule.members):
                        original_member = original_rule.members[i]
                    
                    return self._match_recursive(
                        node=node,
                        node_children=node_children,
                        node_index=node_index,
                        modified_rule=modified_member,
                        original_rule=original_member,
                        rule_path=new_path,
                        rule_changes=rule_changes,
                        changes=changes
                    )
            return 0
        
        child_node = node_children[node_index]
        
        # Collect all possible matching branches and their results
        best_consumed = 0
        best_changes = []
        best_branch = -1
        
        # Try matching each branch
        for i, modified_member in enumerate(modified_rule.members):
            if self._can_match_branch(child_node, modified_member):
                new_path = rule_path + [('CHOICE', i)]
                
                original_member = None
                if isinstance(original_rule, ChoiceNode) and i < len(original_rule.members):
                    original_member = original_rule.members[i]
                elif original_rule:
                    original_member = original_rule
                
                # Create temporary changes list to try this branch
                temp_changes = []
                consumed = self._match_recursive(
                    node=node,
                    node_children=node_children,
                    node_index=node_index,
                    modified_rule=modified_member,
                    original_rule=original_member,
                    rule_path=new_path,
                    rule_changes=rule_changes,
                    changes=temp_changes
                )
                
                # Choose branch that consumes most nodes
                if consumed > best_consumed:
                    best_consumed = consumed
                    best_changes = temp_changes
                    best_branch = i
        
        # Apply best branch results
        if best_branch >= 0:
            changes.extend(best_changes)
            return best_consumed
        
        return 0
    
    def _can_match_branch(self, child_node: Any, branch_rule: RuleNode) -> bool:
        """Check if a child node can possibly match a branch."""
        if isinstance(branch_rule, BlankNode):
            return False  # BLANK doesn't match any actual node
        
        if isinstance(branch_rule, SymbolNode):
            if self._should_expand_symbol(branch_rule.name):
                if branch_rule.name in self.modified_grammar.rules:
                    expanded_rule = self.modified_grammar.rules[branch_rule.name]
                    return self._can_match_branch(child_node, expanded_rule)
            else:
                return child_node.type == branch_rule.name
        
        if isinstance(branch_rule, StringNode):
            if hasattr(child_node, 'text') and child_node.text:
                return child_node.text.decode('utf-8') == branch_rule.value
            return False
        
        if isinstance(branch_rule, PatternNode):
            return True
        
        if isinstance(branch_rule, FieldNode):
            return self._can_match_branch(child_node, branch_rule.content)
        
        if isinstance(branch_rule, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
            return self._can_match_branch(child_node, branch_rule.content)
        
        if isinstance(branch_rule, AliasNode):
            return self._can_match_branch(child_node, branch_rule.content)
        
        if isinstance(branch_rule, (TokenNode, ImmediateTokenNode)):
            return self._can_match_branch(child_node, branch_rule.content)
        
        if isinstance(branch_rule, SeqNode):
            if branch_rule.members:
                return self._can_match_branch(child_node, branch_rule.members[0])
            return True
        
        if isinstance(branch_rule, ChoiceNode):
            for member in branch_rule.members:
                if self._can_match_branch(child_node, member):
                    return True
            return False
        
        return True
    
    def _match_field(self, node, node_children, node_index, modified_rule, original_rule,
                    rule_path, rule_changes, changes) -> int:
        """Match FIELD node, return number of child nodes consumed."""
        if not isinstance(modified_rule, FieldNode):
            return 0
        
        original_content = None
        if isinstance(original_rule, FieldNode):
            original_content = original_rule.content
        elif original_rule:
            original_content = original_rule
        
        return self._match_recursive(
            node=node,
            node_children=node_children,
            node_index=node_index,
            modified_rule=modified_rule.content,
            original_rule=original_content,
            rule_path=rule_path,
            rule_changes=rule_changes,
            changes=changes
        )
    
    def _match_symbol(self, node, node_children, node_index, modified_rule, original_rule,
                     rule_path, rule_changes, changes) -> int:
        """Match SYMBOL node, return number of child nodes consumed."""
        if not isinstance(modified_rule, SymbolNode):
            return 0
        
        if self._should_expand_symbol(modified_rule.name):
            if modified_rule.name in self.modified_grammar.rules:
                expanded_rule = self.modified_grammar.rules[modified_rule.name]
                
                expanded_original = None
                if isinstance(original_rule, SymbolNode) and original_rule.name in self.original_grammar.rules:
                    expanded_original = self.original_grammar.rules[original_rule.name]
                elif original_rule:
                    expanded_original = original_rule
                
                if expanded_original:
                    return self._match_recursive(
                        node=node,
                        node_children=node_children,
                        node_index=node_index,
                        modified_rule=expanded_rule,
                        original_rule=expanded_original,
                        rule_path=rule_path,
                        rule_changes=rule_changes,
                        changes=changes
                    )
            return 0
        else:
            if node_index < len(node_children):
                child_node = node_children[node_index]
                if child_node.type == modified_rule.name:
                    return 1
            return 0
    
    def _match_repeat(self, node, node_children, node_index, modified_rule, original_rule,
                     rule_path, rule_changes, changes) -> int:
        """Match REPEAT/REPEAT1 node, return number of child nodes consumed."""
        if not isinstance(modified_rule, (RepeatNode, Repeat1Node)):
            return 0
        
        total_consumed = 0
        iteration = 0
        
        original_content = None
        if isinstance(original_rule, (RepeatNode, Repeat1Node)):
            original_content = original_rule.content
        elif original_rule:
            original_content = original_rule
        
        while node_index + total_consumed < len(node_children):
            new_path = rule_path + [(modified_rule.type, 0)]
            
            changes_before = len(changes)
            
            consumed = self._match_recursive(
                node=node,
                node_children=node_children,
                node_index=node_index + total_consumed,
                modified_rule=modified_rule.content,
                original_rule=original_content,
                rule_path=new_path,
                rule_changes=rule_changes,
                changes=changes
            )
            
            if consumed > 0:
                total_consumed += consumed
                iteration += 1
            else:
                changes[changes_before:] = []
                break
        
        if isinstance(modified_rule, Repeat1Node) and iteration == 0:
            return 0
        
        return total_consumed
    
    def _match_prec(self, node, node_children, node_index, modified_rule, original_rule,
                   rule_path, rule_changes, changes) -> int:
        """Match PREC series nodes, return number of child nodes consumed."""
        if not isinstance(modified_rule, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
            return 0
        
        original_content = None
        if isinstance(original_rule, (PrecNode, PrecLeftNode, PrecRightNode, PrecDynamicNode)):
            original_content = original_rule.content
        elif original_rule:
            original_content = original_rule
        
        return self._match_recursive(
            node=node,
            node_children=node_children,
            node_index=node_index,
            modified_rule=modified_rule.content,
            original_rule=original_content,
            rule_path=rule_path,
            rule_changes=rule_changes,
            changes=changes
        )
    
    def _match_alias(self, node, node_children, node_index, modified_rule, original_rule,
                    rule_path, rule_changes, changes) -> int:
        """Match ALIAS node, return number of child nodes consumed."""
        if not isinstance(modified_rule, AliasNode):
            return 0
        
        original_content = None
        if isinstance(original_rule, AliasNode):
            original_content = original_rule.content
        elif original_rule:
            original_content = original_rule
        
        return self._match_recursive(
            node=node,
            node_children=node_children,
            node_index=node_index,
            modified_rule=modified_rule.content,
            original_rule=original_content,
            rule_path=rule_path,
            rule_changes=rule_changes,
            changes=changes
        )
    
    def _match_token(self, node, node_children, node_index, modified_rule, original_rule,
                    rule_path, rule_changes, changes) -> int:
        """Match TOKEN node, return number of child nodes consumed."""
        if not isinstance(modified_rule, (TokenNode, ImmediateTokenNode)):
            return 0
        
        original_content = None
        if isinstance(original_rule, (TokenNode, ImmediateTokenNode)):
            original_content = original_rule.content
        elif original_rule:
            original_content = original_rule
        
        return self._match_recursive(
            node=node,
            node_children=node_children,
            node_index=node_index,
            modified_rule=modified_rule.content,
            original_rule=original_content,
            rule_path=rule_path,
            rule_changes=rule_changes,
            changes=changes
        )
    
    def _match_terminal(self, node, node_children, node_index, modified_rule, original_rule,
                       rule_path, rule_changes, changes) -> int:
        """Match terminal (STRING/PATTERN), return number of child nodes consumed."""
        if not isinstance(modified_rule, (StringNode, PatternNode)):
            return 0
        
        if node_index < len(node_children):
            child_node = node_children[node_index]
            
            if isinstance(modified_rule, StringNode):
                if hasattr(child_node, 'text') and child_node.text:
                    if child_node.text.decode('utf-8') == modified_rule.value:
                        return 1
            elif isinstance(modified_rule, PatternNode):
                return 1
        
        return 0
    
    def _handle_change(self, node_index: int, change_info: Dict, changes: List[NodeChange]):
        """Handle detected change."""
        operation = change_info['operation']
        
        if operation == 'replace':
            from_symbol = change_info.get('from_symbol')
            to_symbol = change_info.get('to_symbol')
            
            if from_symbol:
                changes.append(NodeChange(
                    child_index=node_index,
                    operation='replace',
                    content=from_symbol[1]
                ))
        
        elif operation == 'delete':
            from_symbol = change_info.get('from_symbol')
            
            if from_symbol:
                changes.append(NodeChange(
                    child_index=node_index,
                    operation='insert',
                    content=from_symbol[1]
                ))
        
        elif operation == 'add':
            changes.append(NodeChange(
                child_index=node_index,
                operation='delete',
                content=None
            ))


def load_changes_from_file(filepath: str) -> Dict[str, List[Dict]]:
    """Load change configuration from JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data.get('specific_changes_by_rule', {})


def analyze_node_changes(node: Any,
                        rule_name: str,
                        original_grammar_path: str,
                        modified_grammar_path: str,
                        changes_path: str) -> List[NodeChange]:
    """
    Analyze what changes a tree-sitter node needs to restore to original form.
    
    Args:
        node: tree-sitter Node object
        rule_name: Rule name corresponding to the node
        original_grammar_path: Original grammar file path
        modified_grammar_path: Modified grammar file path
        changes_path: Change configuration file path
        
    Returns:
        List[NodeChange]: Changes needed for the node
    """
    original_grammar = load_grammar_from_file(original_grammar_path)
    modified_grammar = load_grammar_from_file(modified_grammar_path)
    changes = load_changes_from_file(changes_path)
    
    matcher = GrammarMatcher(original_grammar, modified_grammar, changes)
    
    return matcher.match_node_to_rule(node, rule_name)
