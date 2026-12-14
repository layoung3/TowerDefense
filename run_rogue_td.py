"""Portable executable entry point; source development uses python -m rogue_td."""

import json
import os
import sys
import tempfile
from pathlib import Path


def smoke_test(receipt):
    """Exercise the bundled game in isolation without touching player saves."""
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

    import pygame
    from rogue_td.config import VERSION
    from rogue_td.game import RogueTD
    from rogue_td.models import SpawnGroup

    receipt = Path(receipt).resolve()
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        os.chdir(directory)
        try:
            game = RogueTD()
            game.draw_menu()
            game.open_loadout(True)
            game.draw_loadout()
            game.new_run("Single Path")
            game.selected_tkey = "arrow"
            x, y = next(
                (x, y) for y, row in enumerate(game.run.grid)
                for x, tile in enumerate(row) if tile == 2
            )
            game.place_tower(x, y)
            game.start_wave()
            for _ in range(3000):
                game.update_game(0.1)
                if game.run.wave > 1:
                    break
            if game.run.wave != 2 or game.run.lives <= 0:
                raise RuntimeError("Packaged first-wave simulation did not finish")
            game.draw_game()
            if not game.save_run():
                raise RuntimeError("Packaged save failed")
            restored = RogueTD()
            if restored.run is None or restored.run.wave != 2:
                raise RuntimeError("Packaged load failed")
            # Verify permanent progression inside the actual frozen application.
            restored.run.wave = 5
            restored.run.ui_mode = "none"
            restored.run.ui_data.clear()
            restored.start_wave()
            for group in restored.run.spawn_groups:
                group.count = 0
            restored.run.spawn_lanes.clear()
            restored.spawn_enemy(0, SpawnGroup("iron_warden", 1, 10, 0, boss=True))
            restored.spawn_enemy(0, SpawnGroup("grunt", 1, 10, 0))
            tower = restored.run.towers[0]
            restored.deal_damage(tower, restored.run.enemies[0], 100, restored.specs[tower.tkey])
            if restored.profile.currency != 0:
                raise RuntimeError("Packaged reward paid before wave completion")
            restored.deal_damage(tower, restored.run.enemies[0], 100, restored.specs[tower.tkey])
            restored.tick_enemies(0)
            restored.run.sim_time += 2
            restored.tick_enemies(0)
            if not restored.run.ui_data.get("pending_relic") or restored.run.wave != 6:
                raise RuntimeError("Packaged boss-wave relic reward failed")
            if restored.profile.currency != 1 or not restored.purchase_tower("frost"):
                raise RuntimeError("Packaged boss reward or unlock failed")
            if not restored.save_loadout(["arrow", "frost"]):
                raise RuntimeError("Packaged loadout save failed")
            profile_check = RogueTD()
            if profile_check.profile.loadout != ["arrow", "frost"] or "frost" not in profile_check.profile.unlocked:
                raise RuntimeError("Packaged profile restore failed")
            # Exercise the packaged catalog and real placement/pricing of new towers.
            profile_check.profile.currency = 8
            for key in ("mint", "beacon", "ballista"):
                if not profile_check.purchase_tower(key):
                    raise RuntimeError("Packaged tower unlock failed")
            profile_check.new_run("Single Path", ["arrow", "mint", "beacon", "ballista"])
            profile_check.run.coins = 1000
            pads = [(x, y) for y, row in enumerate(profile_check.run.grid)
                    for x, tile in enumerate(row) if tile == 2]
            for key, (gx, gy) in zip(profile_check.run.loadout, pads):
                profile_check.selected_tkey = key
                profile_check.place_tower(gx, gy)
            if len(profile_check.run.towers) != 4 or profile_check.purchase_cost("mint") != 102:
                raise RuntimeError("Packaged new tower placement or price failed")
            profile_check.draw_game()
            if not profile_check.save_run():
                raise RuntimeError("Packaged new tower save failed")
            saved = RogueTD()
            if len(saved.run.towers) != 4 or saved.purchase_cost("mint") != 102:
                raise RuntimeError("Packaged new tower restoration failed")
            restored.continue_run()
            pygame.event.clear()
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            restored.run_loop()
            result = {
                "version": VERSION,
                "frozen": bool(getattr(sys, "frozen", False)),
                "wave_completed": 1,
                "save_restored": True,
                "profile_restored": True,
                "new_towers_restored": True,
                "clean_exit": not restored.running,
            }
        finally:
            pygame.quit()
            os.chdir(previous)
    receipt.write_text(json.dumps(result, indent=2), encoding="utf-8")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        smoke_test(sys.argv[2])
        return

    # A portable build keeps saves next to the executable regardless of the
    # working directory used by a shortcut or by File Explorer.
    if getattr(sys, "frozen", False):
        os.chdir(Path(sys.executable).resolve().parent)

    from rogue_td.game import main as game_main

    game_main()


if __name__ == "__main__":
    main()
