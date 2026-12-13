"""Vulture whitelist: names that are used, but only in ways vulture cannot see.

`scripts/check.py` passes this file to `vulture src/ vulture_whitelist.py --min-confidence 80`.
Add an entry only with a comment naming the real user (a Qt slot connected by name, an entry
point, a Blender operator attribute). Regenerate candidates with
`uv run vulture src/ --make-whitelist`, then keep only the justified lines.
"""

# argparse.add_parser consumes help= by keyword; the _ParserAdder Protocol must name it.
# Vulture cannot see keyword names as uses of the type-only parameter.
_ = help

# BrresBackend.capture_material_state(brres, dest_dir) in core/pipelines/brres_backend.py:
# the Protocol names the parameter its backends (P7-T01b/d) receive; vulture sees no use of a
# type-only parameter (a function using the name, which ruff accepts).
_ = lambda dest_dir: dest_dir  # noqa: E731
