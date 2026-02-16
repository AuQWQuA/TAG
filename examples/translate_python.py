#!/usr/bin/env python3
"""
Python Code Translation Example

Demonstrates how to use TAG to translate Python code to a token-efficient
representation and back to the original format.

Usage:
    python translate_python.py [input_file]
    
If no input file is provided, uses a built-in example.
"""

import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stag.translate.python import Translator
from stag.detranslate.python import CodeReverser


def translate_example():
    """Demonstrate Python code translation with TAG."""
    
    # Initialize translator
    translator = Translator()
    
    # Initialize detranslator (reverser)
    # Paths are relative to the data directory
    data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'python')
    reverser = CodeReverser(
        config_path=os.path.join(data_dir, 'exchange.json'),
        original_grammar_path=os.path.join(data_dir, 'grammar.json'),
        modified_grammar_path=os.path.join(data_dir, 'newgrammar.json')
    )
    
    # Example Python code
    example_code = '''
def fibonacci(n):
    """Calculate the nth Fibonacci number."""
    if n <= 1:
        return n
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b


class Calculator:
    """A simple calculator class."""
    
    def __init__(self, value=0):
        self.value = value
    
    def add(self, x):
        self.value += x
        return self
    
    def multiply(self, x):
        self.value *= x
        return self


if __name__ == "__main__":
    # Test fibonacci
    for i in range(10):
        print(f"fib({i}) = {fibonacci(i)}")
    
    # Test calculator
    calc = Calculator(5)
    result = calc.add(3).multiply(2).value
    print(f"Result: {result}")
'''
    
    # Check if input file was provided
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'r', encoding='utf-8') as f:
            example_code = f.read()
    
    print("=" * 60)
    print("Original Python Code:")
    print("=" * 60)
    print(example_code)
    
    # Translate to TAG representation
    print("\n" + "=" * 60)
    print("TAG-Translated Code (Token-Efficient):")
    print("=" * 60)
    translated = translator.translate(example_code)
    print(translated)
    
    # Translate back to original Python
    print("\n" + "=" * 60)
    print("Detranslated Code (Back to Python):")
    print("=" * 60)
    detranslated = reverser.reverse_translate(translated)
    print(detranslated)
    
    # Verify round-trip
    print("\n" + "=" * 60)
    print("Verification:")
    print("=" * 60)
    retranslated = translator.translate(detranslated)
    if retranslated == translated:
        print("SUCCESS: Round-trip translation verified!")
    else:
        print("WARNING: Round-trip translation differs")
        print("This may be due to formatting differences")


def count_tokens(text: str, tokenizer_name: str = "gpt2") -> int:
    """
    Count tokens in text using a specified tokenizer.
    
    Args:
        text: Text to tokenize
        tokenizer_name: Name of the tokenizer (default: gpt2)
        
    Returns:
        Number of tokens
    """
    try:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(tokenizer_name)
        return len(tokenizer.encode(text))
    except ImportError:
        print("Note: Install transformers for token counting: pip install transformers")
        return -1


def compare_token_counts():
    """Compare token counts between original and translated code."""
    
    translator = Translator()
    
    example_code = '''
def hello_world():
    print("Hello, World!")

if __name__ == "__main__":
    hello_world()
'''
    
    translated = translator.translate(example_code)
    
    original_tokens = count_tokens(example_code)
    translated_tokens = count_tokens(translated)
    
    if original_tokens > 0 and translated_tokens > 0:
        reduction = (1 - translated_tokens / original_tokens) * 100
        print(f"\nToken Count Comparison (GPT-2 tokenizer):")
        print(f"  Original:   {original_tokens} tokens")
        print(f"  Translated: {translated_tokens} tokens")
        print(f"  Reduction:  {reduction:.1f}%")


if __name__ == "__main__":
    translate_example()
    compare_token_counts()
