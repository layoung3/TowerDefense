# Rogue TD

A Python/Pygame tower defense and roguelike game. The original v1.5.9 includes random maps, seven towers, tower upgrades and experience, relics, three difficulty settings, wave previews and local leaderboards.

## Run the modular development version

Python 3.12 recommended; Windows, macOS or Linux with a graphical desktop.

```sh
python -m venv .venv
# Activate the environment: Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m rogue_td
```

Menu: arrow keys, Enter, D for difficulty. Game: 1–7 select towers, left click to build/select, right click to sell, Space starts a wave, U upgrades, R unlocks, T/Y target/priority, F speed, S save, Esc menu. M rerolls before the first wave or tower placement. Launch with `python -m rogue_td --debug` for unranked testing, including the 0 shortcut to wave 50. In leaderboards, D switches difficulty.

## Testing and legacy comparison

```sh
python -m unittest discover -s tests -v
```

The tests exercise representative game behavior and save/load integrity using headless Pygame. Install the dependencies before testing. To run the untouched original, use `python rogue_td_update_v1_5_9.py`. The modular game now uses `rogue_td_save.json` with a versioned save format; the original `td_save.json` remains untouched and can still be opened by the original program. The new leaderboard file is `rogue_td_leaderboards.json`, separated by map mode and difficulty. Old leaderboard data remains untouched. CP02A schema-2 saves migrate as unranked because their debug history and poison sources cannot be verified.

Development: [contributing](CONTRIBUTING.md) · [architecture](docs/ARCHITECTURE.md) · [roadmap](docs/ROADMAP.md) · [baseline](docs/BASELINE.md). MIT license applies to the original repository.
