"""Repeatable two-tower playtest probe. Run against a checkout's source tree.

Usage: python tools/balance_probe.py --source <checkout>
This is diagnostic, not a balance pass/fail gate or human playtest.
"""
import argparse
import os
import random
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
parser = argparse.ArgumentParser()
parser.add_argument("--source", required=True)
args = parser.parse_args()
sys.path.insert(0, str(Path(args.source).resolve()))
import pygame
from rogue_td.game import RogueTD

def probe(mode, seed):
    game = RogueTD(debug=True)
    random.seed(451)
    with patch("time.time", return_value=seed):
        game.new_run(mode)
    run = game.run
    pads = [(x,y) for y,row in enumerate(run.grid) for x,v in enumerate(row) if v==2]
    path = [(x,y) for y,row in enumerate(run.grid) for x,v in enumerate(row) if v==1]
    # Put each tower in a high-coverage spot, with no subsequent construction.
    for kind in ("arrow", "cannon"):
        radius = game.specs[kind].rng
        def coverage(p):
            return sum(1 for x,y in path if (p[0]-x)**2+(p[1]-y)**2 <= radius**2)
        point = max(pads, key=coverage)
        pads.remove(point)
        game.selected_tkey = kind
        game.place_tower(*point)
    bought = {t.id: 0 for t in run.towers}
    for wave in range(1, 6):
        for tower in run.towers:
            if bought[tower.id] < 2 and run.coins >= game.upgrade_cost(tower):
                game.place_tower(tower.gx, tower.gy)
                game.open_upgrades()
                game.apply_upgrade_choice(0)
                bought[tower.id] += 1
        game.start_wave()
        for _ in range(6000):
            game.update_game(.1)
            if run.wave > wave or game.state != "game":
                break
        if run.wave <= wave:
            break
        if wave == 5:
            boss = run.ui_data.get("pending_relic", False)
            print(f"BALANCE {mode} seed={seed} wave5_cleared=True boss_defeated={boss} lives={run.lives} unspent={run.coins} upgrades={sum(bought.values())}")
            return
        game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    print(f"BALANCE {mode} seed={seed} wave5_cleared=False reached={run.wave} lives={run.lives} unspent={run.coins}")

with tempfile.TemporaryDirectory() as directory:
    previous = Path.cwd()
    os.chdir(directory)
    try:
        for mode in ("Single Path", "Multi Entrances", "Branching Path"):
            for seed in (12345, 2026, 777):
                probe(mode, seed)
    finally:
        pygame.quit()
        os.chdir(previous)
