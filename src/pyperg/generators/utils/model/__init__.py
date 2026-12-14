"""Working on the resolved `GrammarModel`: targets and their productions.

These are for backends that resolve through `mgff.systems.resolveGrammar`. A
backend reading the grammar another way has no use for them, and loses nothing
of the other layers by leaving them out.

    highlight  where a highlighter starts, and the order it tries tokens in
    pipeline   the chain of phases (`post`, `over`), and terminals read as classes
    machine    the pushdown machine both highlighting formats spell
"""
