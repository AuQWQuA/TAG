import json
import sys
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from tree_sitter import Language, Parser, Node
import tree_sitter_java1


@dataclass
class TransformRule:
    path: List[Tuple[str, int]]
    operation: str
    from_symbol: Tuple[str, str]
    to_symbol: Optional[Tuple[str, str]]
    
    
class ConfigLoader:
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.global_changes = {}
        self.reverse_global_changes = {}
        self.specific_changes = {}
        self._load_config()
    
    def _load_config(self):
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        for change in config.get('global_changes', []):
            from_sym = tuple(change['from_symbol'])
            to_sym = tuple(change['to_symbol'])
            self.global_changes[from_sym] = to_sym
            self.reverse_global_changes[to_sym] = from_sym
        
        for rule_name, changes in config.get('specific_changes_by_rule', {}).items():
            rule_list = []
            for change in changes:
                path = [tuple(p) for p in change['path']]
                from_sym = tuple(change['from_symbol']) if change.get('from_symbol') else None
                to_sym = tuple(change['to_symbol']) if change.get('to_symbol') else None
                
                rule_list.append(TransformRule(
                    path=path,
                    operation=change['operation'],
                    from_symbol=from_sym,
                    to_symbol=to_sym
                ))
            self.specific_changes[rule_name] = rule_list


class CodeParser:
    def __init__(self):
        self.parser = Parser(Language(tree_sitter_java1.language()))
    
    def parse(self, source_code: str) -> Node:
        if isinstance(source_code, str):
            source_bytes = source_code.encode('utf-8')
        else:
            source_bytes = source_code
        
        tree = self.parser.parse(source_bytes)
        return tree.root_node


class TreeDetransformer:
    def __init__(self, config: ConfigLoader, source_code: str):
        self.config = config
        self.source_code = source_code.encode('utf-8') if isinstance(source_code, str) else source_code
    
    # ==================== Helper methods ====================
    
    def _make_node(self, node_type: str, text: str = None, children: List[Dict] = None) -> Dict[str, Any]:
        """Create a new node dictionary."""
        if text is None:
            text = node_type
        return {
            'type': node_type,
            'text': text,
            'transformed_text': text,
            'deleted': False,
            'children': children if children else []
        }
    
    def _is_space(self, child: Dict[str, Any]) -> bool:
        """Check if node is a space."""
        return child['type'] == ' ' or child.get('transformed_text') == ' '
    
    def _get_text(self, child: Dict[str, Any]) -> str:
        """Get node text."""
        return child.get('transformed_text') or child.get('text') or child['type']
    
    # ==================== Replacement methods ====================
    
    def replace_first(self, children: List[Dict[str, Any]], old_str: str, new_str: str) -> List[Dict[str, Any]]:
        """Replace first matching child node."""
        new_children = []
        replaced = False
        for child in children:
            if not replaced and (child.get('transformed_text') == old_str or child['type'] == old_str):
                new_children.append(self._make_node(new_str, new_str, child.get('children', [])))
                replaced = True
            else:
                new_children.append(child)
        return new_children
    
    def replace_last(self, children: List[Dict[str, Any]], old_str: str, new_str: str) -> List[Dict[str, Any]]:
        """Replace last matching child node."""
        # Find index of last matching element
        last_idx = -1
        for i, child in enumerate(children):
            if child.get('transformed_text') == old_str or child['type'] == old_str:
                last_idx = i
        
        if last_idx == -1:
            return children
        
        new_children = []
        for i, child in enumerate(children):
            if i == last_idx:
                new_children.append(self._make_node(new_str, new_str, child.get('children', [])))
            else:
                new_children.append(child)
        return new_children
    
    def replace_nth(self, children: List[Dict[str, Any]], old_str: str, new_str: str, n: int) -> List[Dict[str, Any]]:
        """Replace nth matching child node (0-based)."""
        new_children = []
        count = 0
        for child in children:
            if child.get('transformed_text') == old_str or child['type'] == old_str:
                if count == n:
                    new_children.append(self._make_node(new_str, new_str, child.get('children', [])))
                else:
                    new_children.append(child)
                count += 1
            else:
                new_children.append(child)
        return new_children
    
    def replace_all(self, children: List[Dict[str, Any]], old_str: str, new_str: str) -> List[Dict[str, Any]]:
        """Replace all matching child nodes."""
        new_children = []
        for child in children:
            if child.get('transformed_text') == old_str or child['type'] == old_str:
                new_children.append(self._make_node(new_str, new_str, child.get('children', [])))
            else:
                new_children.append(child)
        return new_children
    
    def add_child_at(self, children: List[Dict[str, Any]], add_str: str, position: int) -> List[Dict[str, Any]]:
        """Insert child node at specified position."""
        return children[:position] + [self._make_node(add_str)] + children[position:]
    
    def delete_first(self, children: List[Dict[str, Any]], delete_str: str) -> List[Dict[str, Any]]:
        """Delete first matching child node."""
        new_children = []
        deleted = False
        for child in children:
            if not deleted and (child['type'] == delete_str or child.get('transformed_text') == delete_str):
                deleted = True
                continue
            new_children.append(child)
        return new_children
    
    def delete_all(self, children: List[Dict[str, Any]], delete_str: str) -> List[Dict[str, Any]]:
        """Delete all matching child nodes."""
        return [c for c in children if c['type'] != delete_str and c.get('transformed_text') != delete_str]
    
    def find_index(self, children: List[Dict[str, Any]], target: str) -> int:
        """Find index of first matching node, return -1 if not found."""
        for i, child in enumerate(children):
            if child['type'] == target or child.get('transformed_text') == target:
                return i
        return -1
    
    def find_index_by_types(self, children: List[Dict[str, Any]], targets: List[str]) -> int:
        """Find index of first node whose type is in targets."""
        for i, child in enumerate(children):
            if child['type'] in targets or child.get('transformed_text') in targets:
                return i
        return -1
    
    # ==================== Wrap expression as parenthesized_expression ====================
    
    def wrap_as_parenthesized(self, expr_children: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Wrap child node list as parenthesized_expression."""
        return {
            'type': 'parenthesized_expression',
            'text': None,
            'transformed_text': None,
            'deleted': False,
            'children': [self._make_node('(')] + expr_children + [self._make_node(')')]
        }
    
    # ==================== Reverse transformations for each statement type ====================
    
    def reverse_break_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """break_statement: restore space to semicolon."""
        return self.replace_last(children, " ", ";")
    
    def reverse_return_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """return_statement: restore space to semicolon."""
        return self.replace_last(children, " ", ";")
    
    def reverse_yield_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """yield_statement: restore space to semicolon."""
        return self.replace_last(children, " ", ";")
    
    def reverse_throw_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """throw_statement: restore space to semicolon."""
        return self.replace_last(children, " ", ";")
    
    def reverse_continue_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """continue_statement: restore space to semicolon."""
        return self.replace_last(children, " ", ";")
    
    def reverse_catch_clause(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        catch_clause: catch space param body -> catch ( param ) body
        Transform: ( -> space, ) deleted
        Reverse: first space -> (, add ) after param
        """
        result = self.replace_first(children, " ", "(")
        
        # Find position of (, insert ) after the parameter node
        paren_idx = self.find_index(result, "catch_formal_parameter")
        if paren_idx != -1 and paren_idx + 1 < len(result):
            result = self.add_child_at(result, ")", paren_idx + 1)
        
        return result
    
    def reverse_do_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        do_statement: [|do|] body [|do_while|] condition ; -> do body while (condition) ;
        Transform: do->[|do|], while->[|do_while|], delete parens, ;->space
        """
        result = []
        body = None
        condition_children = []
        in_condition = False
        
        for child in children:
            child_type = child['type']
            child_text = self._get_text(child)
            
            if child_type == '[|do|]' or child_text == '[|do|]':
                result.append(self._make_node('do'))
            elif child_type == '[|do_while|]' or child_text == '[|do_while|]':
                result.append(self._make_node('while'))
                in_condition = True
            elif child_type == 'while' or child_text == 'while':
                result.append(self._make_node('while'))
                in_condition = True
            elif self._is_space(child) and in_condition:
                # Restore trailing space to semicolon
                in_condition = False
                result.append(self.wrap_as_parenthesized(condition_children))
                result.append(self._make_node(';'))
            elif in_condition:
                condition_children.append(child)
            else:
                result.append(child)
        
        return result
    
    def reverse_enhanced_for_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        enhanced_for_statement: [|for|] type space var space collection space body
        -> for ( type var : collection ) body
        Transform: delete (, add space after type, :->space, )->space
        """
        result = []
        i = 0
        
        # Check if first child is for or [|for|]
        if i < len(children):
            first_child = children[i]
            first_text = self._get_text(first_child)
            if first_text == 'for':
                # Already for, keep it
                result.append(first_child)
                i += 1
            elif first_child['type'] == '[|for|]' or first_text == '[|for|]':
                # Is [|for|], replace with for
                result.append(self._make_node('for'))
                i += 1
            else:
                # Neither, add for
                result.append(self._make_node('for'))
        
        result.append(self._make_node('('))
        
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                i += 1    
                break
            result.append(child)
            i += 1

        while i < len(children):
            child = children[i]
            if self._is_space(child):
                i += 1
                result.append(self._make_node(":"))  
                break
            result.append(child)
            i += 1
        
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                i += 1
                result.append(self._make_node(")"))
                break
            result.append(child)
            i += 1      
        
        # Collect body
        while i < len(children):
            result.append(children[i])
            i += 1
        
        return result
    
    def reverse_type_declarations(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Handle type declaration nodes: delete added space after type.
        Applies to: type_pattern, catch_formal_parameter, field_declaration, etc.
        """
        result = []
        found_type = False
        skip_next_space = False
        
        for child in children:
            if skip_next_space and self._is_space(child):
                skip_next_space = False
                continue
            
            result.append(child)
            
            # Check if it's a type node
            if 'type' in child['type'] and child['type'] not in ['type_parameters', 'type_arguments']:
                skip_next_space = True
        
        return result
    
    def reverse_method_declaration(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        method_declaration: delete added space after return type.
        """
        result = []
        skip_next_space = False
        
        for child in children:
            if skip_next_space and self._is_space(child):
                skip_next_space = False
                continue
            
            result.append(child)
            
            child_type = child['type']
            if ('type' in child_type and child_type not in ['type_parameters']) :
                skip_next_space = True
        
        return result
    
    def reverse_exports_module_directive(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """exports_module_directive: add trailing semicolon."""
        return self.add_child_at(children, ";", len(children))
    
    def reverse_for_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        for_statement: [|for_stmt|] init ; cond space update space body
        -> for ( init ; cond ; update ) body
        Transform: for->[|for_stmt|], delete (, second ;->space, )->space
        """
        result = []
        i = 0
        
        # Check if first child is for or [|for_stmt|]
        if i < len(children):
            first_child = children[i]
            first_text = self._get_text(first_child)
            if first_text == 'for':
                # Already for, keep it
                result.append(first_child)
                i += 1
            elif first_child['type'] == '[|for_stmt|]' or first_text == '[|for_stmt|]':
                # Is [|for_stmt|], replace with for
                result.append(self._make_node('for'))
                i += 1
            else:
                # Neither, add for
                result.append(self._make_node('for'))
        
        result.append(self._make_node('('))
        
        
        # Collect condition until space encountered
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                result.append(self._make_node(';'))  # Restore space to semicolon
                i += 1
                break
            result.append(child)
            i += 1
        
        # Collect update until space encountered
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                result.append(self._make_node(')'))  # Restore space to )
                i += 1
                break
            result.append(child)
            i += 1
        
        # Collect body
        while i < len(children):
            result.append(children[i])
            i += 1
        
        return result
    
    def reverse_if_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        if_statement: [|if|] condition space consequence [[|else|] alternative]
        -> if (condition) consequence [else alternative]
        """
        result = []
        i = 0
        
        # Check if first child is if or [|if|]
        if i < len(children):
            first_child = children[i]
            first_text = self._get_text(first_child)
            if first_text == 'if':
                # Already if, keep it
                result.append(first_child)
                i += 1
            elif first_child['type'] == '[|if|]' or first_text == '[|if|]':
                # Is [|if|], replace with if
                result.append(self._make_node('if'))
                i += 1
            else:
                # Neither, add if
                result.append(self._make_node('if'))
        
        result.append(self._make_node('('))
        
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                result.append(self._make_node(')'))
                i += 1
                break
            result.append(child)
            i += 1
        
        while i < len(children):
            child = children[i]
            result.append(child)
            i += 1
        
        return result
    
    def reverse_while_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        while_statement: [|while|] condition space body -> while (condition) body
        """
        result = []
        i = 0
        
        # Check if first child is while or [|while|]
        if i < len(children):
            first_child = children[i]
            first_text = self._get_text(first_child)
            if first_text == 'while':
                # Already while, keep it
                result.append(first_child)
                i += 1
            elif first_child['type'] == '[|while|]' or first_text == '[|while|]':
                # Is [|while|], replace with while
                result.append(self._make_node('while'))
                i += 1
            else:
                # Neither, add while
                result.append(self._make_node('while'))
        
        result.append(self._make_node('('))
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                result.append(self._make_node(')'))
                i += 1
                break
            result.append(child)
            i += 1      
        while i < len(children):
            child = children[i]
            result.append(child)
            i += 1
        
        return result
    
    def reverse_import_declaration(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """import_declaration: restore trailing space to semicolon."""
        return self.replace_last(children, " ", ";")
    
    def reverse_instanceof_expression(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """instanceof_expression: delete added [|id|] marker."""
        return self.delete_all(children, '[|id|]')
    
    def reverse_package_declaration(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """package_declaration: restore trailing space to semicolon."""
        return self.replace_last(children, " ", ";")
    
    def reverse_requires_module_directive(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """requires_module_directive: add trailing semicolon."""
        return self.add_child_at(children, ";", len(children))
    
    def reverse_provides_module_directive(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """provides_module_directive: add trailing semicolon."""
        return self.add_child_at(children, ";", len(children))
    
    def reverse_opens_module_directive(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """opens_module_directive: add trailing semicolon."""
        return self.add_child_at(children, ";", len(children))
    
    def reverse_uses_module_directive(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """uses_module_directive: add trailing semicolon."""
        return self.add_child_at(children, ";", len(children))
    
    def reverse_switch_expression(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        switch_expression: [|switch|] condition space body -> switch (condition) body
        """
        result = []
        i = 0
        
        # Check if first child is switch or [|switch|]
        if i < len(children):
            first_child = children[i]
            first_text = self._get_text(first_child)
            if first_text == 'switch':
                # Already switch, keep it
                result.append(first_child)
                i += 1
            elif first_child['type'] == '[|switch|]' or first_text == '[|switch|]':
                # Is [|switch|], replace with switch
                result.append(self._make_node('switch'))
                i += 1
            else:
                # Neither, add switch
                result.append(self._make_node('switch'))
        
        result.append(self._make_node('('))
        # Collect condition until space encountered
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                result.append(self._make_node(')'))
                i += 1
                break
            result.append(child)
            i += 1
        
        while i < len(children):
            result.append(children[i])
            i += 1
        
        return result
    
    def reverse_synchronized_statement(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        synchronized_statement: [|synchronized_stmt|] expr space body -> synchronized (expr) body
        """
        result = []
        i = 0
        
        # Check if first child is synchronized or [|synchronized_stmt|]
        if i < len(children):
            first_child = children[i]
            first_text = self._get_text(first_child)
            if first_text == 'synchronized':
                # Already synchronized, keep it
                result.append(first_child)
                i += 1
            elif first_child['type'] == '[|synchronized_stmt|]' or first_text == '[|synchronized_stmt|]':
                # Is [|synchronized_stmt|], replace with synchronized
                result.append(self._make_node('synchronized'))
                i += 1
            else:
                # Neither, add synchronized
                result.append(self._make_node('synchronized'))
        
        result.append(self._make_node('('))
        while i < len(children):
            child = children[i]
            if self._is_space(child):
                result.append(self._make_node(')'))
                i += 1
                break
            result.append(child)
            i += 1
        
        while i < len(children):
            child = children[i]
            result.append(child)
            i += 1
        
        return result
    
    def reverse_marker_annotation(self, children: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """marker_annotation: delete trailing added space."""
        if children and self._is_space(children[-1]):
            return children[:-1]
        return children
    
    # ==================== Main transformation method ====================
    
    def reverse_special_children(self, children: List[Dict[str, Any]], node_type: str) -> List[Dict[str, Any]]:
        """Dispatch to corresponding reverse transformation method based on node type."""
        
        dispatch = {
            "break_statement": self.reverse_break_statement,
            "return_statement": self.reverse_return_statement,
            "yield_statement": self.reverse_yield_statement,
            "throw_statement": self.reverse_throw_statement,
            "continue_statement": self.reverse_continue_statement,
            "catch_clause": self.reverse_catch_clause,
            "do_statement": self.reverse_do_statement,
            "enhanced_for_statement": self.reverse_enhanced_for_statement,
            "exports_module_directive": self.reverse_exports_module_directive,
            "for_statement": self.reverse_for_statement,
            "if_statement": self.reverse_if_statement,
            "while_statement": self.reverse_while_statement,
            "import_declaration": self.reverse_import_declaration,
            "instanceof_expression": self.reverse_instanceof_expression,
            "package_declaration": self.reverse_package_declaration,
            "requires_module_directive": self.reverse_requires_module_directive,
            "provides_module_directive": self.reverse_provides_module_directive,
            "opens_module_directive": self.reverse_opens_module_directive,
            "uses_module_directive": self.reverse_uses_module_directive,
            "switch_expression": self.reverse_switch_expression,
            "synchronized_statement": self.reverse_synchronized_statement,
            "marker_annotation": self.reverse_marker_annotation,
            "method_declaration": self.reverse_method_declaration,
        }
        
        # Type declaration nodes
        type_declaration_nodes = [
            "type_pattern", "record_pattern_component", "catch_formal_parameter",
            "resource", "field_declaration", "annotation_type_element_declaration",
            "constant_declaration", "formal_parameter", "receiver_parameter",
            "local_variable_declaration"
        ]
        
        if node_type in dispatch:
            return dispatch[node_type](children)
        elif node_type in type_declaration_nodes:
            return self.reverse_type_declarations(children)
        
        return children

    def detransform(self, node: Node, parent_type: Optional[str] = None) -> Dict[str, Any]:
        node_type = node.type
        
        # Handle line comments
        if node_type == 'line_comment':
            text = node.text.decode('utf-8') if node.text else ""
            if text.endswith('\n'):
                text = text[:-1]
            return {
                'type': node_type,
                'text': text,
                'transformed_text': text,
                'deleted': False,
                'children': []
            }

        # Leaf node handling
        if node.child_count == 0:
            node_text = node.text.decode('utf-8') if node.text else ""
            
            # Handle [|xxx|] format special markers
            if node_text.startswith('[|') and node_text.endswith('|]'):
                original_text = node_text[2:-2]
                
                special_mappings = {
                    'for_stmt': 'for',
                    'do_while': 'while',
                    'synchronized_stmt': 'synchronized',
                    'id': ''
                }
                
                if original_text in special_mappings:
                    original_text = special_mappings[original_text]
                
                return {
                    'type': original_text,
                    'text': original_text,
                    'transformed_text': original_text,
                    'deleted': False,
                    'children': []
                }
            
            # Reverse global replacement
            node_key = ("STRING", node_text)
            if node_key in self.config.reverse_global_changes:
                original = self.config.reverse_global_changes[node_key]
                return {
                    'type': original[1],
                    'text': original[1],
                    'transformed_text': original[1],
                    'deleted': False,
                    'children': []
                }
            
            return {
                'type': node_type,
                'text': node_text,
                'transformed_text': node_text,
                'deleted': False,
                'children': []
            }
        
        # Recursively process child nodes
        transformed_children = []
        for child in node.children:
            transformed_child = self.detransform(child, node_type)
            transformed_children.append(transformed_child)
        
        # Apply reverse transformation for specific node types
        transformed_children = self.reverse_special_children(transformed_children, node_type)
        
        return {
            'type': node_type,
            'text': None,
            'transformed_text': None,
            'deleted': False,
            'children': transformed_children
        }


class CodeGenerator:
    def __init__(self, indent_size: int = 4):
        self.indent_size = indent_size
        
        # Java modifiers that need space after them
        self.modifiers = {
            'public', 'private', 'protected', 
            'static', 'final', 'abstract', 
            'synchronized', 'native', 'strictfp',
            'volatile', 'transient', 'default',
            'sealed'
        }
        
        # Java keywords that need space after them
        self.keywords_need_space = {
            # Control flow
            'if', 'else', 'while', 'for', 'do', 'switch', 'case',
            'break', 'continue', 'return', 'throw', 'throws', 'yield',
            # Exception handling
            'try', 'catch', 'finally', 'assert',
            # Types and declarations
            'class', 'interface', 'enum', 'record',
            'extends', 'implements', 'instanceof', 'new',
            # Packages and modules
            'package', 'import',
            'module', 'open', 'opens', 'provides', 'requires', 'exports', 'to', 'with', 'uses',
            # Others
            'var', 'super', 'this', 'permits'
        }
        
        # Binary operators that need space before and after
        self.binary_operators = {
            '=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>=', '>>>=',
            '+', '-', '*', '/', '%', '&', '|', '^', '<<', '>>', '>>>',
            '==', '!=', '<', '>', '<=', '>=', '&&', '||',
            '?', ':'
        }
        
        # Symbols that need space after
        self.space_after = {','}
        
        # Symbols that don't need space before
        self.no_space_before = {',', ';', '.', '(', '[', ')', ']', '++', '--'}
        
        # Symbols that don't need space after
        self.no_space_after = {'.', '(', '[', '@'}
        
        # Block node types
        self.block_nodes = {
            'block', 'class_body', 'interface_body', 'enum_body',
            'annotation_type_body', 'switch_block', 'constructor_body'
        }
        
        # Primitive type keywords
        self.primitive_types = {
            'boolean', 'byte', 'char', 'short', 'int', 'long', 'float', 'double', 'void'
        }
        
        # Top-level nodes that need newline
        self.top_level_newline_nodes = {
            'import_declaration', 'package_declaration', 
            'class_declaration', 'interface_declaration', 'enum_declaration',
            'annotation_type_declaration', 'module_declaration'
        }
        
        # Literal node types (no space added inside)
        self.literal_nodes = {
            'string_literal', 'character_literal', 'text_block'
        }
        
        # Node types that need newline after
        self.newline_after_nodes = {
            'line_comment'
        }
        
        # Annotation node types (need space after)
        self.annotation_nodes = {
            'marker_annotation', 'annotation', 
            'element_value_annotation', 'normal_annotation'
            '@interface'
        }
    
    def _is_type_node(self, node_type: str) -> bool:
        """Check if node is a type node."""
        return (node_type.endswith('_type') or 
                node_type in {'type_identifier', 'generic_type', 'array_type', 
                             'scoped_type_identifier'} or
                node_type in self.primitive_types)
    
    def _needs_space_between(self, prev: str, prev_type: str, curr: str, curr_type: str) -> bool:
        """Check if space is needed between two tokens."""
        if not prev or not curr:
            return False
        
        # Modifiers need space after
        if prev in self.modifiers:
            return True
        
        # Type followed by variable-related node needs space
        if self._is_type_node(prev_type):
            # Check if curr is identifier or contains identifier node
            if (curr.isidentifier() or 
                curr_type in {'identifier', 'variable_declarator', 'variable_declarator_id', 
                             'formal_parameter', 'catch_formal_parameter'}):
                return True
            # Or curr's first char is letter/underscore (might be expanded variable name)
            if curr and (curr[0].isalpha() or curr[0] == '_'):
                return True
        
        # Comma needs space after
        if prev == ',':
            return True
        
        # Semicolon in for loop needs space after but no newline
        if prev == ';' and curr not in {'\n', ')'}:
            return True
        
        # Binary operators need space before and after
        if prev in self.binary_operators or curr in self.binary_operators:
            # But unary operators don't
            if curr in {'+', '-'} and prev in {'(', '[', ',', '=', 'return', 'throw'}:
                return False
            if curr == ':' and prev == 'case':
                return True
            if prev in self.binary_operators and curr not in self.no_space_before:
                return True
            if curr in self.binary_operators and prev not in self.no_space_after:
                return True
        
        # Keywords need space after
        if prev in self.keywords_need_space:
            if curr not in {'(', ';', '.'}:
                return True
        
        # Left paren: if preceded by keyword, needs space
        if curr == '(':
            if prev in self.keywords_need_space:
                return True
            # Method calls don't need space
            if prev.isidentifier() or prev.endswith(')') or prev.endswith(']'):
                return False
            return False
        
        # Right paren: if followed by left brace, needs space
        if prev == ')' and curr == '{':
            return True
        
        # else needs space before and after
        if curr == 'else' or prev == 'else':
            return True
        
        # Dot doesn't need space before or after
        if prev == '.' or curr == '.':
            return False
        
        # Brackets don't need space before or after
        if curr in {'[', ']'} or prev in {'[', ']'}:
            return False
        
        # Parentheses handling
        if curr == ')' or prev == '(':
            return False
        
        # No space after annotation symbol
        if prev == '@':
            return False
        
        # Increment/decrement operators
        if prev in {'++', '--'} or curr in {'++', '--'}:
            return False
        
        # Default: space between identifiers and between keywords
        if (prev.isidentifier() or prev.isalnum()) and (curr.isidentifier() or curr.isalnum()):
            return True
        
        return False
    
    def _get_indent(self, level: int) -> str:
        """Get indentation string."""
        return ' ' * (self.indent_size * level)
    
    def generate(self, transformed_tree: Dict[str, Any], indent_level: int = 0, last_token_info: dict = None) -> str:
        if transformed_tree.get('deleted'):
            return ""
        
        node_type = transformed_tree.get('type', '')
        
        # Track info about the last actually outputted token
        if last_token_info is None:
            last_token_info = {'text': None, 'type': None}
        
        # Leaf node - this is the real token, update last_token_info
        if not transformed_tree['children']:
            text = transformed_tree.get('transformed_text')
            if text:
                last_token_info['text'] = text
                last_token_info['type'] = node_type
                # line_comment needs newline after
                if node_type in self.newline_after_nodes and not text.endswith('\n'):
                    text = text + '\n'
            return text if text else ""
        
        result = []
        children = transformed_tree['children']
        
        # Literal nodes (string, char, etc.): concatenate directly without spaces
        if node_type in self.literal_nodes:
            for child in children:
                child_text = self.generate(child, indent_level, last_token_info)
                if child_text:
                    result.append(child_text)
            generated = ''.join(result)
            # Update last token info to the entire literal
            if generated:
                last_token_info['text'] = generated
                last_token_info['type'] = node_type
            return generated
        
        # Handle block nodes with newlines and indentation
        if node_type in self.block_nodes:
            for i, child in enumerate(children):
                child_type = child.get('type', '')
                child_text_raw = child.get('transformed_text') or child_type
                
                # Left brace
                if child_text_raw == '{':
                    result.append('{')
                    result.append('\n')
                    last_token_info['text'] = '{'
                    last_token_info['type'] = child_type
                # Right brace
                elif child_text_raw == '}':
                    result.append(self._get_indent(indent_level))
                    result.append('}')
                    result.append('\n')
                    last_token_info['text'] = '}'
                    last_token_info['type'] = child_type
                # Other child nodes
                else:
                    child_text = self.generate(child, indent_level + 1, last_token_info)
                    if child_text and child_text.strip():
                        # Add indentation
                        result.append(self._get_indent(indent_level + 1))
                        result.append(child_text.strip())
                        result.append('\n')
        else:
            # Non-block node, normal processing
            for i, child in enumerate(children):
                child_type = child.get('type', '')
                
                # Save current last_token_info for spacing decision
                prev_text = last_token_info['text']
                prev_type = last_token_info['type']
                
                # Recursively generate child nodes (updates last_token_info)
                child_text = self.generate(child, indent_level, last_token_info)
                
                if child_text:
                    # Check if space is needed between prev token and current token
                    if prev_text is not None and result:
                        # Get the first actual token after current child node generation
                        # If leaf node, child_text is the token
                        # If compound node, take the first non-empty char
                        curr_first_token = child_text.strip().split()[0] if child_text.strip() else ""
                        
                        # Skip empty strings and newlines
                        if prev_text and curr_first_token and prev_text != '\n' and curr_first_token != '\n':
                            if self._needs_space_between(prev_text, prev_type, curr_first_token, child_type):
                                result.append(' ')
                    
                    result.append(child_text)
        
        generated = ''.join(result)
        
        # Add newlines for certain nodes at top level (indent_level == 0)
        if indent_level == 0 and node_type in self.top_level_newline_nodes:
            if not generated.endswith('\n'):
                generated += '\n'
        
        # line_comment nodes need to ensure newline
        if node_type in self.newline_after_nodes and not generated.endswith('\n'):
            generated += '\n'
        
        # Add space after annotation nodes
        if node_type in self.annotation_nodes and generated and not generated.endswith((' ', '\n')):
            generated += ' '
        
        return generated


class Detranslator:
    def __init__(self, config_path: str = "exchangejava.json"):
        self.config = ConfigLoader(config_path)
        self.parser = CodeParser()
        self.generator = CodeGenerator()
    
    def detranslate(self, source_code: str) -> str:
        ast = self.parser.parse(source_code)
        
        detransformer = TreeDetransformer(self.config, source_code)
        detransformed_tree = detransformer.detransform(ast)
        
        original_code = self.generator.generate(detransformed_tree)
        
        return original_code


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Detranslate Java code back to original form')
    parser.add_argument('input_file', help='Input transformed Java file to detranslate')
    parser.add_argument('-o', '--output', help='Output file (default: stdout)')
    parser.add_argument('-c', '--config', default='exchangejava.json', 
                       help='Configuration file (default: exchangejava.json)')
    
    args = parser.parse_args()
    
    with open(args.input_file, 'r', encoding='utf-8') as f:
        source_code = f.read()
    
    detranslator = Detranslator(args.config)
    original_code = detranslator.detranslate(source_code)
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(original_code)
    else:
        print(original_code)


if __name__ == "__main__":
    main()
