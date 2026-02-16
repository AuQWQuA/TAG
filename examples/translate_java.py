#!/usr/bin/env python3
"""
Java Code Translation Example

Demonstrates how to use TAG to translate Java code to a token-efficient
representation and back to the original format.

Usage:
    python translate_java.py [input_file]
    
If no input file is provided, uses a built-in example.
"""

import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stag.translate.java import Translator
from stag.detranslate.java import Detranslator


def translate_example():
    """Demonstrate Java code translation with TAG."""
    
    # Initialize translator and detranslator
    translator = Translator()
    detranslator = Detranslator()
    
    # Example Java code
    example_code = '''
public class Calculator {
    private int value;
    
    public Calculator() {
        this.value = 0;
    }
    
    public Calculator(int initialValue) {
        this.value = initialValue;
    }
    
    public Calculator add(int x) {
        this.value += x;
        return this;
    }
    
    public Calculator subtract(int x) {
        this.value -= x;
        return this;
    }
    
    public Calculator multiply(int x) {
        this.value *= x;
        return this;
    }
    
    public int getValue() {
        return this.value;
    }
    
    public static int fibonacci(int n) {
        if (n <= 1) {
            return n;
        }
        int a = 0, b = 1;
        for (int i = 2; i <= n; i++) {
            int temp = a + b;
            a = b;
            b = temp;
        }
        return b;
    }
    
    public static void main(String[] args) {
        // Test Calculator
        Calculator calc = new Calculator(5);
        int result = calc.add(3).multiply(2).getValue();
        System.out.println("Calculator result: " + result);
        
        // Test Fibonacci
        for (int i = 0; i < 10; i++) {
            System.out.println("fib(" + i + ") = " + fibonacci(i));
        }
    }
}
'''
    
    # Check if input file was provided
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'r', encoding='utf-8') as f:
            example_code = f.read()
    
    print("=" * 60)
    print("Original Java Code:")
    print("=" * 60)
    print(example_code)
    
    # Translate to TAG representation
    print("\n" + "=" * 60)
    print("TAG-Translated Code (Token-Efficient):")
    print("=" * 60)
    translated = translator.translate(example_code)
    print(translated)
    
    # Translate back to original Java
    print("\n" + "=" * 60)
    print("Detranslated Code (Back to Java):")
    print("=" * 60)
    detranslated = detranslator.detranslate(translated)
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
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Hello, World!");
    }
}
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
