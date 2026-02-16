"""
LR(0) Automaton Construction

Build LR(0) automaton from grammar rules for conflict analysis.
"""

from dataclasses import dataclass, field
from typing import Tuple, List, Set, Dict, Optional
from ..grammar.types import (
    RuleNode, SymbolNode, StringNode, BlankNode, PatternNode,
    RepeatNode, Repeat1Node, ChoiceNode, SeqNode, FieldNode,
    AliasNode, PrecNode, PrecDynamicNode, PrecLeftNode, PrecRightNode,
    TokenNode, ImmediateTokenNode, Grammar
)


Symbol = Tuple[str, str]


@dataclass
class Production:
    id: int
    lhs: Symbol
    rhs: List[Symbol]
    origin: str = ""
    
    def __str__(self):
        lhs_str = self._format_symbol(self.lhs)
        if not self.rhs:
            rhs_str = "ε"
        else:
            rhs_str = " ".join(self._format_symbol(s) for s in self.rhs)
        return f"{lhs_str} → {rhs_str}"
    
    @staticmethod
    def _format_symbol(sym: Symbol) -> str:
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


@dataclass(frozen=True)
class Item:
    production_id: int
    dot_position: int
    
    def __str__(self):
        return f"Item(prod={self.production_id}, dot={self.dot_position})"


@dataclass
class State:
    id: int
    items: Set[Item] = field(default_factory=set)
    transitions: Dict[Symbol, int] = field(default_factory=dict)
    can_reach_accept: bool = False
    
    def __hash__(self):
        return hash(frozenset(self.items))
    
    def __eq__(self, other):
        if not isinstance(other, State):
            return False
        return self.items == other.items


@dataclass
class LR0Automaton:
    productions: List[Production]
    states: List[State]
    start_state: int
    terminals: Set[Symbol]
    nonterminals: Set[Symbol]
    
    state_index: Dict[frozenset, int] = field(default_factory=dict)
    production_index: Dict[Symbol, List[int]] = field(default_factory=dict)


class GrammarNormalizer:
    def __init__(self, rules: Dict[str, RuleNode], symbol_terminals: Set[Symbol]):
        self.rules = rules
        self.symbol_terminals = symbol_terminals
        # Derive nonterminals from rules
        self.nonterminals = {('SYMBOL', rule) for rule in rules.keys()}
        self.productions: List[Production] = []
        self.production_counter = 0
        self.aux_counter = 0
        self.deferred_rules: List[Tuple[Symbol, RuleNode]] = []
    
    def normalize_all(self, start_symbol: Symbol) -> List[Production]:
        aug_start = ('SYMBOL', "__START__")
        
        self.add_production(aug_start, [start_symbol], "__AUGMENTED__")
        
        for rule_name, rule_node in self.rules.items():
            self._normalize_rule(rule_name, rule_node)
        
        while self.deferred_rules:
            symbol, node = self.deferred_rules.pop(0)
            self._normalize_rule(symbol[1], node)
        
        return self.productions
    
    def _normalize_rule(self, rule_name: str, node: RuleNode):
        lhs = ('SYMBOL', rule_name)
        node = self._unwrap(node)
        
        if isinstance(node, ChoiceNode):
            for member in node.members:
                rhs = self._node_to_symbols(member)
                self.add_production(lhs, rhs, rule_name)
        
        elif isinstance(node, SeqNode):
            rhs = []
            for member in node.members:
                rhs.extend(self._node_to_symbols(member))
            self.add_production(lhs, rhs, rule_name)
        
        elif isinstance(node, RepeatNode):
            aux = self._new_aux_symbol(f"{rule_name}_repeat")
            self.add_production(lhs, [aux], rule_name)
            self.add_production(aux, [], rule_name)
            content_syms = self._node_to_symbols(node.content)
            self.add_production(aux, [aux] + content_syms, rule_name)
        
        elif isinstance(node, Repeat1Node):
            aux = self._new_aux_symbol(f"{rule_name}_repeat1")
            content_syms = self._node_to_symbols(node.content)
            self.add_production(lhs, content_syms, rule_name)
            self.add_production(lhs, [aux] + content_syms, rule_name)
            self.add_production(aux, content_syms, rule_name)
            self.add_production(aux, [aux] + content_syms, rule_name)
        
        else:
            rhs = self._node_to_symbols(node)
            self.add_production(lhs, rhs, rule_name)
    
    def _node_to_symbols(self, node: RuleNode) -> List[Symbol]:
        node = self._unwrap(node)
        
        if isinstance(node, SymbolNode):
            return [('SYMBOL', node.name)]
        
        elif isinstance(node, StringNode):
            return [('STRING', node.value)]
        
        elif isinstance(node, PatternNode):
            return [('PATTERN', node.value)]
        
        elif isinstance(node, BlankNode):
            return []
        
        elif isinstance(node, SeqNode):
            result = []
            for member in node.members:
                result.extend(self._node_to_symbols(member))
            return result
        
        elif isinstance(node, (ChoiceNode, RepeatNode, Repeat1Node)):
            aux = self._new_aux_symbol("aux")
            self.deferred_rules.append((aux, node))
            return [aux]
        
        else:
            return []
    
    def _unwrap(self, node: RuleNode) -> RuleNode:
        while isinstance(node, (PrecNode, PrecLeftNode, PrecRightNode, 
                               PrecDynamicNode, FieldNode, AliasNode, 
                               TokenNode, ImmediateTokenNode)):
            node = node.content
        return node
    
    def _new_aux_symbol(self, hint: str = "aux") -> Symbol:
        self.aux_counter += 1
        return ('SYMBOL', f"__{hint}_{self.aux_counter}__")
    
    def add_production(self, lhs: Symbol, rhs: List[Symbol], origin: str):
        prod = Production(
            id=self.production_counter,
            lhs=lhs,
            rhs=rhs,
            origin=origin
        )
        self.productions.append(prod)
        self.production_counter += 1


class LR0Builder:
    def __init__(self, productions: List[Production], start_symbol: Symbol, 
                 symbol_terminals: Set[Symbol]):
        self.productions = productions
        self.start_symbol = start_symbol
        self.symbol_terminals = symbol_terminals
        # Derive nonterminals from productions (all LHS symbols)
        self.nonterminals = {prod.lhs for prod in productions}
        
        self.states: List[State] = []
        self.state_counter = 0
        self.state_index: Dict[frozenset, int] = {}
        self.production_index: Dict[Symbol, List[int]] = {}
        
        self._build_production_index()
    
    def _build_production_index(self):
        for prod in self.productions:
            if prod.lhs not in self.production_index:
                self.production_index[prod.lhs] = []
            self.production_index[prod.lhs].append(prod.id)
    
    def build(self) -> LR0Automaton:
        aug_start = ('SYMBOL', '__START__')
        initial_items = set()
        for prod_id in self.production_index.get(aug_start, []):
            initial_items.add(Item(prod_id, 0))
        
        initial_closure = self._closure(initial_items)
        initial_state = self._get_or_create_state(initial_closure)
        
        worklist = [initial_state.id]
        visited = {initial_state.id}
        
        while worklist:
            state_id = worklist.pop(0)
            state = self.states[state_id]
            
            symbols = self._get_symbols_after_dot(state.items)
            
            for symbol in symbols:
                next_items = self._goto(state.items, symbol)
                if next_items:
                    next_state = self._get_or_create_state(next_items)
                    state.transitions[symbol] = next_state.id
                    
                    if next_state.id not in visited:
                        visited.add(next_state.id)
                        worklist.append(next_state.id)
        
        all_nonterminals = self.nonterminals.copy()
        for prod in self.productions:
            all_nonterminals.add(prod.lhs)
        
        # Collect all terminals: STRING, PATTERN, and SYMBOL types in symbol_terminals
        all_terminals = set()
        for prod in self.productions:
            for symbol in prod.rhs:
                if symbol[0] in ('STRING', 'PATTERN'):
                    all_terminals.add(symbol)
                elif symbol[0] == 'SYMBOL' and symbol in self.symbol_terminals:
                    all_terminals.add(symbol)
        
        # Mark states that can reach accept state only through nonterminal transitions
        self._mark_accept_reachable_states(all_nonterminals)
        
        return LR0Automaton(
            productions=self.productions,
            states=self.states,
            start_state=initial_state.id,
            terminals=all_terminals,
            nonterminals=all_nonterminals,
            state_index=self.state_index,
            production_index=self.production_index
        )
    
    def _mark_accept_reachable_states(self, nonterminals: Set[Symbol]):
        """
        Mark all states that can reach accept state without shifting new terminals.
        
        Algorithm: Reverse BFS from accept state
        - If state S is marked and there exists from_state --A--> S (A is nonterminal)
        - Find all items in from_state where dot is at leftmost for productions of A (A -> · γ)
        - Read γ from from_state, record path, target state should be marked
        - In final state, handle other reduce items, go back based on RHS length and mark via goto
        """
        aug_start = ('SYMBOL', '__START__')
        queue = []
        marked = set()
        
        for state in self.states:
            for item in state.items:
                prod = self.productions[item.production_id]
                if prod.lhs == aug_start and item.dot_position == len(prod.rhs):
                    state.can_reach_accept = True
                    accept_state_id = state.id
                    
                    # Transition prod.rhs from initial state, record path
                    current_state_id = 0  # Initial state
                    path = [0]
                    for sym in prod.rhs:
                        current_state = self.states[current_state_id]
                        if sym in current_state.transitions:
                            current_state_id = current_state.transitions[sym]
                            path.append(current_state_id)
                        else:
                            break
                    
                    # If last symbol is nonterminal, add to queue
                    if prod.rhs and prod.rhs[-1] in nonterminals and len(path) >= 2:
                        before_state_id = path[-2]
                        queue.append((state.id, before_state_id))
                        marked.add((state.id, before_state_id))
                    break
        
        if accept_state_id is None:
            return

        while queue:
            marked_state_id, before_state_id = queue.pop(0)
            before_state = self.states[before_state_id]
            
            # Find which nonterminal transitioned to marked_state
            transition_symbol = None
            for symbol, to_state_id in before_state.transitions.items():
                if to_state_id == marked_state_id and symbol in nonterminals:
                    transition_symbol = symbol
                    break
            
            if transition_symbol is None:
                continue

            for item in before_state.items:
                prod = self.productions[item.production_id]
                if prod.lhs == transition_symbol and item.dot_position == 0:
                    remaining = prod.rhs
                    current_state_id = before_state.id
                    path = [before_state.id]
                    
                    for sym in remaining:
                        current_state = self.states[current_state_id]
                        if sym in current_state.transitions:
                            current_state_id = current_state.transitions[sym]
                            path.append(current_state_id)
                        else:
                            break
                    else:
                        final_state = self.states[current_state_id]
                        final_state.can_reach_accept = True
                        
                        if len(path) >= 2 and remaining and remaining[-1] in nonterminals:
                            second_last_state_id = path[-2]
                            pair = (current_state_id, second_last_state_id)
                            if pair not in marked:
                                queue.append(pair)
                                marked.add(pair)

                        for other_item in final_state.items:
                            other_prod = self.productions[other_item.production_id]
                            if other_item.production_id == item.production_id:
                                continue
                            if other_item.dot_position == len(other_prod.rhs):
                                rhs_len = len(other_prod.rhs)
                                if rhs_len + 1 <= len(path):
                                    back_state_id = path[-(rhs_len + 1)]
                                    back_state = self.states[back_state_id]
                                    if other_prod.lhs in back_state.transitions:
                                        goto_state_id = back_state.transitions[other_prod.lhs]
                                        goto_state = self.states[goto_state_id]
                                        goto_state.can_reach_accept = True
    
    def _closure(self, items: Set[Item]) -> Set[Item]:
        result = set(items)
        worklist = list(items)
        
        while worklist:
            item = worklist.pop()
            next_symbol = self._get_next_symbol(item)
            
            if next_symbol and next_symbol in self.production_index:
                for prod_id in self.production_index[next_symbol]:
                    new_item = Item(prod_id, 0)
                    if new_item not in result:
                        result.add(new_item)
                        worklist.append(new_item)
        
        return result
    
    def _goto(self, items: Set[Item], symbol: Symbol) -> Set[Item]:
        moved = set()
        
        for item in items:
            prod = self.productions[item.production_id]
            if (item.dot_position < len(prod.rhs) and 
                prod.rhs[item.dot_position] == symbol):
                moved.add(Item(item.production_id, item.dot_position + 1))
        
        return self._closure(moved) if moved else set()
    
    def _get_next_symbol(self, item: Item) -> Optional[Symbol]:
        prod = self.productions[item.production_id]
        if item.dot_position < len(prod.rhs):
            return prod.rhs[item.dot_position]
        return None
    
    def _get_symbols_after_dot(self, items: Set[Item]) -> Set[Symbol]:
        symbols = set()
        for item in items:
            next_sym = self._get_next_symbol(item)
            if next_sym:
                symbols.add(next_sym)
        return symbols
    
    def _get_or_create_state(self, items: Set[Item]) -> State:
        items_frozen = frozenset(items)
        
        if items_frozen in self.state_index:
            state_id = self.state_index[items_frozen]
            return self.states[state_id]
        
        state = State(id=self.state_counter, items=items)
        self.states.append(state)
        self.state_index[items_frozen] = self.state_counter
        self.state_counter += 1
        
        return state


def build_lr0_automaton(grammar: Grammar, start_symbol: Symbol, 
                        symbol_terminals: Set[Symbol]) -> LR0Automaton:
    """
    Build LR(0) automaton.
    
    Args:
        grammar: Grammar object
        start_symbol: Start symbol, format ('SYMBOL', name)
        symbol_terminals: Set of SYMBOL type terminals (lexical rules + externals),
                         format {('SYMBOL', 'identifier'), ...}
    
    Returns:
        LR0Automaton object
    """
    normalizer = GrammarNormalizer(grammar.rules, symbol_terminals)
    productions = normalizer.normalize_all(start_symbol)
    
    builder = LR0Builder(productions, start_symbol, symbol_terminals)
    automaton = builder.build()
    
    return automaton


def print_automaton(automaton: LR0Automaton):
    print("=" * 60)
    print("Productions:")
    print("=" * 60)
    for prod in automaton.productions:
        print(f"  [{prod.id}] {prod}")
    
    print("\n" + "=" * 60)
    print("States:")
    print("=" * 60)
    for state in automaton.states:
        print(f"\nState {state.id}:")
        for item in sorted(state.items, key=lambda x: (x.production_id, x.dot_position)):
            prod = automaton.productions[item.production_id]
            lhs_str = prod._format_symbol(prod.lhs)
            rhs_parts = []
            for i, sym in enumerate(prod.rhs):
                if i == item.dot_position:
                    rhs_parts.append("•")
                rhs_parts.append(prod._format_symbol(sym))
            if item.dot_position == len(prod.rhs):
                rhs_parts.append("•")
            rhs_str = " ".join(rhs_parts) if rhs_parts else "•"
            print(f"  [{prod.id}] {lhs_str} → {rhs_str}")
        
        if state.transitions:
            print("  Transitions:")
            for symbol, next_state_id in sorted(state.transitions.items()):
                sym_str = prod._format_symbol(symbol)
                print(f"    {sym_str} → State {next_state_id}")


def print_automaton_compact(automaton: LR0Automaton, max_states: int = 10):
    print("=" * 60)
    print(f"LR(0) Automaton Summary:")
    print("=" * 60)
    print(f"Productions: {len(automaton.productions)}")
    print(f"States: {len(automaton.states)}")
    print(f"Start State: {automaton.start_state}")
    print(f"Terminals: {len(automaton.terminals)}")
    print(f"Nonterminals: {len(automaton.nonterminals)}")
    
    if len(automaton.states) <= max_states:
        print_automaton(automaton)
    else:
        print(f"\n(Automaton has {len(automaton.states)} states, use print_automaton() to see all)")


def get_terminals_from_marked_states(automaton: LR0Automaton) -> Set[Symbol]:
    terminals = set()
    
    for state in automaton.states:
        if state.can_reach_accept:
            for symbol in state.transitions:
                if symbol in automaton.terminals:
                    terminals.add(symbol)
    
    return terminals


def get_terminals_with_marked_states(automaton: LR0Automaton) -> Dict[Symbol, Set[int]]:
    terminal_states = {}
    
    for state in automaton.states:
        if state.can_reach_accept:
            for symbol in state.transitions:
                if symbol in automaton.terminals:
                    if symbol not in terminal_states:
                        terminal_states[symbol] = set()
                    terminal_states[symbol].add(state.id)
    
    return terminal_states


def print_state_items(automaton: LR0Automaton, state_id: int):
    if state_id < 0 or state_id >= len(automaton.states):
        print(f"State {state_id} does not exist")
        return
    
    state = automaton.states[state_id]
    print(f"State {state_id}:")
    
    for item in sorted(state.items, key=lambda x: (x.production_id, x.dot_position)):
        prod = automaton.productions[item.production_id]
        lhs_str = prod._format_symbol(prod.lhs)
        rhs_parts = []
        for i, sym in enumerate(prod.rhs):
            if i == item.dot_position:
                rhs_parts.append("•")
            rhs_parts.append(prod._format_symbol(sym))
        if item.dot_position == len(prod.rhs):
            rhs_parts.append("•")
        rhs_str = " ".join(rhs_parts) if rhs_parts else "•"
        print(f"  [{prod.id}] {lhs_str} → {rhs_str}")
