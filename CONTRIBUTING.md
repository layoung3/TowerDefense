# Contributing to Rogue TD

This project should be easy to read, extend and modify. Keep each change focused and keep the development branch playable at qualified milestones.

## Code and comments

- Use descriptive names, consistent Python formatting and small modules with clear responsibilities. Prefer explicit imports and type hints where they clarify interfaces.
- Add short module/class/function docstrings for public interfaces where useful. Use searchable section headings for distinct systems, e.g. `# Enemy: Runner`, `# Tower: Cannon — splash damage`, or `# Save/load`.
- Explain non-obvious rules, reasons, invariants and tricky edge cases. Do not comment routine assignments or restate obvious code. Update or remove outdated comments as the code changes.
- Keep gameplay definitions in accessible modules (and eventually data files); avoid duplicating tower/enemy definitions in the UI. Keep presentation separate from simulation and avoid hidden dependencies.
- Update the README or architecture guide when setup, public interfaces or extension points change. Preserve the original game as historical reference.

## Tests

Use tests for meaningful behavior, important edge cases, data integrity and regressions. Prefer a small number of clear scenarios over many tests of internal details. Do not target a test count.

- Test observable behavior and stable contracts instead of private implementation or exact source shape.
- Keep randomness and time controlled in automated tests. Include representative headless gameplay smoke tests.
- When a feature is intentionally replaced, update or retire tests that describe obsolete behavior; explain why in the checkpoint. Never delete a test merely to hide an unresolved regression.
- Temporary migration/parity tests may be retired after the checkpoint is qualified. Preserve the earlier evidence in Git history and docs; retain useful behavioral coverage.
- Run `python -m unittest discover -s tests -v` and inspect the actual CI result before qualifying a checkpoint. Skipped Pygame tests do not count as runtime qualification. Manual visual/gameplay checks remain useful for release readiness.

## Changes and releases

Work on the development branch. Document intentional gameplay changes, validation and known limitations. Do not merge to main until the milestone is playable and reviewed.
