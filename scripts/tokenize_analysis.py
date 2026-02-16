#!/usr/bin/env python3
"""
Token Count Analysis Script

Analyze token counts before and after TAG translation to measure
token efficiency improvements.

Usage:
    python tokenize_analysis.py [--language python|java] [input_files...]
    
Examples:
    python tokenize_analysis.py --language python *.py
    python tokenize_analysis.py --language java *.java
"""

import argparse
import json
import os
import sys
from typing import List, Tuple

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def get_tokenizer(tokenizer_name: str = "gpt2"):
    """Get tokenizer for token counting."""
    try:
        from transformers import AutoTokenizer
        return AutoTokenizer.from_pretrained(tokenizer_name)
    except ImportError:
        print("Error: transformers library required for token counting")
        print("Install with: pip install transformers")
        sys.exit(1)


def count_tokens(text: str, tokenizer) -> int:
    """Count tokens in text."""
    return len(tokenizer.encode(text))


def analyze_python_code(code: str, tokenizer) -> Tuple[int, int]:
    """
    Analyze Python code token counts.
    
    Returns:
        (original_tokens, translated_tokens)
    """
    from stag.translate.python import Translator
    
    translator = Translator()
    translated = translator.translate(code)
    
    original_tokens = count_tokens(code, tokenizer)
    translated_tokens = count_tokens(translated, tokenizer)
    
    return original_tokens, translated_tokens


def analyze_java_code(code: str, tokenizer) -> Tuple[int, int]:
    """
    Analyze Java code token counts.
    
    Returns:
        (original_tokens, translated_tokens)
    """
    from stag.translate.java import Translator
    
    translator = Translator()
    translated = translator.translate(code)
    
    original_tokens = count_tokens(code, tokenizer)
    translated_tokens = count_tokens(translated, tokenizer)
    
    return original_tokens, translated_tokens


def analyze_files(files: List[str], language: str, tokenizer_name: str = "gpt2"):
    """Analyze token counts for a list of files."""
    
    tokenizer = get_tokenizer(tokenizer_name)
    
    analyze_func = analyze_python_code if language == "python" else analyze_java_code
    
    results = []
    total_original = 0
    total_translated = 0
    
    print(f"\nAnalyzing {len(files)} {language} files with {tokenizer_name} tokenizer...")
    print("=" * 70)
    print(f"{'File':<40} {'Original':>10} {'Translated':>10} {'Reduction':>10}")
    print("-" * 70)
    
    for filepath in files:
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                code = f.read()
            
            original, translated = analyze_func(code, tokenizer)
            reduction = (1 - translated / original) * 100 if original > 0 else 0
            
            filename = os.path.basename(filepath)
            if len(filename) > 38:
                filename = filename[:35] + "..."
            
            print(f"{filename:<40} {original:>10} {translated:>10} {reduction:>9.1f}%")
            
            results.append({
                'file': filepath,
                'original_tokens': original,
                'translated_tokens': translated,
                'reduction_percent': reduction
            })
            
            total_original += original
            total_translated += translated
            
        except Exception as e:
            print(f"{os.path.basename(filepath):<40} ERROR: {str(e)[:30]}")
    
    # Print summary
    print("-" * 70)
    total_reduction = (1 - total_translated / total_original) * 100 if total_original > 0 else 0
    print(f"{'TOTAL':<40} {total_original:>10} {total_translated:>10} {total_reduction:>9.1f}%")
    print("=" * 70)
    
    return results


def analyze_sample_code(language: str, tokenizer_name: str = "gpt2"):
    """Analyze sample code if no files provided."""
    
    tokenizer = get_tokenizer(tokenizer_name)
    
    if language == "python":
        samples = [
            ("Simple function", '''
def hello(name):
    print(f"Hello, {name}!")
'''),
            ("Class definition", '''
class Person:
    def __init__(self, name, age):
        self.name = name
        self.age = age
    
    def greet(self):
        return f"Hello, I'm {self.name}"
'''),
            ("Control flow", '''
def process(items):
    result = []
    for item in items:
        if item > 0:
            result.append(item * 2)
        elif item < 0:
            result.append(item * -1)
        else:
            continue
    return result
'''),
        ]
        analyze_func = analyze_python_code
    else:
        samples = [
            ("Simple method", '''
public void hello(String name) {
    System.out.println("Hello, " + name + "!");
}
'''),
            ("Class definition", '''
public class Person {
    private String name;
    private int age;
    
    public Person(String name, int age) {
        this.name = name;
        this.age = age;
    }
    
    public String greet() {
        return "Hello, I'm " + this.name;
    }
}
'''),
            ("Control flow", '''
public List<Integer> process(List<Integer> items) {
    List<Integer> result = new ArrayList<>();
    for (int item : items) {
        if (item > 0) {
            result.add(item * 2);
        } else if (item < 0) {
            result.add(item * -1);
        } else {
            continue;
        }
    }
    return result;
}
'''),
        ]
        analyze_func = analyze_java_code
    
    print(f"\nAnalyzing sample {language} code with {tokenizer_name} tokenizer...")
    print("=" * 70)
    print(f"{'Sample':<30} {'Original':>12} {'Translated':>12} {'Reduction':>12}")
    print("-" * 70)
    
    total_original = 0
    total_translated = 0
    
    for name, code in samples:
        original, translated = analyze_func(code, tokenizer)
        reduction = (1 - translated / original) * 100 if original > 0 else 0
        
        print(f"{name:<30} {original:>12} {translated:>12} {reduction:>11.1f}%")
        
        total_original += original
        total_translated += translated
    
    print("-" * 70)
    total_reduction = (1 - total_translated / total_original) * 100 if total_original > 0 else 0
    print(f"{'TOTAL':<30} {total_original:>12} {total_translated:>12} {total_reduction:>11.1f}%")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="Analyze token counts with TAG translation"
    )
    parser.add_argument(
        "--language", "-l",
        choices=["python", "java"],
        default="python",
        help="Programming language (default: python)"
    )
    parser.add_argument(
        "--tokenizer", "-t",
        default="gpt2",
        help="Tokenizer to use (default: gpt2)"
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Input files to analyze"
    )
    
    args = parser.parse_args()
    
    if args.files:
        analyze_files(args.files, args.language, args.tokenizer)
    else:
        analyze_sample_code(args.language, args.tokenizer)


if __name__ == "__main__":
    main()
