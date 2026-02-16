"""
TAG Analysis Module

Grammar analysis utilities for TAG transformation.
"""

from .lr0_automaton import (
    LR0Automaton,
    Production,
    Item,
    State,
    GrammarNormalizer,
    LR0Builder,
    build_lr0_automaton,
    print_automaton,
    print_automaton_compact,
    get_terminals_from_marked_states,
    get_terminals_with_marked_states,
    print_state_items,
)

from .terminal_adjacency import (
    is_terminal_symbol,
    compute_nullable,
    is_nullable_node,
    compute_first_sets,
    get_first_set_from_node,
    compute_last_sets,
    get_last_set_from_node,
    analyze_terminal_adjacency,
    analyze_adjacency_in_node,
    get_adjacency_matrix,
    format_path,
    format_terminal,
    export_adjacency_to_csv,
    find_rules_producing_adjacency,
    check_node_produces_adjacency,
)

from .terminal_analyzer import (
    contains_terminal,
    find_unique_terminals,
    get_first_terminals,
    find_unique_begin_terminals,
)

from .lexical_to_regex import (
    is_blank,
    rule_to_regex,
    lexical_rules_to_regex,
    compile_lexical_rules,
)

from .regex_intersection import (
    can_match,
)

from .check_finite_rule import (
    is_finite_rule,
    count_finite_texts,
    generate_finite_texts,
)

from .unique_prefix_finder import (
    extract_prefix_strings,
    extract_mandatory_prefix_strings,
    find_unique_prefix_rules,
    find_unique_prefix_rules_with_details,
    delete_terminal_at_path,
    replace_terminal_at_path,
    find_rules_with_consecutive_angle_bracket_strings,
    merge_consecutive_angle_bracket_strings,
)

from .unique_symbol_finder import (
    find_unique_symbol_after_terminal,
    compute_follow_set,
    compute_prefix_last_set,
)

from .lr0_visualize import (
    export_dot,
    export_state_table,
    format_symbol_short,
    item_to_string,
)


__all__ = [
    # LR0 Automaton
    'LR0Automaton',
    'Production',
    'Item',
    'State',
    'GrammarNormalizer',
    'LR0Builder',
    'build_lr0_automaton',
    'print_automaton',
    'print_automaton_compact',
    'get_terminals_from_marked_states',
    'get_terminals_with_marked_states',
    'print_state_items',
    
    # Terminal Adjacency
    'is_terminal_symbol',
    'compute_nullable',
    'is_nullable_node',
    'compute_first_sets',
    'get_first_set_from_node',
    'compute_last_sets',
    'get_last_set_from_node',
    'analyze_terminal_adjacency',
    'analyze_adjacency_in_node',
    'get_adjacency_matrix',
    'format_path',
    'format_terminal',
    'export_adjacency_to_csv',
    'find_rules_producing_adjacency',
    'check_node_produces_adjacency',
    
    # Terminal Analyzer
    'contains_terminal',
    'find_unique_terminals',
    'get_first_terminals',
    'find_unique_begin_terminals',
    
    # Lexical to Regex
    'is_blank',
    'rule_to_regex',
    'lexical_rules_to_regex',
    'compile_lexical_rules',
    
    # Regex Intersection
    'can_match',
    
    # Finite Rule Check
    'is_finite_rule',
    'count_finite_texts',
    'generate_finite_texts',
    
    # Unique Prefix Finder
    'extract_prefix_strings',
    'extract_mandatory_prefix_strings',
    'find_unique_prefix_rules',
    'find_unique_prefix_rules_with_details',
    'delete_terminal_at_path',
    'replace_terminal_at_path',
    'find_rules_with_consecutive_angle_bracket_strings',
    'merge_consecutive_angle_bracket_strings',
    
    # Unique Symbol Finder
    'find_unique_symbol_after_terminal',
    'compute_follow_set',
    'compute_prefix_last_set',
    
    # Visualization
    'export_dot',
    'export_state_table',
    'format_symbol_short',
    'item_to_string',
]
