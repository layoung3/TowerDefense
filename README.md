# Rogue TD

A Python/Pygame tower defense and roguelike game. The original v1.5.9 includes random maps, seven towers, tower upgrades and experience, relics, three difficulty settings, wave previews and local leaderboards.

## Run the original baseline

Python 3.12 recommended; Windows, macOS or Linux with a graphical desktop.

```sh
python -m venv .venv
# Activate the environment: Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python rogue_td_update_v1_5_9.py
```

Menu: arrow keys, Enter, D for difficulty. Game: 1–7 select towers, left click to build/select, right click to sell, Space starts a wave, U upgrades, R unlocks, T/Y target/priority, F speed, S save, Esc menu. M rerolls the map; 0 is a legacy debug shortcut. These shortcuts are preserved for baseline comparison, not final design.

Development: [roadmap](docs/ROADMAP.md) · [baseline](docs/BASELINE.md). MIT license applies to the original repository.
