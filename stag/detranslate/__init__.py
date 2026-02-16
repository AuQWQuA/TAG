"""
TAG Detranslation Module

Detranslators for converting TAG representation back to original code format.
"""

from .python import CodeReverser as PythonDetranslator
from .java import Detranslator as JavaDetranslator

__all__ = [
    "PythonDetranslator",
    "JavaDetranslator",
]
