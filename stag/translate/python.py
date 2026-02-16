import json
import sys
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from tree_sitter import Language, Parser, Node
import tree_sitter_pythonspace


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
        self.parser = Parser(Language(tree_sitter_pythonspace.language()))
    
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
    
    def transform(self, node: Node, parent_type: Optional[str] = None) -> Dict[str, Any]:
        node_type = node.type
        is_named = node.is_named
        if node_type == 'comment':
            return {
                'type': node_type,
                'text': node.text.decode('utf-8') if node.text else "",
                'transformed_text': node.text.decode('utf-8') + '\n' if node.text else "",
                'deleted': False,
                'children': []
            }
            # return {
            #     'type': node_type,
            #     'text': node.text.decode('utf-8') if node.text else "",
            #     'transformed_text': "",
            #     'deleted': False,
            #     'children': []
            # }
        # if node_type == 'string':
        #     return {
        #         'type': node_type,
        #         'text': node.text.decode('utf-8') if node.text else "",
        #         'transformed_text': node.text.decode('utf-8') if node.text else "",
        #         'deleted': False,
        #         'children': []
        #     }
        if node_type == 'string_content':
            return {
                'type': node_type,
                'text': node.text.decode('utf-8') if node.text else "",
                'transformed_text': node.text.decode('utf-8') if node.text else "",
                'deleted': False,
                'children': []
            }
        if node_type in ['indent', 'dedent', 'newline', 'is not', 'not in']:
            return {
                'type': node_type,
                'text': "<" + node_type + ">",
                'transformed_text': "<" + node_type + ">",
                'deleted': False,
                'children': []
            }


        if node.child_count == 0:
            if is_named and node_type == 'block':
                return {
                    'type': node_type,
                    'text': "<" + node_type + ">",
                    'transformed_text': "<newline>",
                    'deleted': False,
                    'children': []
                }
            node_text = node.text.decode('utf-8') if node.text else ""
            
            rule_result = None
            if parent_type in self.config.specific_changes:
                rule_result = self._get_specific_rule(parent_type, node_type, is_named)
            
            if rule_result:
                operation, replacement = rule_result
                if operation == "delete":
                    return {
                        'type': node_type,
                        'text': node_text,
                        'transformed_text': None,
                        'deleted': True,
                        'children': []
                    }
                elif operation == "replace":
                    return {
                        'type': node_type,
                        'text': node_text,
                        'transformed_text': replacement,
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
            if len(transformed_children) > 0:
                if transformed_children[-1]['type'] == 'comment' and child.type == 'newline':
                    continue
            transformed_children.append(transformed_child)
            
        
        if is_named and node_type == 'block':
            if node.parent.type != 'match_statement':
                if node.children[-1].type == 'newline':
                    transformed_children.insert(0, {'type': 'indent', 'text': '<indent>', 'transformed_text': '<indent>', 'deleted': False, 'children': []})
                    transformed_children.append({'type': 'dedent', 'text': '<dedent>', 'transformed_text': '<dedent>', 'deleted': False, 'children': []})

        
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
    def __init__(self, config_path: str = "exchange.json"):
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
