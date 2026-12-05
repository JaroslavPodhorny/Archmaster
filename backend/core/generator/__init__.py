"""Problem generator: writes CERMAT-style M9 problems for the problem bank.

The plan is analysis/generator_design.md; what is built is described in
analysis/generator_flow.md. Modules:

- baseline.py   the simple generator (one AI call writes `count` problems; figure check and repair)
- ai.py         the AI call `ask(system, prompt, schema)` (claude_cli in a clean context)
- prompts.py    prompt templates in prompts/*.md
- checks/       checks after writing (code, blind solve, scope, copy, repeat)
- trace.py      the trace of a run (gen_* tables or memory), replay of one step
- pipeline.py   write → checks → decide → one rewrite → save with a status (the bank page uses it)
"""
from backend.core.generator.ai import MODEL, Ask, claude_cli
from backend.core.generator.baseline import (FIGURE_GUIDE, MAP_PATH, PROBLEM_SCHEMA, SYSTEM, generate_problems,
                                             load_map, prompt_for, repair_figures, topics)
from backend.core.generator import pipeline  # noqa: E402  (after baseline, which it builds on)

__all__ = ['MODEL', 'Ask', 'claude_cli', 'FIGURE_GUIDE', 'MAP_PATH', 'PROBLEM_SCHEMA', 'SYSTEM',
           'generate_problems', 'load_map', 'pipeline', 'prompt_for', 'repair_figures', 'topics']
