"""Representative behavior tests for the modular game, using headless SDL."""

import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame

from rogue_td.config import ALL_MODES, BUILD, COMBAT, SAVE_PATH
from rogue_td.game import RogueTD
from rogue_td.models import Enemy, PoisonEffect, SpawnGroup, Tower
from rogue_td.pathfinding import bfs_next_step


class GameTests(unittest.TestCase):
    def setUp(self):
        self.previous = Path.cwd()
        self.directory = tempfile.TemporaryDirectory()
        os.chdir(self.directory.name)
        self.addCleanup(self.directory.cleanup)
        self.addCleanup(os.chdir, self.previous)
        self.addCleanup(pygame.quit)
        self.game = RogueTD()

    def new_run(self, mode="Single Path", seed=12345):
        random.seed(451)
        with patch("time.time", return_value=seed):
            self.game.new_run(mode)
        return self.game.run

    def place_arrow(self):
        run = self.game.run
        self.game.selected_tkey = "arrow"
        sx, sy = run.starts[0]
        pads = sorted((abs(x-sx)+abs(y-sy), x, y)
                      for y, row in enumerate(run.grid)
                      for x, tile in enumerate(row) if tile == 2)
        _, x, y = pads[0]
        self.game.place_tower(x, y)
        return run.towers[-1]

    def test_maps_and_wave_preview(self):
        for mode in ALL_MODES:
            for seed in (1001, 2026, 34567):
                run = self.new_run(mode, seed)
                for start in run.starts:
                    for goal in run.exits:
                        current = start
                        visited = set()
                        while current != goal and current not in visited:
                            visited.add(current)
                            current = bfs_next_step(
                                run.grid, len(run.grid[0]), len(run.grid), current, goal)
                        self.assertEqual(current, goal)
                for wave in (1, 5, 10, 25, 50, 100):
                    _, groups = self.game.preview_text_for_wave(wave)
                    self.assertTrue(groups)
                    self.assertTrue(all(g.count > 0 and g.hp > 0 for g in groups))
                    self.assertEqual(any(g.boss for g in groups), wave % 5 == 0)

    def test_first_wave_and_rendering(self):
        run = self.new_run()
        self.place_arrow()
        self.game.draw_menu()
        self.game.start_wave()
        for _ in range(3000):
            self.game.update_game(0.1)
            if run.wave == 2:
                break
        self.assertEqual(run.wave, 2)
        self.assertEqual(run.ui_mode, "recap")
        self.game.draw_game()

    def test_upgrade_unlock_and_relic(self):
        run = self.new_run()
        run.coins = 10000
        tower = self.place_arrow()
        self.game.place_tower(tower.gx, tower.gy)
        self.game.open_upgrades()
        self.game.draw_game()
        self.game.apply_upgrade_choice(0)
        self.assertGreater(tower.dmg_mod, 0)
        self.game.open_unlocks()
        self.game.apply_unlock_choice(0)
        self.assertTrue(run.unlocked["frost"])
        self.game.open_relic_modal()
        self.game.apply_relic_choice(0)
        self.assertTrue(run.relics or run.lives > 20)

    def test_save_restores_combat_models_and_clock(self):
        run = self.new_run()
        tower = self.place_arrow()
        self.game.start_wave()
        for _ in range(80):
            self.game.update_game(0.1)
        self.assertEqual(run.phase, COMBAT)
        # Include a live status effect in the saved state.
        if not run.enemies:
            self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 20, 1))
        run.enemies[0].dots = [PoisonEffect(1.0, run.sim_time + 2, tower.id, run.sim_time)]
        run.enemies[0].slow_until = run.sim_time + 1
        run.enemies[0].slow_amount = 0.45
        self.assertTrue(self.game.save_run())
        self.assertFalse(Path("td_save.json").exists())
        restored = RogueTD()
        self.assertEqual(restored.run, run)
        self.assertIsInstance(restored.run.enemies[0], Enemy)
        self.assertEqual(restored.selected_tkey, "arrow")
        restored.continue_run()
        restored.update_game(0.1)
        self.assertGreater(restored.run.sim_time, run.sim_time)

    def test_save_upgrade_dialog_references_real_tower(self):
        run = self.new_run()
        run.coins = 1000
        tower = self.place_arrow()
        self.game.place_tower(tower.gx, tower.gy)
        self.game.open_upgrades()
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        self.assertIs(restored.run.ui_data["tower"], restored.run.towers[0])
        restored.apply_upgrade_choice(0)
        self.assertEqual(restored.run.towers[0].dmg_mod, 0.1)

    def test_corrupt_save_is_not_removed(self):
        Path(SAVE_PATH).write_text("{broken", encoding="utf-8")
        restored = RogueTD()
        self.assertIsNone(restored.run)
        self.assertEqual(Path(SAVE_PATH).read_text(), "{broken")

    def test_two_x_matches_two_normal_steps_and_menu_pauses(self):
        def simulate(fast, frames):
            run = self.new_run()
            self.place_arrow()
            run.fast = fast
            self.game.start_wave()
            for _ in range(frames):
                self.game.update_game(0.05)
            run.fast = False
            return run
        normal = simulate(False, 240)
        fast = simulate(True, 120)
        self.assertEqual(normal, fast)
        self.game.state = "menu"
        self.game.update_game(60)
        self.assertEqual(fast.sim_time, normal.sim_time)

    def test_application_loop_exits(self):
        pygame.event.clear()
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        self.game.run_loop()
        self.assertFalse(self.game.running)

    def test_poison_rewards_and_exact_damage_credit(self):
        run = self.new_run()
        tower = Tower("poison", 1, 1, id=1)
        run.towers = [tower]
        self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 3, 0))
        enemy = run.enemies[0]
        coins, score = run.coins, run.score
        enemy.dots = [PoisonEffect(2.0, 2.5, 1, 0)]
        run.sim_time = 1.0
        self.game.tick_enemies(1.0)
        self.assertAlmostEqual(enemy.hp, 1.0)
        run.sim_time = 2.0
        self.game.tick_enemies(1.0)
        self.assertNotIn(enemy, run.enemies)
        self.assertEqual((tower.kills, tower.xp, tower.hits), (1, 1, 0))
        self.assertAlmostEqual(tower.dmg_done, 3)
        self.assertEqual((run.coins - coins, run.score - score), (5, 3))

    def test_frost_relic_and_boss_immunity(self):
        run = self.new_run()
        run.relics["frost_slow"] = 0.10
        tower = Tower("frost", 1, 1)
        for boss in (False, True):
            self.game.spawn_enemy(0, SpawnGroup("boss" if boss else "grunt",
                                                1, 100, 1, boss=boss))
            enemy = run.enemies[-1]
            self.game.deal_damage(tower, enemy, 1, self.game.specs["frost"])
            self.assertAlmostEqual(enemy.slow_amount, 0 if boss else 0.55)
        run.sim_time = 0.5
        self.game.tick_enemies(0.5)
        self.assertAlmostEqual(run.enemies[0].progress, 0.225)
        self.assertAlmostEqual(run.enemies[1].progress, 0.5)

    def test_multi_target_hits_and_unique_enemy_ids(self):
        for kind in ("cannon", "chain"):
            run = self.new_run()
            sx, sy = run.starts[0]
            tower = Tower(kind, sx, sy, id=1)
            run.towers = [tower]
            for _ in range(3):
                self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 100, 0))
            removed_id = run.enemies.pop(0).id
            self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 100, 0))
            ids = [e.id for e in run.enemies]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertNotIn(removed_id, ids)
            self.game.tick_towers(0.1)
            self.assertEqual(tower.shots, 1)
            self.assertEqual(tower.hits, 3 if kind == "cannon" else 2)

    def test_targeting_follows_actual_route_distance(self):
        run = self.new_run()
        # The upper enemy looks close to the exit but must travel around a U.
        run.grid = [[0] * 7 for _ in range(5)]
        for x in range(1, 6):
            run.grid[1][x] = run.grid[3][x] = 1
        run.grid[2][1] = 1
        run.starts, run.exits = [(5, 1)], [(5, 3)]
        early = Enemy(5, 1, 100, 100, 1, path_goal=(5, 3), id=1)
        late = Enemy(3, 3, 100, 100, 1, path_goal=(5, 3), id=2)
        run.enemies = [early, late]
        tower = Tower("sniper", 4, 2)
        self.assertIs(self.game.tower_targets(tower)[0], late)
        tower.target_mode = "Last"
        self.assertIs(self.game.tower_targets(tower)[0], early)
        self.assertEqual(self.game.routes().next_step((5, 1), (5, 3)), (4, 1))
        previous = self.game.routes()
        run.grid = [row[:] for row in run.grid]
        self.assertIsNot(previous, self.game.routes())

    def test_debug_and_ranked_leaderboards(self):
        run = self.new_run()
        jump = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_0)
        self.game.handle_game_event(jump)
        self.assertEqual(run.wave, 1)
        self.game.debug = True
        self.game.handle_game_event(jump)
        self.assertEqual(run.wave, 50)
        self.assertFalse(run.ranked)
        self.game.end_run()
        enter = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        self.game.handle_name_event(enter)
        self.assertEqual(self.game.get_board("Single Path", "Normal"), [])
        self.game.debug = False
        run = self.new_run()
        run.wave = 7
        self.game.end_run()
        self.game.handle_name_event(enter)
        self.assertEqual(self.game.get_board("Single Path", "Normal")[0]["score"], 7)
        self.assertEqual(self.game.get_board("Single Path", "Hard"), [])
        self.assertFalse(Path("td_leaderboards.json").exists())
        self.game.draw_leaderboards()
