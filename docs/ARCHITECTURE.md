# CP01 — structural refactor

The original file is retained verbatim as a baseline. The new primary entry point is `python -m rogue_td`. This is a transitional mixin-based decomposition, not a rewrite: gameplay methods remain text-identical, but are grouped by responsibility. Later checkpoints can reduce shared mutable state and move systems to independent services when behavior is deliberately changed.

| Module | Responsibility | Original methods |
|---|---|---:|
| config | Original constants | — |
| models | Original dataclasses | — |
| pathfinding | Grid helpers and BFS | — |
| maps | Procedural map generation and validation. | 10 |
| persistence | Legacy run saves and local leaderboards. | 5 |
| waves | Wave composition, spawning schedule and completion. | 7 |
| enemies | Enemy spawning, movement and status effects. | 4 |
| towers | Tower placement, sale and derived stats. | 4 |
| combat | Target selection, damage and tower combat. | 7 |
| progression | In-run upgrades, unlocks, recap and relic choices. | 7 |
| effects | Visual effect creation and grid coordinate helpers. | 3 |
| rendering | Pygame drawing, layout and visual presentation. | 14 |
| input | Pygame keyboard and mouse event handling. | 4 |
| game | Game initialization, state transitions and main loop. | 7 |

All 72 original game methods were copied without body changes; constants, model definitions and free pathfinding helpers were copied verbatim. The module imports use the same shared Python libraries, configuration, models and helpers. Direct self-method references were checked for coverage. Pygame-dependent rendering and input are separate from the model and map modules. Game logic still shares the legacy controller state; visual effect hooks remain connected intentionally for parity.

## Qualification (historical CP01 evidence)

- Original source remains unchanged at blob `7f0c08b518b8aba30d4e9e78cbcdd15d84222b13`.
- Structural extraction checks: all 72 methods assigned exactly once; all generated method text matched original; all direct self-method calls resolved; original model/config/helper text preserved.
- Automated Python tests cover AST parity, seeded maps and wave composition, tower upgrade/relic flow, first-wave simulation/recap, legacy save format and application exit using headless SDL.
- CP01 qualified in GitHub Actions on Python 3.12 with Pygame 2.6.1: all seven tests passed (2.121 seconds; no skips). [Run 49308982000](https://github.com/layoung3/TowerDefense/actions/runs/49308982000), exact candidate `470610db355acb2b4ff2d508a92f6eeb16f2ad34`. The legacy save test emitted an unclosed-file ResourceWarning, deferred to CP02. No manual graphical playtest was performed.
- Known gameplay defects are intentionally preserved and tracked in the baseline. CP02 addresses them.
