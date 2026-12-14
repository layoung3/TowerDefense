# Rogue TD

A Python/Pygame tower defense and roguelike game. The original v1.5.9 includes random maps, seven towers, tower upgrades and experience, relics, three difficulty settings, wave previews and local leaderboards.

## Play on Windows

Visit [GitHub Releases](https://github.com/layoung3/TowerDefense/releases) and choose the latest stable release (or a labeled development prerelease for testing). Download its Windows x64 ZIP, extract it to a writable folder and double-click `RogueTD.exe`. No Python or installation wizard is required. The executable is unsigned; saves and scores stay in the extracted folder. Do not use the historical executable under `build/RogueTD/` for the updated game.

Each qualified package has a release tag, exact source commit in the build information, and SHA-256 checksum. The v1.9.0 playable milestone includes explicit branching, merging, crossing and independent routes; toggleable route arrows; independent randomized entrance scheduling; new enemies and bosses; wave modifiers; combat-time construction; permanent tower unlocks; and selectable loadouts. Boss tokens and relic choices follow successful boss-wave completion. See [Windows packaging](docs/PACKAGING.md).

## Run from source

Python 3.12 recommended; Windows, macOS or Linux with a graphical desktop.

```sh
python -m venv .venv
# Activate the environment: Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m rogue_td
```

Menu: arrow keys, Enter, D for difficulty. Game: 1–4 select loadout slots (1–7 in legacy runs), left click to build/select, right click to sell, Space starts a wave, U upgrades, T/Y open targeting/priority menus, F speed, S save, Esc cancels placement first or returns to the menu. Scroll the right panel with the mouse wheel or PgUp/PgDn. A toggles directional arrows, I opens wave information, and M rerolls before the first wave or tower placement. Towers can be placed and sold while enemies are active; upgrade, targeting and wave-info dialogs pause combat. New runs use a pre-run loadout; permanent unlocks are purchased in the Tower Collection. Launch with `python -m rogue_td --debug` for unranked testing, including the 0 shortcut to wave 50. In leaderboards, D switches difficulty.

## Map layouts

Single Path is a winding single route. Branching Path splits one entrance into two alternate lanes that rejoin or lead to separate goals. Multi Entrances generates two or three entrances with one to three destinations, including independent lanes, merging paths and split networks; destinations can be assigned per entrance or selected by weighted routes. Arrows show allowed travel directions, S/G labels identify entrances and goals, and the map seed is displayed below the grid. The entrance-to-goal legend shows destination chances. Existing saves retain their layout and routing; new schema-9 saves cannot be opened in earlier versions. Use separate folders for different versions if you need to retain older saves.

## Testing and legacy comparison

```sh
python -m unittest discover -s tests -v
```

The tests exercise representative game behavior and save/load integrity using headless Pygame. Install the dependencies before testing. To run the untouched original, use `python rogue_td_update_v1_5_9.py`. The modular game now uses `rogue_td_save.json` with a versioned save format; the original `td_save.json` remains untouched and can still be opened by the original program. The new leaderboard file is `rogue_td_leaderboards.json`, separated by map mode and difficulty. Old leaderboard data remains untouched. CP02A schema-2 saves migrate as unranked because their debug history and poison sources cannot be verified.

Development: [contributing](CONTRIBUTING.md) · [architecture](docs/ARCHITECTURE.md) · [roadmap](docs/ROADMAP.md) · [baseline](docs/BASELINE.md). MIT license applies to the original repository.

See [CP04 development notes](docs/CP04.md) for new enemies, bosses, spawn pacing and save compatibility.

Tower menus (U/T/Y) use mouse clicks, number shortcuts or arrow keys and Enter. They pause active combat. Skeletons appear from wave 10 and revive once at half health after three simulation seconds; rewards are paid only on final defeat.

## Permanent progression (CP05)

From New Game, choose up to four unlocked towers, with all four slots available immediately. The Tower Collection lets you spend boss tokens earned only after defeating the boss and completing its entire wave (wave 5 = 1, wave 10 = 2, etc.). Every successfully defeated boss wave also offers a relic choice. Arrow and Cannon are free starters; new runs no longer unlock towers with run coins. The local profile `rogue_td_profile.json` is stored beside your executable; copy it to a newer extracted folder to retain tokens, unlocks and loadout. Existing pre-CP05 saves keep their original in-run unlock behavior and do not earn tokens. See [CP05](docs/CP05.md).

## CP06 development preview

Mint earns gold from nearby final kills and completed waves; Beacon buffs nearby offensive towers; Ballista penetrates armor. Each purchase of a tower type raises the next price by 20% of its base cost. Sell refunds are 60% of the amount actually paid. Normal enemy and boss scaling has increased, while baseline income has been reduced. See [CP06](docs/CP06.md) for details. Four loadout slots remain available. Existing profiles are compatible; older saves migrate known tower purchases and retain their current enemies.

Loadouts must include at least one attacking tower; Mint and Beacon can fill other slots.
