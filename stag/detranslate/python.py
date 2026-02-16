"""
Python code reverse translation module.

Converts code in the transformed grammar back to the original Python grammar.
Uses tree-sitter-python1 to parse the transformed code, then applies
grammar change rules to restore the original form.
"""

import json
import sys
import os
from typing import Dict, List, Optional, Any
from tree_sitter import Language, Parser, Node

# Add path for custom tree-sitter grammar bindings
_grammars_path = os.path.join(os.path.dirname(__file__), '..', '..', 'grammars', 'python_stag', 'bindings', 'python')
if _grammars_path not in sys.path:
    sys.path.insert(0, _grammars_path)

try:
    import tree_sitter_python1
except ImportError:
    tree_sitter_python1 = None

from ..utils.node_reverser import NodeChange, GrammarMatcher, load_changes_from_file
from ..grammar.types import load_grammar_from_file


class ReverseConfigLoader:
    """Load and reverse configuration."""
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.global_reverses = {}  # to_symbol -> from_symbol
        self._load_config()
    
    def _load_config(self):
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Reverse global_changes: map from to_symbol back to from_symbol
        for change in config.get('global_changes', []):
            from_sym = tuple(change['from_symbol'])
            to_sym = tuple(change['to_symbol'])
            self.global_reverses[to_sym] = from_sym


class CodeReverser:
    """Reverse translator that converts transformed code back to original form."""
    
    # Symbols that don't need space before
    NO_SPACE_BEFORE = {',', ':', ')', ']', '}', '.', ';'}
    # Symbols that don't need space after
    NO_SPACE_AFTER = {'(', '[', '{', '.'}
    # Tokens after which '(' or '[' don't need space (function calls, indexing)
    NO_SPACE_BEFORE_PAREN_AFTER = {')', ']', '}'}  # Identifiers handled specially in _reverse_node
    
    def __init__(self, 
                 config_path: str = "exchange.json",
                 original_grammar_path: str = "grammar.json",
                 modified_grammar_path: str = "newgrammar.json"):
        self.config = ReverseConfigLoader(config_path)
        
        if tree_sitter_python1 is None:
            raise ImportError("tree_sitter_python1 is not installed")
        
        self.parser = Parser(Language(tree_sitter_python1.language()))
        self.original_grammar_path = original_grammar_path
        self.modified_grammar_path = modified_grammar_path
        self.config_path = config_path
        
        # Load grammar and change config (load once)
        original_grammar = load_grammar_from_file(original_grammar_path)
        modified_grammar = load_grammar_from_file(modified_grammar_path)
        changes = load_changes_from_file(config_path)
        
        # Create GrammarMatcher (create once, reuse)
        self.matcher = GrammarMatcher(original_grammar, modified_grammar, changes)
        
        self.indent_level = 0  # Current indentation level
        self.indent_string = "    "  # 4 spaces per indent level
        self.need_indent = False  # Whether to output indent before next token
        self.need_space = False  # Whether to output space before next token
        self.last_token = None  # Last output token
    
    def _output_token(self, text: str) -> str:
        """
        Output a token, handling indentation and spacing automatically.
        Basic rule: add space between terminals on the same line, except for special symbols.
        """
        if not text:
            return ""
        
        result = []
        
        # Handle indentation
        if self.need_indent:
            result.append(self.indent_string * self.indent_level)
            self.need_indent = False
            self.need_space = False  # No space at line start
            self.last_token = None
        
        # Handle spacing (add space between terminals on same line)
        # But don't add space before certain symbols
        if self.need_space and text and not text.isspace():
            first_char = text.strip()[0] if text.strip() else ''
            
            # Special rule: if current is '(' or '[' and last token is identifier or ')' etc., no space
            if first_char in ('(', '['):
                if self.last_token and (self.last_token.isidentifier() or self.last_token in self.NO_SPACE_BEFORE_PAREN_AFTER):
                    pass  # No space
                elif first_char not in self.NO_SPACE_BEFORE:
                    result.append(' ')
            elif first_char not in self.NO_SPACE_BEFORE:
                result.append(' ')
        
        result.append(text)
        
        # Record last token (for next check)
        self.last_token = text.strip()
        
        # Set need_space for next output (unless current ends with special symbol)
        if text and not text.isspace():
            last_char = text.rstrip()[-1] if text.rstrip() else ''
            if last_char in self.NO_SPACE_AFTER:
                self.need_space = False
            else:
                self.need_space = True
        
        return ''.join(result)
    
    def parse(self, source_code: str) -> Node:
        """Parse transformed code."""
        if isinstance(source_code, str):
            source_bytes = source_code.encode('utf-8')
        else:
            source_bytes = source_code
        
        tree = self.parser.parse(source_bytes)
        return tree.root_node
    
    def reverse_translate(self, source_code: str) -> str:
        """Execute reverse translation."""
        # Reset state variables to avoid contamination across multiple calls
        self.indent_level = 0
        self.need_indent = False
        self.need_space = False
        self.last_token = None
        
        root = self.parse(source_code)
        reversed_code = self._reverse_node(root)
        return reversed_code
    
    def _reverse_node(self, node: Node) -> str:
        """Recursively process node, returning restored code."""
        node_type = node.type
        node_text = node.text.decode('utf-8') if node.text else ""
        
        # Special handling for comment
        if node_type == 'comment':
            text = node.text.decode('utf-8') if node.text else ""
            result = self._output_token(text)
            
            # translate.py adds '\n' after comment
            # But if next sibling is <newline>, that will handle the newline
            need_newline = True
            if node.parent:
                siblings = list(node.parent.children)
                try:
                    idx = siblings.index(node)
                    if idx + 1 < len(siblings):
                        next_sibling = siblings[idx + 1]
                        if next_sibling.type in ['<newline>', '<dedent>']:
                            need_newline = False
                except ValueError:
                    pass
            
            if need_newline:
                result += '\n'
                self.need_indent = True
                self.need_space = False
            
            return result
        
        # Special handling for string (literals not converted)
        if node_type == 'string':
            result = []
            
            # Handle prefix spacing and indentation (only before first char)
            prefix = ""
            if self.need_indent:
                prefix = self.indent_string * self.indent_level
                self.need_indent = False
                self.need_space = False
            elif self.need_space:
                if self.last_token and not (
                    self.last_token in self.NO_SPACE_AFTER or self.last_token in self.NO_SPACE_BEFORE_PAREN_AFTER):
                    prefix = " "
            
            result.append(prefix)
            
            # Save and disable auto-spacing inside string
            saved_need_space = self.need_space
            saved_need_indent = self.need_indent
            self.need_space = False
            self.need_indent = False
            
            # Process child nodes
            for child in node.children:
                child_type = child.type
                if child_type in ('string_start', 'string_content', 'string_end'):
                    text = child.text.decode('utf-8') if child.text else ""
                    result.append(text)
                elif child_type == 'interpolation':
                    child_text = self._reverse_node(child)
                    result.append(child_text)
                    self.need_space = False
                else:
                    child_text = self._reverse_node(child)
                    result.append(child_text)
            
            # Restore state and set need_space
            self.need_space = True
            self.need_indent = saved_need_indent
            full_text = ''.join(result[1:])  # Skip prefix
            if full_text:
                self.last_token = full_text[-1] if full_text[-1] in ('"', "'") else full_text.strip()[-1] if full_text.strip() else None
            
            return ''.join(result)

        # Special handling for special tokens
        if node_type == '<indent>':
            self.indent_level += 1
            self.need_indent = True
            self.need_space = False
            return "\n"
        elif node_type == '<dedent>':
            self.indent_level -= 1
            return ""
        elif node_type == '<newline>' or node_text == '<newline>':
            self.need_indent = True
            self.need_space = False
            return "\n"
        elif node_type == 'is not' or node_type == '<is not>':
            return self._output_token("is not")
        elif node_type == 'not in' or node_type == '<not in>':
            return self._output_token("not in")
        
        # Leaf node handling
        if node.child_count == 0:
            node_text = node.text.decode('utf-8') if node.text else ""
            
            # Try global reverse
            if node.is_named:
                node_key = ("SYMBOL", node_type)
            else:
                node_key = ("STRING", node_text)
            
            if node_key in self.config.global_reverses:
                reversed_text = self.config.global_reverses[node_key][1]
                return self._output_token(reversed_text)
            
            return self._output_token(node_text)
        
        # Non-leaf nodes: use matcher to match changes
        if node.is_named:
            # Special handling for concatenated_string
            if node_type == 'concatenated_string':
                result = []
                for i, child in enumerate(node.children):
                    if i > 0:
                        result.append(self._output_token(" "))
                    child_text = self._reverse_node(child)
                    result.append(child_text)
                return ''.join(result)
            
            # For named nodes, try to get changes
            try:
                changes = self.matcher.match_node_to_rule(node, node_type)
            except Exception as e:
                changes = []
            
            # Apply changes
            return self._apply_changes(node, changes)
        else:
            # Non-named nodes, process children directly
            result = []
            for child in node.children:
                child_text = self._reverse_node(child)
                result.append(child_text)
            return ''.join(result)
    
    def _apply_changes(self, node: Node, changes: List[NodeChange]) -> str:
        """Apply change list, returning restored code."""
        # Build change map: child_index -> NodeChange
        change_map = {}
        for change in changes:
            if change.child_index not in change_map:
                change_map[change.child_index] = []
            change_map[change.child_index].append(change)
        
        result = []
        children = list(node.children)
        i = 0
        
        while i <= len(children):
            # Check for insert operations
            if i in change_map:
                for change in change_map[i]:
                    if change.operation == 'insert':
                        result.append(self._output_token(change.content))
            
            if i >= len(children):
                break
            
            child = children[i]
            
            # Check for delete or replace operations
            if i in change_map:
                has_delete = False
                has_replace = False
                replacement = None
                
                for change in change_map[i]:
                    if change.operation == 'delete':
                        has_delete = True
                    elif change.operation == 'replace':
                        has_replace = True
                        replacement = change.content
                
                if has_delete:
                    i += 1
                    continue
                elif has_replace:
                    result.append(self._output_token(replacement))
                    i += 1
                    continue
            
            # Normal child processing
            child_text = self._reverse_node(child)
            result.append(child_text)
            i += 1
        
        return ''.join(result)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Reverse translate transformed Python code to original form')
    parser.add_argument('input_file', help='Input file (transformed code)')
    parser.add_argument('-o', '--output', help='Output file (default: stdout)')
    parser.add_argument('-c', '--config', default='exchange.json',
                       help='Config file (default: exchange.json)')
    parser.add_argument('-g', '--original-grammar', default='grammar.json',
                       help='Original grammar file (default: grammar.json)')
    parser.add_argument('-m', '--modified-grammar', default='newgrammar.json',
                       help='Modified grammar file (default: newgrammar.json)')
    
    args = parser.parse_args()
    
    with open(args.input_file, 'r', encoding='utf-8') as f:
        source_code = f.read()
    
    reverser = CodeReverser(
        config_path=args.config,
        original_grammar_path=args.original_grammar,
        modified_grammar_path=args.modified_grammar
    )
    
    reversed_code = reverser.reverse_translate(source_code)
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(reversed_code)
    else:
        print(reversed_code)


if __name__ == "__main__":
    main()
