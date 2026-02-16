# TAG: Token-Efficient Ambiguity-Free Grammar Transformation

TAG transforms a programming language grammar into a more token-efficient variant for LLM processing **without changing program semantics**. The key restriction is to edit **only literal terminals** (keywords, operators, delimiters). Since literal terminals do not appear in the AST, the transformation preserves AST structure and enables **lossless translation** between the original and transformed surface syntax via the shared AST.

## Method 

This artifact accompanies the paper **"TAG: Token-Efficient Ambiguity-Free Grammar Transformation for LLMs"**.

TAG targets token redundancy caused by human-oriented surface markers in programming language grammars. It turns "token-efficient syntax design" into an automated and verifiable grammar transformation problem:

- **Edit only literal terminals, keep the AST invariant**: renaming/deleting/replacing literal terminals does not change the set of ASTs the grammar can produce, so corresponding programs preserve semantics.
- **Bidirectional translation via AST**: parse source code into an AST, then serialize the AST under the target grammar; the reverse direction follows the same pattern.
- **Phase 1 — make whitespace explicit**: identify where whitespace is mandatory for token separation, then encode the requirement explicitly (and/or rename literals to avoid lexical merging).
- **Phase 2 — simplify terminals safely in bounded scopes**: locate bounded edit scopes using **anchor terminals**, then attempt safe terminal edits inside the scope.
- **Conflict analysis with extension sets**: use **extension sets** to decide whether a deletion or whitespace replacement would introduce shift-reduce conflicts; apply an additional lexical safety check to avoid token merging after deletion.
- **Editing policy**: prefer deletion when safe; otherwise replace with whitespace when safe; otherwise skip.

Empirically, TAG achieves consistent token reduction across many tokenizers (reported ranges: **6–33%** for Python and **12–45%** for Java, depending on tokenizer and data), while maintaining comparable code-generation quality after fine-tuning.



## Formal Proof
Formal proof is in the `formal_proof.pdf`


## Implementation

This section lists important files.


#### `stag/analysis/` 
- **`stag/analysis/check_finite_rule.py`**: finite-rule / boundedness checks
- **`stag/analysis/lexical_to_regex.py`**: helpers to represent lexer rules as regex/automata
- **`stag/analysis/lr0_automaton.py`**: LR(0) automaton construction and data structures
- **`stag/analysis/lr0_visualize.py`**: visualization helpers for LR(0)/analysis outputs
- **`stag/analysis/regex_intersection.py`**: regex intersection utilities used in lexical checks
- **`stag/analysis/terminal_adjacency.py`**: terminal adjacency analysis (e.g., for whitespace requirements)
- **`stag/analysis/terminal_analyzer.py`**: terminal/lexical analysis helpers
- **`stag/analysis/unique_prefix_finder.py`**: unique-prefix analysis helpers
- **`stag/analysis/unique_symbol_finder.py`**: unique-symbol analysis helpers

#### `stag/transform/` (grammar transformation)
- **`stag/transform/__init__.py`**: subpackage entry
- **`stag/transform/grammar_transformer.py`**: main transformer implementation

## Environment setup

```bash
cd STAG
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Grammar transformation (Python / Java)

```bash
# Python grammar transformation
python scripts/transform_grammar.py -l python data/python/grammar.json

# Java grammar transformation
python scripts/transform_grammar.py -l java data/java/grammar.json
```