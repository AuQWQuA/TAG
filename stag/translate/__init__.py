"""
TAG Translation Module

Translators for converting code to TAG token-efficient representation.
"""

from .python import Translator as PythonTranslator
from .java import Translator as JavaTranslator

__all__ = [
    "PythonTranslator",
    "JavaTranslator",
]
