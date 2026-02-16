#!/usr/bin/env python3
"""
TAG Grammar Transformation Script

Transform a programming language grammar into a token-efficient TAG variant.

Usage:
    # Transform Python grammar
    python transform_grammar.py -l python input_grammar.json -o output_grammar.json -e exchange.json
    
    # Transform Java grammar  
    python transform_grammar.py -l java input_grammar.json -o output_grammar.json -e exchange.json
    
    # Use default output names
    python transform_grammar.py -l python grammar.json
    # Creates: newgrammar.json and exchange.json

Examples:
    # Python: tree-sitter-pythonspace grammar
    python transform_grammar.py -l python data/python/grammar.json
    
    # Java: tree-sitter-java grammar
    python transform_grammar.py -l java data/java/grammar.json
"""

import argparse
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stag.transform import (
    PythonGrammarTransformer,
    JavaGrammarTransformer,
    transform_grammar,
)


def main():
    parser = argparse.ArgumentParser(
        description="TAG Grammar Transformer - Convert grammar to token-efficient variant",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s -l python grammar.json
  %(prog)s -l java grammar.json -o newgrammar.json -e exchange.json
  %(prog)s -l python grammar.json --verbose
        """
    )
    
    parser.add_argument(
        "input",
        help="Input grammar.json file path"
    )
    
    parser.add_argument(
        "-l", "--language",
        required=True,
        choices=["python", "java"],
        help="Programming language (python or java)"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Output transformed grammar file path (default: newgrammar.json)"
    )
    
    parser.add_argument(
        "-e", "--exchange",
        help="Output exchange configuration file path (default: exchange.json)"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Print detailed transformation progress"
    )
    
    args = parser.parse_args()
    
    # Validate input file
    if not os.path.exists(args.input):
        print(f"Error: Input file not found: {args.input}")
        sys.exit(1)
    
    # Determine output paths
    input_dir = os.path.dirname(args.input) or "."
    
    if args.output:
        output_grammar = args.output
    else:
        if args.language == "python":
            output_grammar = os.path.join(input_dir, "newgrammar.json")
        else:
            output_grammar = os.path.join(input_dir, "newgrammarjava.json")
    
    if args.exchange:
        output_exchange = args.exchange
    else:
        if args.language == "python":
            output_exchange = os.path.join(input_dir, "exchange.json")
        else:
            output_exchange = os.path.join(input_dir, "exchangejava.json")
    
    print(f"TAG Grammar Transformation")
    print(f"===========================")
    print(f"Input:    {args.input}")
    print(f"Language: {args.language}")
    print(f"Output:   {output_grammar}")
    print(f"Exchange: {output_exchange}")
    print()
    
    try:
        transform_grammar(
            args.input,
            args.language,
            output_grammar,
            output_exchange
        )
        
        print()
        print(f"Transformation complete!")
        print(f"  - Transformed grammar: {output_grammar}")
        print(f"  - Exchange config:     {output_exchange}")
        
    except Exception as e:
        print(f"\nError during transformation: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
