"""Headless comparisons against the untouched v1.5.9 baseline."""
import importlib.util
import os
import random
import sys
import tempfile
import unittest
from contextlib import contextmanager
from dataclasses import fields, is_dataclass
from pathlib import Path
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
try:
    import pygame
except ModuleNotFoundError:
    pygame = None

ROOT = Path(__file__).resolve().parents[1]


def normalize(value):
    if is_dataclass(value):
        return {f.name: normalize(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, dict):
        return {k: normalize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize(v) for v in value]
    return value


@contextmanager
def isolated_game(game_type):
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        os.chdir(directory)
        try:
            yield game_type()
        finally:
            pygame.quit()
            os.chdir(previous)


@unittest.skipIf(pygame is None, "Pygame dependency unavailable")
class RuntimeParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "rogue_td_legacy", ROOT / "rogue_td_update_v1_5_9.py")
        legacy = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = legacy
        spec.loader.exec_module(legacy)
        from rogue_td.game import RogueTD
        cls.implementations = (legacy.RogueTD, RogueTD)

    def compare(self, scenario):
        results = []
        for game_type in self.implementations:
            random.seed(451)
            with isolated_game(game_type) as game:
                results.append(normalize(scenario(game)))
        self.assertEqual(*results)

    def test_maps_and_wave_compositions(self):
        def scenario(game):
            results = []
            for mode in ("Single Path", "Multi Entrances"):
                for difficulty in range(3):
                    game.diff_sel = difficulty
                    for seed in (1001, 2026, 34567, 98765):
                        with patch("time.time", return_value=seed):
                            game.new_run(mode)
                        results.append((game.run, [game.composition_for_wave(w)
                            for w in (1, 5, 10, 25, 50, 100, 150)]))
            return results
        self.compare(scenario)

    def test_tower_upgrade_relic_and_rendering(self):
        def scenario(game):
            game.draw_menu()
            with patch("time.time", return_value=12345):
                game.new_run("Single Path")
            game.run.coins = 10000
            game.selected_tkey = "arrow"
            x, y = next((x, y) for y, row in enumerate(game.run.grid)
                        for x, tile in enumerate(row) if tile == 2)
            game.place_tower(x, y)
            game.place_tower(x, y)
            game.open_upgrades()
            game.draw_game()
            game.apply_upgrade_choice(0)
            game.open_unlocks()
            game.apply_unlock_choice(0)
            game.open_relic_modal()
            game.apply_relic_choice(0)
            game.draw_game()
            return game.run
        self.compare(scenario)

    def test_first_wave_simulation_and_recap(self):
        def scenario(game):
            now = [10000.0]
            with patch("time.time", side_effect=lambda: now[0]):
                game.new_run("Single Path")
                sx, sy = game.run.starts[0]
                game.selected_tkey = "arrow"
                pads = sorted((abs(x-sx)+abs(y-sy), x, y)
                              for y, row in enumerate(game.run.grid)
                              for x, tile in enumerate(row) if tile == 2)
                for _, x, y in pads[:2]:
                    game.place_tower(x, y)
                game.start_wave()
                for _ in range(3000):
                    now[0] += 0.1
                    game.update_game(0.1)
                    if game.run.wave == 2:
                        break
                self.assertEqual(game.run.wave, 2)
                self.assertEqual(game.run.ui_mode, "recap")
                game.draw_game()
                return game.run
        self.compare(scenario)

    def test_save_format_parity_without_repairing_legacy_load(self):
        def scenario(game):
            with patch("time.time", return_value=1001):
                game.new_run("Single Path")
            game.run.relics = {}  # isolate the known legacy serialization issue
            game.selected_tkey = "arrow"
            x, y = next((x, y) for y, row in enumerate(game.run.grid)
                        for x, tile in enumerate(row) if tile == 2)
            game.place_tower(x, y)
            game.save_run()
            saved = Path("td_save.json").read_text(encoding="utf-8")
            game.load_save_if_exists()
            return saved, game.run
        self.compare(scenario)

    def test_application_loop_can_exit(self):
        def scenario(game):
            pygame.event.clear()
            pygame.event.post(pygame.event.Event(pygame.QUIT))
            game.run_loop()
            return game.running
        self.compare(scenario)
