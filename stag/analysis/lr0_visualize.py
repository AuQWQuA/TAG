#!/usr/bin/env python3

"""
LR(0) Automaton Visualization Tool

Supports export to:
1. DOT format (Graphviz)
2. State transition tables
"""

from .lr0_automaton import LR0Automaton, Production, Symbol
from typing import TextIO


def escape_dot(s: str) -> str:
    """Escape DOT format string"""
    return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def format_symbol_short(sym: Symbol) -> str:
    """Format symbol in short form"""
    typ, val = sym
    if typ == 'SYMBOL':
        return val
    elif typ == 'STRING':
        return f'"{val}"'
    elif typ == 'PATTERN':
        return f'/{val}/'
    elif typ == 'BLANK':
        return 'ε'
    return f'{typ}({val})'


def item_to_string(item_id: int, productions: list) -> str:
    """Convert item to string"""
    from .lr0_automaton import Item
    
    if isinstance(item_id, Item):
        item = item_id
    else:
        return str(item_id)
    
    prod = productions[item.production_id]
    lhs_str = format_symbol_short(prod.lhs)
    
    rhs_parts = []
    for i, sym in enumerate(prod.rhs):
        if i == item.dot_position:
            rhs_parts.append("•")
        rhs_parts.append(format_symbol_short(sym))
    if item.dot_position == len(prod.rhs):
        rhs_parts.append("•")
    
    rhs_str = " ".join(rhs_parts) if rhs_parts else "•"
    return f"[{prod.id}] {lhs_str} → {rhs_str}"


def export_dot(automaton: LR0Automaton, output_file: str, max_items_per_state: int = 10):
    """Export to Graphviz DOT format"""
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('digraph LR0Automaton {\n')
        f.write('  rankdir=LR;\n')
        f.write('  node [shape=box, fontname="Courier New"];\n')
        f.write('  edge [fontname="Courier New"];\n\n')
        
        for state in automaton.states:
            items_sorted = sorted(state.items, 
                                key=lambda x: (x.production_id, x.dot_position))
            
            items_str = []
            for i, item in enumerate(items_sorted):
                if i >= max_items_per_state:
                    items_str.append(f"... ({len(state.items) - max_items_per_state} more)")
                    break
                item_str = item_to_string(item, automaton.productions)
                items_str.append(escape_dot(item_str))
            
            label = f"State {state.id}\\l" + "\\l".join(items_str) + "\\l"
            
            if state.id == automaton.start_state:
                f.write(f'  {state.id} [label="{label}", style=filled, fillcolor=lightgreen];\n')
            elif state.can_reach_accept:
                f.write(f'  {state.id} [label="{label}", style=filled, fillcolor=lightblue];\n')
            else:
                f.write(f'  {state.id} [label="{label}"];\n')
        
        f.write('\n')
        
        f.write(f'  start [shape=point];\n')
        f.write(f'  start -> {automaton.start_state};\n\n')
        
        for state in automaton.states:
            for symbol, next_state in sorted(state.transitions.items()):
                sym_str = escape_dot(format_symbol_short(symbol))
                f.write(f'  {state.id} -> {next_state} [label="{sym_str}"];\n')
        
        f.write('}\n')
    
    print(f"DOT file exported to: {output_file}")
    print(f"Generate image with: dot -Tpng {output_file} -o {output_file.replace('.dot', '.png')}")




def export_state_table(automaton: LR0Automaton, output_file: str):
    """Export state transition table"""
    all_symbols = set()
    for state in automaton.states:
        all_symbols.update(state.transitions.keys())
    
    terminals = sorted([s for s in all_symbols if s in automaton.terminals])
    nonterminals = sorted([s for s in all_symbols if s in automaton.nonterminals])
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("LR(0) State Transition Table\n")
        f.write("="*80 + "\n\n")
        
        header = ["State"]
        header.extend([format_symbol_short(s) for s in terminals])
        header.append("|")
        header.extend([format_symbol_short(s) for s in nonterminals])
        
        col_widths = [max(len(str(s.id)) for s in automaton.states) + 2]
        col_widths.extend([max(8, len(format_symbol_short(s)) + 2) for s in terminals])
        col_widths.append(3)
        col_widths.extend([max(8, len(format_symbol_short(s)) + 2) for s in nonterminals])
        
        header_line = "".join(h.ljust(w) for h, w in zip(header, col_widths))
        f.write(header_line + "\n")
        f.write("="*len(header_line) + "\n")
        
        for state in sorted(automaton.states, key=lambda s: s.id):
            row = [str(state.id)]
            
            for sym in terminals:
                if sym in state.transitions:
                    row.append(str(state.transitions[sym]))
                else:
                    row.append("-")
            
            row.append("|")
            
            for sym in nonterminals:
                if sym in state.transitions:
                    row.append(str(state.transitions[sym]))
                else:
                    row.append("-")
            
            row_line = "".join(r.ljust(w) for r, w in zip(row, col_widths))
            f.write(row_line + "\n")
        
        f.write("\n")
        f.write(f"Total states: {len(automaton.states)}\n")
        f.write(f"Total productions: {len(automaton.productions)}\n")
    
    print(f"State table exported to: {output_file}")
