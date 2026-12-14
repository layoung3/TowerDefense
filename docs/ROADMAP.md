# Rogue TD — agreed direction

Keep the existing game features as a foundation. Build on the development branch; merge to main only at verified playable milestones. Prefer an incremental refactor to a rewrite unless evidence establishes a compelling reason. Code organization comes first; gameplay fixes follow.

| CP | Scope |
|---|---|
| 00 | Preserve original; document baseline, setup and direction |
| 01 | Organize source into modules; preserve behavior; add parity tests |
| 02 | Fix saves, simulation timing, combat, statistics and other bugs |
| 03 | Rework paths: branching, merging, multiple spawns/goals, deterministic or weighted route choices, assigned goals; validate all routes |
| 04 | Wave generation, enemy diversity, unique bosses with advance warnings |
| 05 | Pre-run tower loadouts, permanent boss-currency unlocks; remove in-run unlock requirements |
| 06 | Tower specialization at levels or kill milestones, new towers and synergies |
| 07 | Expand relics, combinations and drawbacks |
| 08 | Fixed challenge maps and deterministic waves 1–100; difficulty options; victory and endless continuation using existing build |
| 09 | Campaign mode with separate stat/tower/modifier progression; one-time rewards for first level completion |
| 10 | Unlockable random-generation biomes, obstacles, elevation, special tiles; enable/disable unlocked features |
| 11 | Lifetime statistics and achievements, including kills per tower, rounds survived, most-upgraded tower; collect events earlier as systems are built |
| 12 | Menus, settings, tutorial, accessibility and other quality-of-life improvements |
| 13 | Consistent 2D art, animation, sound and music; separate presentation early to avoid an overhaul |
| 14 | Balance, performance and full playtesting |
| 15 | Public release and portfolio update |

## Design boundaries

- Keep the existing single-path and multi-entrance options while adding routing flexibility.
- Fixed maps have known layouts and wave sequences; difficulty can modify stats.
- Later bosses grant more account-wide currency. The first boss grants one unit; exact scaling and spending balance remain open.
- Campaign rewards are separate from account-wide unlock currency and individual-run coins.
- Boss identity and mechanics should be visible several waves ahead, including in randomized games.
- Endless continuation should preserve the completed map's build; wave modifiers can appear in advanced levels or endless.
- The exact loadout size, upgrade thresholds, map count, boss cadence, randomized-mode victory rules, currencies, campaign difficulty/reward rules and art style are design decisions to settle at their relevant checkpoints.
- Maintain offline single-player functionality. Further modes are deferred until the core systems work.

## Release gates

Preserve a known-good baseline, test each checkpoint, review playable builds, then merge approved milestones into main. CP00/CP01 intentionally do not fix existing gameplay bugs. No automatic merge or main updates.

CP02C adds qualified portable Windows development builds to GitHub Releases before CP03. Advance packaging at playable milestones.

### Owner playtest feedback — CP02C

- Multi-pathing still needs improvement. Keep the full branching/multiple spawn and destination redesign in CP03.
- Allow tower placement, upgrades and unlocks during active waves. Implement in a follow-up gameplay checkpoint with consistent combat timing, UI and save/load behavior. The later loadout system will replace the in-run unlock requirement as planned.
- CP02C approved for main integration as the first playable milestone; do not imply that the pathing or during-wave construction changes are already included.

CP03A introduces explicit seeded route networks and a Branching Path layout; see [CP03](CP03.md). Further topology and visual refinement will follow playtest feedback.
