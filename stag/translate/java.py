import json
import sys
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from tree_sitter import Language, Parser, Node
import tree_sitter_java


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
        self.specific_changes = {}
        self._load_config()
    
    def _load_config(self):
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        for change in config.get('global_changes', []):
            from_sym = tuple(change['from_symbol'])
            to_sym = tuple(change['to_symbol'])
            self.global_changes[from_sym] = to_sym
        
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
        self.parser = Parser(Language(tree_sitter_java.language()))
    
    def parse(self, source_code: str) -> Node:
        if isinstance(source_code, str):
            source_bytes = source_code.encode('utf-8')
        else:
            source_bytes = source_code
        
        tree = self.parser.parse(source_bytes)
        return tree.root_node


class PathTracker:
    @staticmethod
    def path_matches(current_path: List[Tuple[str, int]], rule_path: List[Tuple[str, int]]) -> bool:
        if len(rule_path) > len(current_path):
            return False
        
        for i, (rule_type, rule_idx) in enumerate(rule_path):
            path_idx = len(current_path) - len(rule_path) + i
            curr_type, curr_idx = current_path[path_idx]
            if rule_type != curr_type or rule_idx != curr_idx:
                return False
        
        return True


class RuleApplicator:
    def __init__(self, config: ConfigLoader):
        self.config = config
    
    def get_applicable_rule(self, node_type: str, current_path: List[Tuple[str, int]], 
                           node_text: str) -> Optional[Tuple[str, Optional[Tuple[str, str]]]]:
        specific_rules = self.config.specific_changes.get(node_type, [])
        
        for rule in specific_rules:
            if PathTracker.path_matches(current_path, rule.path):
                if rule.from_symbol and (rule.from_symbol[1] == node_text or 
                                        rule.from_symbol[0] == "SYMBOL"):
                    return (rule.operation, rule.to_symbol)
        
        node_key = ("STRING", node_text)
        if node_key in self.config.global_changes:
            return ("replace", self.config.global_changes[node_key])
        
        symbol_key = ("SYMBOL", node_type)
        if symbol_key in self.config.global_changes:
            return ("replace", self.config.global_changes[symbol_key])
        
        return None


class TreeTransformer:
    def __init__(self, config: ConfigLoader, source_code: str):
        self.config = config
        self.source_code = source_code.encode('utf-8') if isinstance(source_code, str) else source_code
    
    def _get_specific_rule(self, parent_type: str, child_type: str, child_is_named: bool) -> Optional[Tuple[str, Optional[str]]]:
        if parent_type not in self.config.specific_changes:
            return None
        
        for rule in self.config.specific_changes[parent_type]:
            if rule.from_symbol:
                symbol_type, symbol_value = rule.from_symbol
                
                if symbol_type == "STRING" and not child_is_named and child_type == symbol_value:
                    if rule.operation == "delete":
                        return ("delete", None)
                    elif rule.operation == "replace" and rule.to_symbol:
                        return ("replace", rule.to_symbol[1])
                
                elif symbol_type == "SYMBOL" and child_is_named and child_type == symbol_value:
                    if rule.operation == "delete":
                        return ("delete", None)
                    elif rule.operation == "replace" and rule.to_symbol:
                        return ("replace", rule.to_symbol[1])
        
        return None
    
    def delete_child(self, children: List[Dict[str, Any]], delete_str: str) -> List[Dict[str, Any]]:
        new_children = []
        for child in children:
            if child['type'] != delete_str:
                new_children.append(child)
            else:
                new_children.append({
                    'type': child['type'],
                    'text': child['text'],
                    'transformed_text': "",
                    'deleted': True,
                    'children': child['children']
                })
        return new_children
    def replace_child(self, children: List[Dict[str, Any]], replace_str: str, replace_with: str) -> List[Dict[str, Any]]:
        new_children = []
        for child in children:
            if child['type'] == replace_str:
                new_children.append({
                    'type': child['type'],
                    'text': child['text'],
                    'transformed_text': replace_with,
                    'deleted': False,
                    'children': child['children']
                })
            else:
                new_children.append(child)
        return new_children
    def add_child(self, children: List[Dict[str, Any]], add_str: str, add_after: str) -> List[Dict[str, Any]]:
        new_children = []
        for child in children:
            if add_after in child['type']:
                new_children.append(child)
                new_children.append({
                    'type': add_str,
                    'text': add_str,
                    'transformed_text': add_str,
                    'deleted': False,
                    'children': []
                })
            else:
                new_children.append(child)
        return new_children
    def inline_child(self, children: List[Dict[str, Any]], inline_str: str) -> List[Dict[str, Any]]:
        new_children = []
        for child in children:
            if inline_str in child['type']:
                new_children.extend(child['children'])
            else:
                new_children.append(child)
        return new_children
    def process_special_children(self, children: List[Dict[str, Any]], node_type: str) -> List[Dict[str, Any]]:
        return_children = []
        if node_type == "break_statement":
            return_children = self.replace_child(children, ";", " ")
        elif node_type == "return_statement":
            return_children = self.replace_child(children, ";", " ")
        elif node_type == "yield_statement":
            return_children = self.replace_child(children, ";", " ")
        elif node_type == "throw_statement":
            return_children = self.replace_child(children, ";", " ")
        elif node_type == "catch_clause":
            return_children = self.replace_child(children, "(", " ")
            return_children = self.delete_child(return_children, ")")
        elif node_type == "continue_statement":
            return_children = self.replace_child(children, ";", " ")
        elif node_type == "do_statement":
            return_children = self.inline_child(children, "parenthesized_expression")
            return_children = self.replace_child(return_children, "while", "[|do_while|]")
            return_children = self.delete_child(return_children, "(")
            return_children = self.delete_child(return_children, ")")
            return_children = self.replace_child(return_children, ";", " ")
        elif node_type == "enhanced_for_statement":
            return_children = self.delete_child(children, "(")
            return_children = self.add_child(return_children, " ", "type")
            return_children = self.replace_child(return_children, ":", " ")
            return_children = self.replace_child(return_children, ")", " ")
        elif node_type in ["type_pattern", "record_pattern_component", "catch_formal_parameter", "resource", "field_declaration", "annotation_type_element_declaration", "constant_declaration", "formal_parameter", "receiver_parameter", "local_variable_declaration"]:
            return_children = self.add_child(children, " ", "type")
        elif node_type == "method_declaration":
            return_children = []
            for child in children:
                if "type" in child['type'] and child['type'] != "type_parameters":
                    return_children.append(child)
                    return_children.append({
                        'type': " ",
                        'text': " ",
                        'transformed_text': " ",
                        'deleted': False,
                        'children': []
                    })
                else:
                    return_children.append(child)
            return return_children
        elif node_type == "exports_module_directive":
            return_children = self.delete_child(children, ";")
        elif node_type == "for_statement":
            return_children = self.replace_child(children, "for", "[|for_stmt|]")
            return_children = self.delete_child(return_children, "(")
            modified_child = None
            for child in return_children:
                if child['type'] == ";":
                    modified_child = child
                if child['type'] == ")":
                    break
            if modified_child:
                modified_child['transformed_text'] = " "
            return_children = self.replace_child(return_children, ")", " ")
        elif node_type == "if_statement":
            return_children = self.inline_child(children, "parenthesized_expression")
            return_children = self.delete_child(return_children, "(")
            return_children = self.replace_child(return_children, ")", " ")
        elif node_type == "while_statement":
            return_children = self.inline_child(children, "parenthesized_expression")
            return_children = self.delete_child(return_children, "(")
            return_children = self.replace_child(return_children, ")", " ")
        elif node_type == "import_declaration":
            return_children = self.replace_child(children, ";", " ")
        elif node_type == "instanceof_expression":
            return_children = []
            flag = False
            for child in children:
                if child['type'] == "instanceof":
                    flag = True
                if child['type'] == "identifier" and flag:
                    return_children.append({
                        'type': "[|id|]",
                        'text': "[|id|]",
                        'transformed_text': "[|id|]",
                        'deleted': False,
                        'children': []
                    })
                return_children.append(child)
        elif node_type == "package_declaration":
            return_children = self.replace_child(children, ";", " ")
        elif node_type == "requires_module_directive":
            return_children = self.delete_child(children, ";")
        elif node_type == "provides_module_directive":
            return_children = self.delete_child(children, ";")
        elif node_type == "opens_module_directive":
            return_children = self.delete_child(children, ";")
        elif node_type == "uses_module_directive":
            return_children = self.delete_child(children, ";")
        elif node_type == "switch_expression":
            return_children = self.inline_child(children, "parenthesized_expression")
            return_children = self.delete_child(return_children, "(")
            return_children = self.replace_child(return_children, ")", " ")
        elif node_type == "synchronized_statement":
            return_children = self.inline_child(children, "parenthesized_expression")
            return_children = self.delete_child(return_children, "(")
            return_children = self.replace_child(return_children, ")", " ")
        elif node_type == "marker_annotation":
            return_children = children + [{"type": " ", "text": " ", "transformed_text": " ", "deleted": False, "children": []}]
        else:
            return_children = children
        return return_children


    def transform(self, node: Node, parent_type: Optional[str] = None) -> Dict[str, Any]:
        node_type = node.type
        is_named = node.is_named
        if node_type == 'line_comment':
            return {
                'type': node_type,
                'text': node.text.decode('utf-8') if node.text else "",
                'transformed_text': "",
                'deleted': False,
                'children': []
            }            # return {
            #     'type': node_type,
            #     'text': node.text.decode('utf-8') if node.text else "",
            #     'transformed_text': node.text.decode('utf-8') + '\n' if node.text else "",
            #     'deleted': False,
            #     'children': []
            # }

        if node.child_count == 0:
            node_text = node.text.decode('utf-8') if node.text else ""
            
            if node.type in ["boolean_type", "void_type", "this", "super", "null", "true", "false", "underscore_pattern"]:
                return {
                    'type': node_type,
                    'text': node_text,
                    'transformed_text': "[|" + node_text + "|]",
                    'deleted': False,
                    'children': []
                }
            if is_named:
                node_key = ("SYMBOL", node_type)
            else:
                node_key = ("STRING", node_type)
            
            if node_key in self.config.global_changes:
                replacement_text = self.config.global_changes[node_key][1]
                return {
                    'type': node_type,
                    'text': node_text,
                    'transformed_text': replacement_text,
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
        

        
        transformed_children = []
        for child in node.children:
            transformed_child = self.transform(child, node_type)
            transformed_children.append(transformed_child)
        
        transformed_children = self.process_special_children(transformed_children, node_type)
        return {
            'type': node_type,
            'text': None,
            'transformed_text': None,
            'deleted': False,
            'children': transformed_children
        }


class CodeGenerator:
    def __init__(self):
        pass
    
    def generate(self, transformed_tree: Dict[str, Any]) -> str:
        if transformed_tree['deleted']:
            return ""
        
        if not transformed_tree['children']:
            text = transformed_tree.get('transformed_text')
            return text if text else ""
        
        result = []
        
        for child in transformed_tree['children']:
            child_text = self.generate(child)
            if child_text:
                result.append(child_text)
        
        return ''.join(result)


class Translator:
    def __init__(self, config_path: str = "exchangejava.json"):
        self.config = ConfigLoader(config_path)
        self.parser = CodeParser()
        self.generator = CodeGenerator()
    
    def translate(self, source_code: str) -> str:
        ast = self.parser.parse(source_code)
        
        transformer = TreeTransformer(self.config, source_code)
        transformed_tree = transformer.transform(ast)
        
        translated_code = self.generator.generate(transformed_tree)
        
        return translated_code


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Translate Python code using grammar transformation rules')
    parser.add_argument('input_file', help='Input Python file to translate')
    parser.add_argument('-o', '--output', help='Output file (default: stdout)')
    parser.add_argument('-c', '--config', default='exchange.json', 
                       help='Configuration file (default: exchange.json)')
    
    args = parser.parse_args()
    
    with open(args.input_file, 'r', encoding='utf-8') as f:
        source_code = f.read()
    
    translator = Translator(args.config)
    translated_code = translator.translate(source_code)
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(translated_code)
    else:
        print(translated_code)


if __name__ == "__main__":
    main()
