#!/usr/bin/env python3
"""
Grammar Analysis Script

Analyze tree-sitter grammar files to extract information about terminals,
nonterminals, adjacency relationships, and more.

Usage:
    python analyze_grammar.py grammar.json [--output-prefix PREFIX]
"""

import argparse
import json
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stag.grammar.types import (
    load_grammar_from_file, 
    analyze_grammar, 
    SymbolNode
)
from stag.analysis.terminal_adjacency import (
    get_adjacency_matrix,
    export_adjacency_to_csv,
)
from stag.analysis.lexical_to_regex import lexical_rules_to_regex


def analyze_grammar_file(grammar_path: str, output_prefix: str = None):
    """
    Analyze a grammar file and print/export results.
    
    Args:
        grammar_path: Path to grammar.json file
        output_prefix: Prefix for output files (optional)
    """
    # Load grammar
    print(f"Loading grammar from: {grammar_path}")
    grammar = load_grammar_from_file(grammar_path)
    
    # Extract external symbols
    external_symbols = set()
    for ext_node in grammar.externals:
        if isinstance(ext_node, SymbolNode):
            external_symbols.add(ext_node.name)
    
    # Analyze grammar
    print("\nAnalyzing grammar...")
    analysis = analyze_grammar(grammar)
    
    # Extract rule categories
    lexical_rules = {rule: grammar.rules[rule] for rule in analysis['lexical_rules']}
    syntax_rules = {rule: grammar.rules[rule] for rule in analysis['syntax_rules']}
    symbol_terminals = analysis['symbol_terminals']
    terminals = analysis['terminals']
    nonterminals = analysis['nonterminals']
    
    # Print summary
    print("\n" + "=" * 60)
    print("Grammar Analysis Summary")
    print("=" * 60)
    print(f"Grammar name: {grammar.name}")
    print(f"Total rules: {len(grammar.rules)}")
    print(f"  - Lexical rules: {len(lexical_rules)}")
    print(f"  - Syntax rules: {len(syntax_rules)}")
    print(f"Total terminals: {len(terminals)}")
    print(f"Total nonterminals: {len(nonterminals)}")
    print(f"External symbols: {len(external_symbols)}")
    
    # Print lexical rules
    print("\n" + "-" * 60)
    print("Lexical Rules:")
    print("-" * 60)
    for rule_name in sorted(lexical_rules.keys()):
        print(f"  - {rule_name}")
    
    # Print syntax rules (first 20)
    print("\n" + "-" * 60)
    print(f"Syntax Rules (first 20 of {len(syntax_rules)}):")
    print("-" * 60)
    for rule_name in sorted(syntax_rules.keys())[:20]:
        print(f"  - {rule_name}")
    if len(syntax_rules) > 20:
        print(f"  ... and {len(syntax_rules) - 20} more")
    
    # Compute adjacency matrix
    print("\n" + "-" * 60)
    print("Computing terminal adjacency matrix...")
    print("-" * 60)
    adjacency = get_adjacency_matrix(syntax_rules, symbol_terminals)
    print(f"Adjacency pairs: {len(adjacency)}")
    
    # Export adjacency CSV if output prefix provided
    if output_prefix:
        csv_path = f"{output_prefix}_adjacency.csv"
        export_adjacency_to_csv(adjacency, terminals, csv_path)
        print(f"Exported adjacency matrix to: {csv_path}")
    
    # Convert lexical rules to regex
    print("\n" + "-" * 60)
    print("Lexical Rules as Regex Patterns:")
    print("-" * 60)
    regex_patterns = lexical_rules_to_regex(lexical_rules)
    for rule_name, pattern in sorted(regex_patterns.items())[:10]:
        print(f"  {rule_name:30s} -> {pattern[:50]}{'...' if len(pattern) > 50 else ''}")
    if len(regex_patterns) > 10:
        print(f"  ... and {len(regex_patterns) - 10} more")
    
    # Export regex patterns if output prefix provided
    if output_prefix:
        regex_path = f"{output_prefix}_regex.json"
        with open(regex_path, 'w', encoding='utf-8') as f:
            json.dump(regex_patterns, f, indent=2)
        print(f"Exported regex patterns to: {regex_path}")
    
    # Print external symbols
    if external_symbols:
        print("\n" + "-" * 60)
        print("External Symbols:")
        print("-" * 60)
        for sym in sorted(external_symbols):
            print(f"  - {sym}")
    
    return analysis


def main():
    parser = argparse.ArgumentParser(
        description="Analyze tree-sitter grammar files"
    )
    parser.add_argument(
        "grammar_path",
        help="Path to grammar.json file"
    )
    parser.add_argument(
        "--output-prefix", "-o",
        help="Prefix for output files (adjacency CSV, regex JSON)"
    )
    
    args = parser.parse_args()
    
    if not os.path.exists(args.grammar_path):
        print(f"Error: Grammar file not found: {args.grammar_path}")
        sys.exit(1)
    
    analyze_grammar_file(args.grammar_path, args.output_prefix)


if __name__ == "__main__":
    main()
