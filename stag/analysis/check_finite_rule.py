"""
Finite Rule Checker

Check if grammar rules have finite languages (finite number of possible strings).
"""

from ..grammar.types import *


def is_finite_rule(node) -> bool:
    """
    Determine if a grammar rule corresponds to only a finite number of texts.
    
    Returns:
        True: Finite
        False: Infinite
    """
    if node is None:
        return True
    
    node_type = node.type if hasattr(node, 'type') else type(node).__name__
    
    # STRING: Fixed string, 1 possibility
    if node_type == 'STRING':
        return True
    
    # BLANK: Empty string, 1 possibility
    if node_type == 'BLANK':
        return True
    
    # PATTERN: Regex, usually infinite possibilities
    # Unless it's a very simple fixed character class, but hard to determine accurately
    if node_type == 'PATTERN':
        # Simple check: if pattern is just single char selection like [abc], might be finite
        # But if has +, *, {n,} etc., definitely infinite
        pattern = node.value if hasattr(node, 'value') else str(node)
        # Simplified check: any PATTERN is considered infinite
        # More precise check would need regex parsing
        return False
    
    # CHOICE: If all options are finite, total is sum of each option
    if node_type == 'CHOICE':
        members = node.members if hasattr(node, 'members') else []
        return all(is_finite_rule(m) for m in members)
    
    # SEQ: If all members are finite, total is Cartesian product
    if node_type == 'SEQ':
        members = node.members if hasattr(node, 'members') else []
        return all(is_finite_rule(m) for m in members)
    
    # REPEAT: Zero or more repetitions, if content is non-empty, infinite possibilities
    if node_type == 'REPEAT':
        content = node.content if hasattr(node, 'content') else None
        # Only finite when content is empty or BLANK (just empty string)
        if content is None or (hasattr(content, 'type') and content.type == 'BLANK'):
            return True
        return False
    
    # REPEAT1: One or more repetitions, always infinite (unless content has only 1 possibility)
    if node_type == 'REPEAT1':
        content = node.content if hasattr(node, 'content') else None
        # REPEAT1 even if content has only 1 possibility, still just 1 (repeating same content)
        # But actually, if multiple repetitions allowed, infinite possibilities (different lengths)
        # So REPEAT1 is usually infinite
        return False
    
    # TOKEN, IMMEDIATE_TOKEN: Recursively check content
    if node_type in ['TOKEN', 'IMMEDIATE_TOKEN']:
        content = node.content if hasattr(node, 'content') else None
        return is_finite_rule(content)
    
    # PREC, PREC_LEFT, PREC_RIGHT, PREC_DYNAMIC: Recursively check content
    if node_type in ['PREC', 'PREC_LEFT', 'PREC_RIGHT', 'PREC_DYNAMIC']:
        content = node.content if hasattr(node, 'content') else None
        return is_finite_rule(content)
    
    # ALIAS: Recursively check content
    if node_type == 'ALIAS':
        content = node.content if hasattr(node, 'content') else None
        return is_finite_rule(content)
    
    # Other unknown types, conservatively assume infinite
    return False


def count_finite_texts(node, max_count=1000):
    """
    If rule is finite, count how many texts it can produce.
    If exceeds max_count or is infinite, returns None.
    """
    if not is_finite_rule(node):
        return None
    
    node_type = node.type if hasattr(node, 'type') else type(node).__name__
    
    if node_type == 'STRING':
        return 1
    
    if node_type == 'BLANK':
        return 1
    
    if node_type == 'CHOICE':
        members = node.members if hasattr(node, 'members') else []
        total = 0
        for m in members:
            count = count_finite_texts(m, max_count - total)
            if count is None or total + count > max_count:
                return None
            total += count
        return total
    
    if node_type == 'SEQ':
        members = node.members if hasattr(node, 'members') else []
        total = 1
        for m in members:
            count = count_finite_texts(m, max_count)
            if count is None or total * count > max_count:
                return None
            total *= count
        return total
    
    if node_type in ['TOKEN', 'IMMEDIATE_TOKEN', 'PREC', 'PREC_LEFT', 'PREC_RIGHT', 'PREC_DYNAMIC', 'ALIAS']:
        content = node.content if hasattr(node, 'content') else None
        return count_finite_texts(content, max_count)
    
    return None


def generate_finite_texts(node, max_count=1000):
    """
    If rule is finite, generate all possible texts.
    
    Returns:
        set[str]: Set of all possible strings
        None: If infinite rule or exceeds max_count
    """
    if not is_finite_rule(node):
        return None
    
    if node is None:
        return {''}
    
    node_type = node.type if hasattr(node, 'type') else type(node).__name__
    
    # STRING: Return its value
    if node_type == 'STRING':
        value = node.value if hasattr(node, 'value') else ''
        return {value}
    
    # BLANK: Return empty string
    if node_type == 'BLANK':
        return {''}
    
    # CHOICE: Return union of all branches
    if node_type == 'CHOICE':
        members = node.members if hasattr(node, 'members') else []
        result = set()
        for m in members:
            texts = generate_finite_texts(m, max_count)
            if texts is None or len(result) + len(texts) > max_count:
                return None
            result.update(texts)
        return result
    
    # SEQ: Return Cartesian product of all members
    if node_type == 'SEQ':
        members = node.members if hasattr(node, 'members') else []
        if not members:
            return {''}
        
        # Start from first member
        result = generate_finite_texts(members[0], max_count)
        if result is None:
            return None
        
        # Sequentially compute Cartesian product with following members
        for m in members[1:]:
            m_texts = generate_finite_texts(m, max_count)
            if m_texts is None:
                return None
            
            new_result = set()
            for r in result:
                for mt in m_texts:
                    combined = r + mt
                    if len(new_result) >= max_count:
                        return None
                    new_result.add(combined)
            result = new_result
        
        return result
    
    # TOKEN, IMMEDIATE_TOKEN: Recursively process content
    if node_type in ['TOKEN', 'IMMEDIATE_TOKEN']:
        content = node.content if hasattr(node, 'content') else None
        return generate_finite_texts(content, max_count)
    
    # PREC, PREC_LEFT, PREC_RIGHT, PREC_DYNAMIC: Recursively process content
    if node_type in ['PREC', 'PREC_LEFT', 'PREC_RIGHT', 'PREC_DYNAMIC']:
        content = node.content if hasattr(node, 'content') else None
        return generate_finite_texts(content, max_count)
    
    # ALIAS: Recursively process content
    if node_type == 'ALIAS':
        content = node.content if hasattr(node, 'content') else None
        return generate_finite_texts(content, max_count)
    
    return None


if __name__ == "__main__":
    # Test examples
    from ..grammar.types import StringNode, ChoiceNode, PatternNode, SeqNode, RepeatNode
    
    # Test 1: Single string (finite, 1)
    rule1 = StringNode(type='STRING', value='true')
    print(f"'true': finite={is_finite_rule(rule1)}, count={count_finite_texts(rule1)}")
    
    # Test 2: Choice (finite, 2)
    rule2 = ChoiceNode(type='CHOICE', members=[
        StringNode(type='STRING', value='float'),
        StringNode(type='STRING', value='double')
    ])
    print(f"'float'|'double': finite={is_finite_rule(rule2)}, count={count_finite_texts(rule2)}")
    
    # Test 3: Contains PATTERN (infinite)
    rule3 = PatternNode(type='PATTERN', value='[0-9]+')
    print(f"[0-9]+: finite={is_finite_rule(rule3)}, count={count_finite_texts(rule3)}")
    
    # Test 4: Contains REPEAT (infinite)
    rule4 = SeqNode(type='SEQ', members=[
        StringNode(type='STRING', value='0x'),
        RepeatNode(type='REPEAT', content=PatternNode(type='PATTERN', value='[0-9]'))
    ])
    print(f"'0x'[0-9]*: finite={is_finite_rule(rule4)}, count={count_finite_texts(rule4)}")
