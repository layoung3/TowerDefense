"""Representative behavior tests for the modular game, using headless SDL."""

import json
from dataclasses import replace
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
from rogue_td.account import PROFILE_PATH, LOADOUT_LIMIT
from rogue_td.tower_menu import menu_layout
from rogue_td.targeting import TARGET_MODES, PRIORITIES
from rogue_td.maps import generate_map
from rogue_td.spawning import plan_spawns, validate_schedule
from rogue_td.models import Enemy, PoisonEffect, SpawnGroup, SpawnLane, SpawnTicket, Tower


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

    def test_wave_preview_matches_expected_boss_cadence(self):
        self.new_run()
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

    def test_upgrade_relic_and_no_in_run_unlock(self):
        run = self.new_run()
        run.coins = 10000
        tower = self.place_arrow()
        self.game.place_tower(tower.gx, tower.gy)
        self.game.open_upgrades()
        self.game.draw_game()
        self.game.apply_upgrade_choice(0)
        self.assertGreater(tower.dmg_mod, 0)
        self.game.open_unlocks()
        self.assertEqual(run.ui_mode, "none")
        self.assertFalse(run.unlocked["frost"])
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
        self.assertEqual(normal, replace(fast, run_id=normal.run_id))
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
        self.assertEqual((run.coins - coins, run.score - score), (4, 3))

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

    def test_schema_two_save_migrates_without_inventing_poison_credit(self):
        run = self.new_run()
        tower = self.place_arrow()
        self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 20, 1))
        run.enemies[0].dots = [PoisonEffect(2.0, 5.0, tower.id, 0)]
        self.assertTrue(self.game.save_run())
        data = json.loads(Path(SAVE_PATH).read_text())
        # Recreate the CP02A save shape, which lacked source IDs and ranking.
        data["schema"] = 2
        old = data["run"]
        for key in ("ranked", "next_tower_id", "next_enemy_id", "route_plan", "route_policy", "map_seed", "show_arrows", "spawn_lanes", "fallen_skeletons", "run_id", "legacy_loadout", "loadout", "tower_purchases"):
            old.pop(key)
        for t in old["towers"]:
            t.pop("id")
            t.pop("kills")
            for field in ("purchase_price", "gold_generated", "support_assists", "income_upgrade", "aura_upgrade", "placed_wave"):
                t.pop(field)
        for e in old["enemies"]:
            e.pop("slow_amount")
            e.pop("route_id")
            e.pop("route_index")
            for field in ("barrier", "barrier_max", "ability_ready_at", "summons_left", "revives_left", "revive_at"):
                e.pop(field)
            e["dots"] = [[d["dps"], d["until"]] for d in e["dots"]]
        Path(SAVE_PATH).write_text(json.dumps(data), encoding="utf-8")
        restored = RogueTD()
        self.assertIsNotNone(restored.run)
        self.assertFalse(restored.run.ranked)
        self.assertTrue(restored.run.legacy_loadout)
        self.assertEqual(restored.run.coins, run.coins)
        self.assertEqual(restored.run.enemies[0].dots[0].tower_id, 0)
        restored.run.coins = 1000
        restored.open_unlocks()
        restored.apply_unlock_choice(0)
        self.assertTrue(restored.run.unlocked["frost"])
        self.assertEqual(restored.profile.currency, 0)
        self.assertTrue(restored.save_run())
        self.assertEqual(json.loads(Path(SAVE_PATH).read_text())["schema"], 9)

    def test_poison_from_sold_tower_cannot_credit_replacement(self):
        run = self.new_run()
        tower = self.place_arrow()
        self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 1, 0))
        enemy = run.enemies[0]
        enemy.dots = [PoisonEffect(2.0, 2.5, tower.id, 0)]
        self.game.sell_tower(tower.gx, tower.gy)
        self.game.place_tower(tower.gx, tower.gy)
        replacement = run.towers[0]
        self.assertNotEqual(replacement.id, tower.id)
        coins = run.coins
        run.sim_time = 1.0
        self.game.tick_enemies(1.0)
        self.assertNotIn(enemy, run.enemies)
        self.assertEqual(run.coins - coins, 4)
        self.assertEqual((replacement.kills, replacement.xp, replacement.dmg_done), (0, 0, 0))

    def test_all_modes_through_bosses_modifiers_and_relic_wave(self):
        # A deterministic budget-limited smoke playthrough, not a balance benchmark.
        for mode, seed, difficulty in (("Single Path", 12345, 0),
                                       ("Multi Entrances", 2026, 1),
                                       ("Branching Path", 777, 2)):
            with self.subTest(mode=mode, difficulty=difficulty):
                self.game.diff_sel = difficulty
                run = self.new_run(mode, seed)
                boss_wins = []
                path = [(x, y) for y, row in enumerate(run.grid)
                        for x, tile in enumerate(row) if tile == 1]
                pads = [(x, y) for y, row in enumerate(run.grid)
                        for x, tile in enumerate(row) if tile == 2]
                for wave in range(1, 16):
                    # Deliberately invest in existing towers before expanding.
                    # The early-balance comparison exposed that copy-only play is
                    # no longer a reliable way to defeat every boss.
                    if wave >= 3:
                        for choice in (0, 1):
                            eligible = [t for t in run.towers
                                        if run.coins >= self.game.upgrade_cost(t)]
                            if not eligible:
                                break
                            tower = max(eligible, key=lambda t: (
                                sum((x-t.gx)**2 + (y-t.gy)**2 <= self.game.calc_stats(t)[2]**2
                                    for x, y in path) * self.game.calc_stats(t)[0]
                                * self.game.calc_stats(t)[1] / self.game.upgrade_cost(t)))
                            self.game.place_tower(tower.gx, tower.gy)
                            self.game.open_upgrades()
                            self.game.apply_upgrade_choice(choice)
                    # Spend only earned coins. Prefer coverage of less defended tiles.
                    while True:
                        affordable = [k for k in ("arrow", "cannon") if run.coins >= self.game.purchase_cost(k)]
                        if not affordable:
                            break
                        kind = "cannon" if wave >= 4 and "cannon" in affordable else affordable[0]
                        spec = self.game.specs[kind]
                        occupied = {(t.gx, t.gy) for t in run.towers}
                        available = [p for p in pads if p not in occupied]
                        if not available:
                            break
                        def coverage(p):
                            return sum(
                                1 / (1 + sum((x-t.gx)**2 + (y-t.gy)**2 <=
                                             self.game.specs[t.tkey].rng**2
                                             for t in run.towers))
                                for x, y in path
                                if (x-p[0])**2 + (y-p[1])**2 <= spec.rng**2
                            )
                        x, y = max(available, key=coverage)
                        self.game.selected_tkey = kind
                        self.game.place_tower(x, y)
                    # Reserve the strongest single-target towers for the boss.
                    for tower in run.towers:
                        tower.prio = "None"
                    if wave % 5 == 0:
                        for tower in sorted(run.towers, key=lambda t: self.game.calc_stats(t)[0] * self.game.calc_stats(t)[1], reverse=True)[:3]:
                            tower.prio = "Boss"
                    self.game.start_wave()
                    boss_defeated = False
                    for _ in range(5000):
                        self.game.update_game(0.1)
                        boss_defeated |= run.boss_defeated
                        if run.wave > wave or self.game.state != "game":
                            break
                    self.assertEqual(run.wave, wave + 1, (mode, wave, run.lives))
                    self.assertGreater(run.lives, 0)
                    self.assertEqual(run.ui_mode, "recap")
                    earned = wave % 5 == 0 and boss_defeated
                    self.assertEqual(run.ui_data["pending_relic"], earned)
                    if earned:
                        boss_wins.append(wave)
                    self.game.draw_game()
                    self.game.handle_game_event(
                        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
                    if earned:
                        self.assertEqual(run.ui_mode, "relic")
                        self.game.apply_relic_choice(0)
                    else:
                        self.assertEqual(run.ui_mode, "none")
                self.assertEqual(self.game.profile.boss_claims.get(run.run_id, []), boss_wins)
                if difficulty < 2:
                    self.assertEqual(boss_wins, [5, 10, 15])
                else:
                    self.assertTrue(boss_wins, "Hard starter strategy must defeat at least one boss")
                print(f"Smoke playthrough: {mode} / {run.difficulty}; 15 waves cleared; {run.lives} lives remaining; bosses defeated {boss_wins}")

    def test_explicit_routes_follow_both_branches_and_resume(self):
        run = self.new_run("Branching Path", 42)
        self.assertEqual(len(run.route_plan), 2)
        for _ in range(20):
            self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 100, 1))
        self.assertEqual({enemy.route_id for enemy in run.enemies}, {0, 1})
        for _ in range(15):
            run.sim_time += 1
            self.game.tick_enemies(1)
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        self.assertEqual(restored.run.route_plan, run.route_plan)
        self.assertEqual(restored.run.enemies, run.enemies)
        for enemy in restored.run.enemies:
            route = restored.run.route_plan[enemy.route_id].points
            self.assertEqual((enemy.gx, enemy.gy), route[enemy.route_index])
            self.assertEqual(restored.remaining_route(enemy),
                             len(route) - 1 - enemy.route_index - enemy.progress)
        for _ in range(100):
            if not restored.run.enemies:
                break
            restored.run.sim_time += 1
            restored.tick_enemies(1)
        self.assertFalse(restored.run.enemies)

    def test_independent_spawns_and_blocked_entrance(self):
        run = self.new_run("Multi Entrances", 123)
        self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 100, 0))
        run.spawn_groups = [SpawnGroup("grunt", 3, 100, 1)]
        run.spawn_lanes = [SpawnLane(i, 0, []) for i in range(len(run.starts))]
        run.spawn_lanes[0].pending = [SpawnTicket(0, 3.0)]
        run.spawn_lanes[1].pending = [SpawnTicket(0, 3.0), SpawnTicket(0, 3.0)]
        self.game.tick_spawns()
        self.assertEqual(run.spawn_groups[0].count, 2)
        self.assertEqual((run.enemies[-1].gx, run.enemies[-1].gy), run.starts[1])
        self.assertEqual(len(run.spawn_lanes[0].pending), 1)
        run.enemies.clear()
        run.sim_time = 3.0
        self.game.tick_spawns()
        self.assertEqual(run.spawn_groups[0].count, 0)
        self.assertEqual(len(run.enemies), 2)
        self.assertEqual({(e.gx, e.gy) for e in run.enemies}, set(run.starts[:2]))

    def test_arrow_toggle_persists(self):
        run = self.new_run("Branching Path")
        self.assertTrue(run.show_arrows)
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_a))
        self.assertFalse(run.show_arrows)
        self.assertTrue(self.game.save_run())
        self.assertFalse(RogueTD().run.show_arrows)

    def test_wave_budget_preview_and_boss_rotation(self):
        run = self.new_run("Multi Entrances", 123)
        seen_bosses = set()
        for wave in range(1, 31):
            groups = self.game.composition_for_wave(wave)
            count = self.game.base_wave_params(wave)[0]
            self.assertEqual(sum(g.count for g in groups if not g.boss), count)
            self.assertEqual(groups, self.game.composition_for_wave(wave))
            if wave % 5 == 0:
                seen_bosses.add(self.game.boss_for_wave(wave))
                self.assertEqual(self.game.next_boss_warning(wave - 3)[0], wave)
        self.assertEqual(len(seen_bosses), 3)
        self.assertNotEqual(self.game.wave_modifier(8)[0], "Normal")
        self.assertIn("healer", [g.etype for g in self.game.composition_for_wave(6)])

    def test_new_enemy_abilities_and_boss_barrier(self):
        run = self.new_run()
        for key in ("grunt", "healer", "regenerator", "commander", "aegis_keeper", "brood_marshal"):
            self.game.spawn_enemy(0, SpawnGroup(key, 1, 100, 0,
                                               boss=key in ("aegis_keeper", "brood_marshal")))
        grunt, healer, regen, commander, aegis, brood = run.enemies
        grunt.hp = regen.hp = 50
        self.game.tick_enemy_ability(regen, 1)
        self.assertEqual(regen.hp, 52)
        self.assertEqual(self.game.movement_multiplier(grunt), 1.15)
        run.sim_time = 3
        self.game.tick_enemy_ability(healer, 1)
        self.assertEqual(grunt.hp, 62)
        tower = Tower("arrow", 1, 1)
        self.game.deal_damage(tower, aegis, 20, self.game.specs["arrow"])
        self.assertEqual((aegis.hp, aegis.barrier), (100, 15))
        run.sim_time = 5
        self.game.tick_enemy_ability(brood, 1)
        escort = run.enemies[-1]
        self.assertEqual((escort.route_id, escort.route_index), (brood.route_id, brood.route_index))
        self.assertEqual(brood.summons_left, 1)
        self.assertTrue(self.game.save_run())
        self.assertEqual(RogueTD().run.enemies, run.enemies)

    def test_crossing_movement_keeps_each_assigned_route(self):
        layout = next(m for seed in range(100)
                      if len((m := generate_map("Multi Entrances", seed)).routes) == 2
                      and len(set(m.routes[0].points) & set(m.routes[1].points)) == 1)
        with patch.object(self.game, "new_map", return_value=layout):
            self.game.new_run("Multi Entrances")
        run = self.game.run
        shared = next(iter(set(layout.routes[0].points) & set(layout.routes[1].points)))
        expected = []
        for i, route in enumerate(layout.routes):
            self.game.spawn_enemy(i, SpawnGroup("grunt", 1, 100, 1))
            enemy = run.enemies[-1]
            before = route.points.index(shared) - 1
            enemy.route_index = before
            enemy.gx, enemy.gy = route.points[before]
            expected.append(route.points[before + 2])
        self.game.tick_enemies(1)
        self.assertEqual([(e.gx, e.gy) for e in run.enemies], [shared, shared])
        self.game.tick_enemies(1)
        self.assertEqual([(e.gx, e.gy) for e in run.enemies], expected)

    def test_schedule_budget_and_reproducibility(self):
        run = self.new_run("Multi Entrances", 123)
        groups = self.game.composition_for_wave(18)
        for entrances in (1, 2, 3):
            lanes = plan_spawns(groups, entrances, 123, 18, 10, self.game.spawn_gap_for_wave)
            self.assertEqual(lanes, plan_spawns(groups, entrances, 123, 18, 10, self.game.spawn_gap_for_wave))
            validate_schedule(lanes, groups, entrances)
            self.assertEqual(sum(len(lane.pending) for lane in lanes), sum(g.count for g in groups))
            if entrances > 1:
                self.assertGreater(len({lane.next_at for lane in lanes}), 1)

    def test_combat_construction_upgrade_and_save(self):
        run = self.new_run()
        run.coins = 1000
        self.game.start_wave()
        tower = self.place_arrow()
        self.assertEqual(run.phase, COMBAT)
        self.assertIn(tower, run.towers)
        self.game.place_tower(tower.gx, tower.gy)
        self.game.open_upgrades()
        self.assertEqual(run.ui_mode, "upgrade")
        clock = run.sim_time
        self.game.update_game(1)
        self.assertEqual(run.sim_time, clock)
        coins = run.coins
        self.game.sell_tower(tower.gx, tower.gy)
        self.assertEqual(run.coins, coins)
        self.game.apply_upgrade_choice(0)
        self.assertAlmostEqual(tower.dmg_mod, 0.1)
        self.game.open_unlocks()
        self.assertEqual(run.ui_mode, "none")
        self.assertFalse(run.unlocked["frost"])
        self.game.selected_tkey = "cannon"
        x, y = next((x, y) for y, row in enumerate(run.grid) for x, tile in enumerate(row)
                    if tile == 2 and (x, y) != (tower.gx, tower.gy))
        self.game.place_tower(x, y)
        self.assertEqual(len(run.towers), 2)
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_i))
        self.game.draw_game()
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        self.assertEqual(restored.run.phase, COMBAT)
        self.assertEqual(restored.run.ui_mode, "wave_info")
        restored.continue_run()
        restored.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_i))
        restored.update_game(0.1)
        self.assertGreater(restored.run.sim_time, clock)

    def test_schema_four_active_wave_migrates_remaining_spawns(self):
        run = self.new_run("Multi Entrances", 123)
        self.game.start_wave()
        for _ in range(50):
            self.game.update_game(0.1)
        remaining = sum(g.count for g in run.spawn_groups)
        self.assertGreater(remaining, 0)
        self.assertTrue(self.game.save_run())
        data = json.loads(Path(SAVE_PATH).read_text())
        # Recreate the v1.7.0 schema: no entrance schedules or ability state.
        data["schema"] = 4
        old = data["run"]
        old.pop("spawn_lanes")
        old.pop("show_arrows")
        old.pop("fallen_skeletons")
        for field in ("run_id", "legacy_loadout", "loadout"):
            old.pop(field)
        for enemy in old["enemies"]:
            for field in ("barrier", "barrier_max", "ability_ready_at", "summons_left", "revives_left", "revive_at"):
                enemy.pop(field)
        Path(SAVE_PATH).write_text(json.dumps(data), encoding="utf-8")
        restored = RogueTD()
        self.assertIsNotNone(restored.run)
        self.assertEqual(restored.run.route_plan, run.route_plan)
        self.assertEqual(restored.run.enemies, run.enemies)
        self.assertTrue(restored.run.show_arrows)
        self.assertTrue(restored.run.legacy_loadout)
        restored.continue_run()
        restored.update_game(0.1)
        self.assertEqual(sum(g.count for g in restored.run.spawn_groups), remaining)
        validate_schedule(restored.run.spawn_lanes, restored.run.spawn_groups, len(run.starts))
        self.assertTrue(restored.save_run())
        self.assertEqual(json.loads(Path(SAVE_PATH).read_text())["schema"], 9)

    def test_targeting_and_priority_menu_choices(self):
        run = self.new_run()
        tower = self.place_arrow()
        self.game.place_tower(tower.gx, tower.gy)
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t))
        self.assertEqual(run.ui_mode, "targeting")
        self.game.draw_game()
        index = next(i for i, option in enumerate(TARGET_MODES) if option[0] == "Highest Armor")
        _, buttons, _ = menu_layout(run)
        self.game.handle_game_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=buttons[index].center))
        self.assertEqual(tower.target_mode, "Highest Armor")
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_y))
        self.game.draw_game()
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        self.assertEqual(restored.run.ui_mode, "priority")
        self.assertIs(restored.run.ui_data["tower"], restored.run.towers[0])
        restored.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_0))
        self.assertEqual(restored.run.towers[0].prio, "Skeleton")

    def test_target_rules_and_priority_fallback(self):
        run = self.new_run()
        tower = self.place_arrow()
        sx, sy = run.starts[0]
        tower.gx, tower.gy = sx, sy
        for key, hp, armor, boss in (("grunt", 100, 0, False), ("shield", 60, 3, False),
                                     ("iron_warden", 70, 5, True), ("aegis_keeper", 40, 1, True)):
            self.game.spawn_enemy(0, SpawnGroup(key, 1, hp, 1, armor, boss))
        grunt, shield, warden, aegis = run.enemies
        tower.target_mode = "Highest Health"
        self.assertIs(self.game.tower_targets(tower)[0], grunt)
        tower.target_mode = "Lowest Health"
        self.assertIs(self.game.tower_targets(tower)[0], aegis)
        tower.target_mode = "Highest Armor"
        self.assertIs(self.game.tower_targets(tower)[0], warden)
        tower.prio = "Shield"
        self.assertIs(self.game.tower_targets(tower)[0], shield)
        tower.target_mode = "Highest Shield"
        self.assertIs(self.game.tower_targets(tower)[0], aegis)
        tower.prio = "Healer"
        self.assertIs(self.game.tower_targets(tower)[0], aegis)
        tower.prio = "Boss"
        tower.target_mode = "Highest Health"
        self.assertIs(self.game.tower_targets(tower)[0], warden)

    def test_skeleton_revives_once_and_waits_for_wave_completion(self):
        run = self.new_run("Branching Path")
        tower = self.place_arrow()
        run.phase = COMBAT
        self.game.spawn_enemy(0, SpawnGroup("skeleton", 1, 20, 1))
        skeleton = run.enemies[0]
        self.game.tick_enemies(1)
        location = (skeleton.gx, skeleton.gy, skeleton.route_id, skeleton.route_index, skeleton.progress)
        coins = run.coins
        self.game.deal_damage(tower, skeleton, 100, self.game.specs["arrow"])
        self.assertEqual(run.enemies, [])
        self.assertEqual(run.fallen_skeletons, [skeleton])
        self.assertEqual((run.coins, tower.kills), (coins, 0))
        run.sim_time = 2.9
        self.game.tick_enemies(0.1)
        self.assertEqual(run.wave_clear_at, 0)
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        restored.continue_run()
        run = restored.run
        run.sim_time = 3
        restored.tick_enemies(0.1)
        skeleton = run.enemies[0]
        self.assertEqual((skeleton.gx, skeleton.gy, skeleton.route_id, skeleton.route_index, skeleton.progress), location)
        self.assertEqual((skeleton.hp, skeleton.revives_left), (10, 0))
        self.assertFalse(run.fallen_skeletons)
        restored.deal_damage(run.towers[0], skeleton, 100, restored.specs["arrow"])
        self.assertEqual((run.coins, run.towers[0].kills), (coins + 4, 1))
        self.assertFalse(run.fallen_skeletons)
        self.assertFalse(run.enemies)
        restored.tick_enemies(0.1)
        self.assertGreater(run.wave_clear_at, run.sim_time)

    def test_sidebar_scroll_and_placement_cancel(self):
        run = self.new_run()
        run.wave = 50
        tower = self.place_arrow()
        self.game.place_tower(tower.gx, tower.gy)
        self.game.draw_game()
        self.assertGreater(self.game.sidebar_scroll_max, 0)
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_PAGEDOWN))
        self.assertGreater(self.game.sidebar_scroll, 0)
        self.game.scroll_sidebar(100000)
        self.assertEqual(self.game.sidebar_scroll, self.game.sidebar_scroll_max)
        with patch("pygame.mouse.get_pos", return_value=(1270, 300)):
            self.game.handle_game_event(pygame.event.Event(pygame.MOUSEWHEEL, y=1))
        self.assertLess(self.game.sidebar_scroll, self.game.sidebar_scroll_max)
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1))
        self.assertEqual(self.game.selected_tkey, "arrow")
        self.assertFalse(tower.selected)
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertIsNone(self.game.selected_tkey)
        self.assertEqual(self.game.state, "game")
        with patch("pygame.mouse.get_pos", return_value=(100, 100)), patch("pygame.draw.circle") as circle:
            self.game.draw_grid()
            circle.assert_not_called()
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertEqual(self.game.state, "menu")

    def resolve_test_wave(self, game):
        # Exercise the actual wave-clear delay rather than granting rewards directly.
        game.tick_enemies(0)
        game.run.sim_time += 2
        game.tick_enemies(0)

    def test_boss_tokens_persist_and_cannot_be_reclaimed(self):
        run = self.new_run()
        run.wave = 5
        tower = self.place_arrow()
        self.game.start_wave()
        for group in run.spawn_groups:
            group.count = 0
        run.spawn_lanes.clear()
        self.game.spawn_enemy(0, SpawnGroup("iron_warden", 1, 20, 0, boss=True))
        self.game.spawn_enemy(0, SpawnGroup("grunt", 1, 20, 0))
        self.assertTrue(self.game.save_run())
        self.game.deal_damage(tower, run.enemies[0], 100, self.game.specs["arrow"])
        self.assertEqual(self.game.profile.currency, 0)
        self.assertTrue(run.boss_defeated)
        self.game.finish_wave()
        self.assertEqual(run.wave, 5)
        # Save after the boss dies but before the other enemies are defeated.
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        self.assertTrue(restored.run.boss_defeated)
        self.assertEqual(restored.profile.currency, 0)
        restored.deal_damage(restored.run.towers[0], restored.run.enemies[0], 100, restored.specs["arrow"])
        self.resolve_test_wave(restored)
        self.assertEqual(restored.profile.currency, 1)
        self.assertTrue(restored.run.ui_data["pending_relic"])
        self.assertEqual(restored.run.ui_data["boss_tokens"], 1)
        # Reloading the pre-clear save cannot claim the same boss wave twice.
        replay = RogueTD()
        replay.deal_damage(replay.run.towers[0], replay.run.enemies[0], 100, replay.specs["arrow"])
        self.resolve_test_wave(replay)
        self.assertEqual(replay.profile.currency, 1)
        self.assertTrue(replay.run.ui_data["pending_relic"])
        replay.run.wave = 10
        replay.run.ui_mode = "none"
        replay.run.ui_data.clear()
        replay.start_wave()
        for group in replay.run.spawn_groups:
            group.count = 0
        replay.run.spawn_lanes.clear()
        replay.spawn_enemy(0, SpawnGroup("aegis_keeper", 1, 20, 0, boss=True))
        replay.deal_damage(replay.run.towers[0], replay.run.enemies[0], 100, replay.specs["arrow"])
        self.assertEqual(replay.profile.currency, 1)
        self.resolve_test_wave(replay)
        self.assertEqual(replay.profile.currency, 3)
        self.assertTrue(replay.purchase_tower("frost"))
        self.assertEqual(replay.profile.currency, 2)
        self.assertFalse(replay.purchase_tower("frost"))
        self.assertFalse(replay.purchase_tower("sniper"))
        self.assertTrue(replay.save_loadout(["frost", "arrow"]))
        again = RogueTD()
        self.assertEqual(again.profile.loadout, ["frost", "arrow"])
        self.assertEqual(again.profile.currency, 2)
        self.assertFalse(again.run.unlocked["frost"])
        self.assertEqual(again.run.loadout, ["arrow", "cannon"])

    def test_boss_wave_reward_requires_survival_and_boss_defeat(self):
        for case in ("boss_escaped", "lost_after_boss", "pending_skeleton"):
            run = self.new_run()
            run.wave = 10
            tower = self.place_arrow()
            self.game.start_wave()
            for group in run.spawn_groups:
                group.count = 0
            run.spawn_lanes.clear()
            self.game.spawn_enemy(0, SpawnGroup("iron_warden", 1, 10, 0, boss=True))
            boss = run.enemies[0]
            if case == "boss_escaped":
                boss.gx, boss.gy = boss.path_goal
                self.resolve_test_wave(self.game)
                self.assertEqual(run.wave, 11)
                self.assertFalse(run.ui_data["pending_relic"])
            else:
                self.game.deal_damage(tower, boss, 100, self.game.specs["arrow"])
                if case == "lost_after_boss":
                    run.lives = 0
                    self.game.finish_wave()
                    self.assertEqual(run.wave, 10)
                else:
                    self.game.spawn_enemy(0, SpawnGroup("skeleton", 1, 10, 0))
                    self.game.deal_damage(tower, run.enemies[0], 100, self.game.specs["arrow"])
                    self.resolve_test_wave(self.game)
                    self.assertEqual(run.wave, 10)
                    self.assertTrue(run.fallen_skeletons)
            self.assertEqual(self.game.profile.currency, 0)

    def test_loadout_menu_and_slot_restrictions(self):
        self.game.profile.currency = 20
        for key in ("frost", "poison", "storm", "chain", "sniper"):
            self.assertTrue(self.game.purchase_tower(key))
        self.game.open_loadout(True)
        self.game.draw_loadout()
        for key in ("frost", "poison", "storm"):
            self.game.loadout_toggle(key)
        self.assertEqual(len(self.game.loadout_draft), LOADOUT_LIMIT)
        self.assertNotIn("storm", self.game.loadout_draft)
        self.game.loadout_toggle("arrow")
        self.game.loadout_toggle("storm")
        self.game.handle_loadout_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        run = self.game.run
        self.assertEqual(run.loadout, ["cannon", "frost", "poison", "storm"])
        self.assertFalse(run.unlocked["arrow"])
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1))
        self.assertEqual(self.game.selected_tkey, "cannon")
        self.game.handle_game_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_5))
        self.assertEqual(self.game.selected_tkey, "cannon")
        self.assertFalse(self.game.save_loadout([]))
        self.assertFalse(self.game.save_loadout(["arrow"] * 2))

    def test_debug_and_corrupt_profile_do_not_award_currency(self):
        self.game.debug = True
        run = self.new_run()
        run.wave = 5
        tower = self.place_arrow()
        self.game.start_wave()
        for group in run.spawn_groups:
            group.count = 0
        run.spawn_lanes.clear()
        self.game.spawn_enemy(0, SpawnGroup("iron_warden", 1, 20, 0, boss=True))
        self.game.deal_damage(tower, run.enemies[0], 100, self.game.specs["arrow"])
        self.resolve_test_wave(self.game)
        self.assertEqual(run.wave, 6)
        self.assertTrue(run.ui_data["pending_relic"])
        self.assertEqual(self.game.profile.currency, 0)
        self.assertFalse(Path(PROFILE_PATH).exists())
        Path(PROFILE_PATH).write_text("{broken", encoding="utf-8")
        restored = RogueTD()
        self.assertTrue(restored.profile_read_only)
        self.assertFalse(restored.save_loadout(["arrow"]))
        self.assertEqual(Path(PROFILE_PATH).read_text(), "{broken")

    def test_copy_price_refunds_and_saved_purchase_history(self):
        run = self.new_run()
        run.coins = 1000
        tower = self.place_arrow()
        self.assertEqual(tower.purchase_price, 50)
        self.assertEqual(self.game.purchase_cost("arrow"), 60)
        self.assertEqual(self.game.purchase_cost("cannon"), 90)
        x, y = next((x, y) for y, row in enumerate(run.grid) for x, tile in enumerate(row)
                    if tile == 2 and (x, y) != (tower.gx, tower.gy))
        self.game.place_tower(x, y)
        self.assertEqual(run.towers[-1].purchase_price, 60)
        self.assertEqual(self.game.purchase_cost("arrow"), 70)
        coins = run.coins
        self.game.sell_tower(x, y)
        self.assertEqual(run.coins, coins + 36)
        self.assertEqual(self.game.purchase_cost("arrow"), 70)
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        self.assertEqual(restored.purchase_cost("arrow"), 70)
        self.assertEqual(restored.run.tower_purchases, {"arrow": 2})

    def support_run(self):
        self.game.profile.currency = 20
        for key in ("mint", "beacon", "ballista"):
            self.assertTrue(self.game.purchase_tower(key))
        self.game.new_run("Single Path", ["arrow", "mint", "beacon", "ballista"])
        run = self.game.run
        run.coins = 1000
        # Real placements on the existing map, near the same route segment.
        pads = [(x,y) for y,row in enumerate(run.grid) for x,cell in enumerate(row) if cell == 2]
        for x,y in pads:
            neighbors = [(nx,ny) for nx,ny in pads if (nx,ny) != (x,y) and (nx-x)**2+(ny-y)**2 <= 4]
            if len(neighbors) >= 3:
                break
        for key, (gx, gy) in zip(run.loadout, [(x,y), *neighbors[:3]]):
            self.game.selected_tkey = key
            self.game.place_tower(gx, gy)
        return run

    def test_mint_and_beacon_synergy_and_persistence(self):
        run = self.support_run()
        arrow, mint, beacon, ballista = run.towers
        self.assertEqual(len(run.towers), 4)
        self.assertFalse(self.game.save_loadout(["mint", "beacon"]))
        with self.assertRaises(ValueError):
            self.game.new_run("Single Path", ["mint", "beacon"])
        self.game.open_loadout(False)
        self.game.draw_loadout()
        self.game.state = "game"
        dmg, rate, reach = self.game.calc_stats(arrow)
        self.assertAlmostEqual(dmg, 9 * 1.15)
        self.assertAlmostEqual(rate, 1.3 * 1.10)
        # Overlapping support towers do not duplicate a kill bonus or stack auras.
        second = Tower("mint", mint.gx, mint.gy, id=99, income_upgrade=1)
        second_beacon = Tower("beacon", beacon.gx, beacon.gy, id=100)
        run.towers.extend([second, second_beacon])
        self.assertAlmostEqual(self.game.calc_stats(arrow)[0], dmg)
        self.game.spawn_enemy(0, SpawnGroup("skeleton", 1, 10, 0))
        enemy = run.enemies[0]
        enemy.gx, enemy.gy = mint.gx, mint.gy
        coins = run.coins
        self.game.deal_damage(arrow, enemy, 100, self.game.specs["arrow"])
        self.assertEqual(run.coins, coins)
        run.sim_time = 3
        self.game.revive_skeletons()
        self.game.deal_damage(arrow, enemy, 100, self.game.specs["arrow"])
        self.assertEqual(run.coins - coins, 7)
        self.assertEqual((mint.gold_generated, second.gold_generated), (0, 3))
        self.assertEqual((beacon.support_assists, second_beacon.support_assists), (1, 0))
        self.assertEqual(second.xp, 1)
        run.towers.remove(second)
        run.towers.remove(second_beacon)
        self.game.selected_tkey = None
        self.game.place_tower(mint.gx, mint.gy)
        self.game.open_upgrades()
        self.game.draw_game()
        self.game.apply_upgrade_choice(0)
        self.assertEqual(mint.income_upgrade, 1)
        self.game.place_tower(beacon.gx, beacon.gy)
        self.game.open_upgrades()
        self.game.apply_upgrade_choice(0)
        self.assertAlmostEqual(self.game.calc_stats(arrow)[0], 9 * 1.20)
        self.game.start_wave()
        # A newly built mid-wave Mint cannot collect the passive payout.
        pads = [(x,y) for y,row in enumerate(run.grid) for x,cell in enumerate(row) if cell == 2
                and not any((t.gx,t.gy)==(x,y) for t in run.towers)]
        self.game.selected_tkey = "mint"
        self.game.place_tower(*pads[0])
        late = run.towers[-1]
        for group in run.spawn_groups:
            group.count = 0
        run.spawn_lanes.clear()
        coins = run.coins
        self.resolve_test_wave(self.game)
        self.assertEqual(mint.gold_generated, 8)
        self.assertEqual(late.gold_generated, 0)
        self.assertGreater(run.coins, coins)
        self.assertTrue(self.game.save_run())
        restored = RogueTD()
        self.assertEqual(restored.run.towers, run.towers)
        self.assertEqual(restored.run.tower_purchases, run.tower_purchases)

    def test_ballista_penetration_and_support_towers_do_not_shoot(self):
        run = self.support_run()
        arrow, mint, beacon, ballista = run.towers
        self.game.spawn_enemy(0, SpawnGroup("iron_warden", 1, 1000, 0, armor=5, boss=True))
        enemy = run.enemies[0]
        self.game.deal_damage(ballista, enemy, 100, self.game.specs["ballista"])
        self.assertAlmostEqual(enemy.hp, 925)
        run.towers = [mint, beacon]
        enemy.gx, enemy.gy = mint.gx, mint.gy
        self.game.tick_towers(1)
        self.assertEqual((mint.shots, beacon.shots, enemy.hp), (0, 0, 925))
