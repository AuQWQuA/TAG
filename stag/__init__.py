"""
TAG (Token-Efficient Ambiguity-Free Grammar Transformation)

A framework for transforming programming language grammars into token-efficient
representations for Large Language Models while maintaining soundness.

Main Features:
- Grammar transformation for token efficiency
- Code translation/detranslation between original and transformed grammars
- Grammar analysis tools (LR(0) automaton, adjacency analysis, etc.)
- Support for Python and Java

Example Usage:
    # Python translation
    from stag.translate.python import Translator
    from stag.detranslate.python import CodeReverser
    
    translator = Translator()
    translated = translator.translate(python_code)
    
    # Java translation
    from stag.translate.java import Translator as JavaTranslator
    from stag.detranslate.java import Detranslator as JavaDetranslator
    
    translator = JavaTranslator()
    translated = translator.translate(java_code)
"""

__version__ = "1.0.0"
__author__ = "TAG Authors"

# Grammar types (always available)
from .grammar.types import (
    Grammar,
    RuleNode,
    SymbolNode,
    StringNode,
    PatternNode,
    BlankNode,
    SeqNode,
    ChoiceNode,
    RepeatNode,
    Repeat1Node,
    FieldNode,
    AliasNode,
    PrecNode,
    PrecLeftNode,
    PrecRightNode,
    PrecDynamicNode,
    TokenNode,
    ImmediateTokenNode,
    load_grammar_from_file,
    analyze_grammar,
)

# Translation modules (require tree_sitter - lazy import)
# These are imported when accessed, allowing the package to work
# without tree_sitter for grammar analysis tasks
def __getattr__(name):
    """Lazy import for translation modules that require tree_sitter."""
    if name == "PythonTranslator":
        from .translate import PythonTranslator
        return PythonTranslator
    elif name == "JavaTranslator":
        from .translate import JavaTranslator
        return JavaTranslator
    elif name == "PythonDetranslator":
        from .detranslate import PythonDetranslator
        return PythonDetranslator
    elif name == "JavaDetranslator":
        from .detranslate import JavaDetranslator
        return JavaDetranslator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    # Version
    "__version__",
    
    # Grammar types
    "Grammar",
    "RuleNode",
    "SymbolNode",
    "StringNode",
    "PatternNode",
    "BlankNode",
    "SeqNode",
    "ChoiceNode",
    "RepeatNode",
    "Repeat1Node",
    "FieldNode",
    "AliasNode",
    "PrecNode",
    "PrecLeftNode",
    "PrecRightNode",
    "PrecDynamicNode",
    "TokenNode",
    "ImmediateTokenNode",
    "load_grammar_from_file",
    "analyze_grammar",
    
    # Translators
    "PythonTranslator",
    "JavaTranslator",
    "PythonDetranslator",
    "JavaDetranslator",
]
