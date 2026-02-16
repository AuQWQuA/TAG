"""
Regex Intersection Detection

Determine if two symbol concatenations can be matched by a regex pattern
by constructing finite state automata and computing intersections.

Dependencies:
    pip install greenery regex

Example usage:
    from stag.analysis.regex_intersection import can_match
    
    # string + string
    result = can_match("if", "x", r"[a-z]+")  # True
    
    # string + regex
    result = can_match("True", r"[0-9]+", r"[A-Za-z0-9]+", is_part2_regex=True)
    
    # regex + regex
    result = can_match(r"[a-z]+", r"[0-9]+", r"[a-z0-9]+", True, True)
"""

import re
from typing import Tuple


def _normalize_input(part: str, is_regex: bool) -> str:
    """
    Normalize input: strings need escaping, regex stays as-is.
    
    Args:
        part: Input string or regex
        is_regex: Whether it's a regex expression
        
    Returns:
        Normalized regex string
    """
    if is_regex:
        return part
    else:
        return re.escape(part)


def _has_unicode_properties(regex_pattern: str) -> bool:
    """
    Check if regex contains Unicode property classes \\p{...}
    
    Args:
        regex_pattern: Regex string
        
    Returns:
        Whether it contains Unicode property classes
    """
    return r'\p{' in regex_pattern or r'\P{' in regex_pattern


def _simplify_unicode_properties(regex_pattern: str) -> str:
    """
    Simplify Unicode property classes to basic character classes (approximate replacement).
    
    This is a simplified handling that may not be completely accurate but works for common cases.
    Specially handles Unicode property classes inside character classes to avoid nesting.
    
    Args:
        regex_pattern: Regex containing Unicode property classes
        
    Returns:
        Simplified regex
    """
    import re as stdlib_re
    
    property_to_chars = {
        r'\p{XID_Start}': r'a-zA-Z_',
        r'\p{XID_Continue}': r'a-zA-Z0-9_',
        r'\p{L}': r'a-zA-Z',
        r'\p{N}': r'0-9',
        r'\p{Nd}': r'0-9',
    }
    
    result = regex_pattern
    
    for prop, chars in property_to_chars.items():
        escaped_prop = stdlib_re.escape(prop)
        
        def replace_in_charclass(match):
            full_match = match.group(0)
            if prop in full_match:
                return full_match.replace(prop, chars)
            return full_match
        
        result = stdlib_re.sub(r'\[[^\]]*' + escaped_prop + r'[^\]]*\]', 
                              replace_in_charclass, result)
        
        result = result.replace(prop, f'[{chars}]')
    
    return result


def _convert_unicode_escapes(regex_pattern: str) -> str:
    """
    Convert \\uXXXX and \\UXXXXXXXX Unicode escape sequences to actual characters.
    
    Args:
        regex_pattern: Regex string
        
    Returns:
        Converted regex
    """
    import re as stdlib_re
    
    def replace_unicode_escape(match):
        hex_digits = match.group(1)
        try:
            char = chr(int(hex_digits, 16))
            # If it's a regex special character, escape it
            if char in r'\.[]{}()*+?^$|':
                return '\\' + char
            return char
        except (ValueError, OverflowError):
            return match.group(0)  # Keep as-is
    
    # Match \uXXXX (4 hex digits)
    result = stdlib_re.sub(r'\\u([0-9A-Fa-f]{4})', replace_unicode_escape, regex_pattern)
    # Match \UXXXXXXXX (8 hex digits)
    result = stdlib_re.sub(r'\\U([0-9A-Fa-f]{8})', replace_unicode_escape, result)
    
    return result


def _normalize_for_greenery(regex_pattern: str) -> str:
    """
    Normalize regex to be compatible with greenery library.
    
    greenery doesn't support some unnecessary escapes, e.g., \\# should be #
    Also doesn't support \\uXXXX Unicode escapes, need to convert to actual chars.
    
    Args:
        regex_pattern: Regex string
        
    Returns:
        Normalized regex
    """
    import re as stdlib_re
    
    # First convert Unicode escape sequences
    result = _convert_unicode_escapes(regex_pattern)
    
    unnecessary_escapes = ['#', '!', '@', '%', '&', '=', ':', ';', ',', '~', '`']
    
    for char in unnecessary_escapes:
        result = result.replace(f'\\{char}', char)
    
    return result


def _check_intersection_greenery(concat_regex: str, target_regex: str) -> bool:
    """
    Use greenery library to compute intersection of two regex.
    
    Args:
        concat_regex: Concatenated regex
        target_regex: Target regex
        
    Returns:
        Whether intersection is non-empty
        
    Raises:
        ImportError: greenery library not installed
        Exception: Regex parsing failed
    """
    try:
        from greenery import parse
    except ImportError:
        raise ImportError(
            "The greenery library is required for automaton intersection:\n"
            "    pip install greenery"
        )
    
    try:
        normalized_concat = _normalize_for_greenery(concat_regex)
        normalized_target = _normalize_for_greenery(target_regex)
        
        fsm_concat = parse(normalized_concat).to_fsm()
        fsm_target = parse(normalized_target).to_fsm()
        
        intersection = fsm_concat & fsm_target
        
        return not intersection.empty()
        
    except Exception as e:
        raise Exception(f"Regex parsing failed: {e}\n"
                       f"  concat_regex: {concat_regex}\n"
                       f"  normalized: {_normalize_for_greenery(concat_regex)}\n"
                       f"  target_regex: {target_regex}\n"
                       f"  normalized: {_normalize_for_greenery(target_regex)}")


def _check_intersection_regex_sampling(concat_regex: str, target_regex: str, 
                                       max_samples: int = 300) -> bool:
    """
    Use sampling to determine if intersection may exist.
    
    This is an auxiliary method for handling cases with Unicode property classes.
    Generates samples and tests if both patterns match.
    
    Note: This is not exact intersection computation, may have false positives/negatives.
    
    Args:
        concat_regex: Concatenated regex
        target_regex: Target regex
        max_samples: Maximum number of samples
        
    Returns:
        Whether intersection may exist
    """
    import re as stdlib_re
    import string as string_module
    
    # Try to use regex library first (supports Unicode properties)
    try:
        import regex as re_module
    except ImportError:
        # Fall back to standard re with simplified patterns
        re_module = stdlib_re
        # Simplify Unicode property classes for standard re
        concat_regex = _simplify_unicode_properties(concat_regex)
        target_regex = _simplify_unicode_properties(target_regex)
    
    try:
        concat_pattern = re_module.compile(concat_regex)
        target_pattern = re_module.compile(target_regex)
        
        test_strings = []
        
        # Common test cases - include many keyword+letter combinations for conflict detection
        test_strings.extend([
            'a', 'ab', 'abc', 'xyz', 'test',
            '0', '1', '123', '999',
            'a0', '0a', 'a1b2c3',
            '_', '__', '_test', 'test_', '_x', '_a', '_0', '__x',
            'A', 'ABC', 'Test', 'CamelCase',
            'True', 'False', 'None', 'Truex', 'Falsex', 'Nonex',
            # Python keywords + letter combinations
            'if', 'ifx', 'ifa', 'ifelse', 'if0', 'ifdef',
            'for', 'forx', 'fora', 'form', 'force',
            'while', 'whilex', 'whilea',
            'except', 'exceptx', 'excepta',
            'as', 'asx', 'asa', 'ask', 'asn',
            'or', 'orx', 'ora', 'ord', 'org',
            'else', 'elsex', 'elsif', 'elseif',
            'with', 'withx', 'within', 'without',
            'not', 'notx', 'nota', 'note', 'notify',
            'and', 'andx', 'anda', 'android',
            'def', 'defx', 'defa', 'define', 'default',
            'class', 'classx', 'classa', 'classify',
            'import', 'importx', 'importa', 'imports',
            'from', 'fromx', 'froma',
            'return', 'returnx', 'returns',
            'global', 'globalx', 'globala', 'globals',
            'nonlocal', 'nonlocalx',
            'raise', 'raisex', 'raises',
            'try', 'tryx', 'trya',
            'finally', 'finallyx',
            'yield', 'yieldx', 'yields',
            'pass', 'passx', 'password',
            'break', 'breakx', 'breaks',
            'continue', 'continuex', 'continues',
            'del', 'delx', 'dela', 'delete',
            'in', 'inx', 'ina', 'int', 'into', 'index',
            'is', 'isx', 'isa', 'isinstance',
            'lambda', 'lambdax',
            'match', 'matchx', 'matches',
            'case', 'casex', 'cases',
            'assert', 'assertx', 'asserts',
            '__future__', '__future__x',
            # More Python keywords
            'async', 'asyncx', 'asyncio', 'asyncdef', 'asyncfor', 'asyncwith',
            'await', 'awaitx', 'awaited',
            'print', 'printx', 'printer', 'printf',
            'exec', 'execx', 'execute',
            'type', 'typex', 'types', 'typeof',
            'elif', 'elifx', 'elifa',
            # Special identifiers
            '_x', '__x', '___', '_a', '_0', '__init__', '__name__',
            '__future__', '__future__x', '__future__import',
            # Underscore + keyword combinations
            '_if', '_as', '_or', '_in', '_for', '_with', '_not', '_and',
            'case_', 'match_', 'import_',
        ])
        
        # Generate more test strings
        for char in string_module.ascii_lowercase + string_module.ascii_uppercase + string_module.digits + '_':
            for length in range(1, 4):
                test_strings.append(char * length)
        
        for s1 in ['', 'a', 'ab', 'True', '123', '_', 'if', 'for']:
            for s2 in ['', 'a', 'ab', 'True', '123', '_', 'x', '0']:
                test_strings.append(s1 + s2)
        
        # Prioritize common test cases (first ones added) to not get truncated
        # Use dict.fromkeys to preserve order while removing duplicates
        test_strings = list(dict.fromkeys(test_strings))[:max_samples]
        
        for test_str in test_strings:
            try:
                if concat_pattern.fullmatch(test_str) and target_pattern.fullmatch(test_str):
                    return True
            except:
                continue
        
        return False
        
    except Exception as e:
        raise Exception(f"Regex sampling check failed: {e}")


def can_match(
    part1: str, 
    part2: str, 
    target_regex: str,
    is_part1_regex: bool = False,
    is_part2_regex: bool = False
) -> bool:
    """
    Determine if part1 + part2 concatenation can be matched by target_regex.
    
    Uses finite state automaton construction and intersection for precise determination.
    
    Args:
        part1: First part (string or regex)
        part2: Second part (string or regex)
        target_regex: Target regex
        is_part1_regex: Whether part1 is a regex
        is_part2_regex: Whether part2 is a regex
        
    Returns:
        Whether there exists a string that matches both part1+part2 and target_regex
        
    Example:
        >>> can_match("if", "x", r"[a-z]+")
        True
        
        >>> can_match("123", "abc", r"\\d+")
        False
        
        >>> can_match("True", r"[0-9]+", r"[A-Za-z0-9]+", is_part2_regex=True)
        True
        
        >>> can_match(r"[a-z]+", r"[0-9]+", r"[a-z0-9]+", True, True)
        True
        
    Note:
        - For regex containing Unicode property classes (\\p{...}), simplified handling is used
        - Does not support backreferences, assertions, and other advanced features
    """
    norm_part1 = _normalize_input(part1, is_part1_regex)
    norm_part2 = _normalize_input(part2, is_part2_regex)
    
    concat_regex = norm_part1 + norm_part2
    
    has_unicode_in_concat = _has_unicode_properties(concat_regex)
    has_unicode_in_target = _has_unicode_properties(target_regex)
    
    if has_unicode_in_concat or has_unicode_in_target:
        simplified_concat = _simplify_unicode_properties(concat_regex)
        simplified_target = _simplify_unicode_properties(target_regex)
        
        try:
            greenery_result = _check_intersection_greenery(simplified_concat, simplified_target)
        except:
            greenery_result = None
        
        try:
            sampling_result = _check_intersection_regex_sampling(concat_regex, target_regex)
        except:
            sampling_result = None
        
        if greenery_result is not None and sampling_result is not None:
            return greenery_result or sampling_result
        elif greenery_result is not None:
            return greenery_result
        elif sampling_result is not None:
            return sampling_result
        else:
            raise Exception("Cannot determine intersection (both greenery and regex sampling failed)")
    
    else:
        # Try greenery first, fall back to sampling if unavailable
        try:
            return _check_intersection_greenery(concat_regex, target_regex)
        except:
            # Greenery not available or failed, try sampling
            try:
                return _check_intersection_regex_sampling(concat_regex, target_regex)
            except:
                raise Exception("Cannot determine intersection (both greenery and regex sampling failed)")


if __name__ == "__main__":
    print("Regex intersection test\n")
    
    test_cases = [
        ("if", "x", r"[a-z]+", False, False, "String concat 'ifx' vs [a-z]+"),
        ("123", "abc", r"\d+", False, False, "String concat '123abc' vs \\d+"),
        ("True", "False", r"[A-Z][a-z]+", False, False, "String concat 'TrueFalse' vs [A-Z][a-z]+"),
        ("True", "", r"True", False, False, "String 'True' vs True"),
        ("", "123", r"\d+", False, False, "String '123' vs \\d+"),
        (r"[a-z]+", r"[0-9]+", r"[a-z0-9]+", True, True, "Regex concat [a-z]+[0-9]+ vs [a-z0-9]+"),
        (r"[a-z]", r"[0-9]", r"[a-z][0-9]", True, True, "Regex concat [a-z][0-9] vs [a-z][0-9]"),
        ("if", r"[0-9]+", r"[a-z]+[0-9]+", False, True, "Mixed 'if'+[0-9]+ vs [a-z]+[0-9]+"),
    ]
    
    for part1, part2, target, is_r1, is_r2, desc in test_cases:
        try:
            result = can_match(part1, part2, target, is_r1, is_r2)
            print(f"OK {desc}")
            print(f"  part1={repr(part1)} (regex={is_r1})")
            print(f"  part2={repr(part2)} (regex={is_r2})")
            print(f"  target={repr(target)}")
            print(f"  Result: {result}\n")
        except Exception as e:
            print(f"FAIL {desc}")
            print(f"  Error: {e}\n")
