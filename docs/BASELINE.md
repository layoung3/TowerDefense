# CP00 — original game baseline

- Original main commit: 21794e1e3a0dad1b6c2aa0b4e2aab61322752499
- Original source: `rogue_td_update_v1_5_9.py`
- Original source Git blob: `7f0c08b518b8aba30d4e9e78cbcdd15d84222b13`
- Original version: Rogue TD v1.5.9; 2,225 lines when counting the terminal newline as an empty line.
- Development branch: `development/rogue-td-overhaul`
- Historical build directory and MIT license remain untouched in CP00/CP01.
- Runtime dependency: Pygame 2.6.1. Tests will use the Python standard library unittest.
- Review environment: Python 3.13.5, Pygame not installed. Direct GitHub clone and pip installation both failed because DNS/network access was unavailable. Repository reads and writes are available through the GitHub integration. No graphical playtest was completed locally. Headless runtime parity was subsequently verified in GitHub Actions (see architecture qualification).

## Known issues (deferred to CP02 or later)

Nested saved data is reconstructed as dictionaries instead of model instances; timers mix wall time and delta time; poison kills bypass normal rewards; frost's configured slowdown is not fully applied; some multi-target hit counts are duplicated; first/last targeting uses Manhattan distance; pathfinding is recalculated repeatedly; debug jump and map reroll may affect leaderboards. These behaviors must not be silently changed during the structural refactor.

The original file remains the behavior reference. CP01 should preserve all method bodies, constants, model fields, public game controls and rules, then compare the two implementations with seeded tests and a headless Pygame smoke run. Runtime qualification passed in GitHub Actions: seven tests passed without skips, including the headless first-wave simulation and save-format comparison. Manual playtesting remains pending.
