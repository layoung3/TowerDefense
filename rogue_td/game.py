"""Game initialization, state transitions and main loop."""

import argparse
from uuid import uuid4
import pygame
from typing import (
    List,
    Optional,
)
from .config import (
    VERSION,
    SCREEN_W,
    SCREEN_H,
    FPS,
    COMBAT,
    DIFFICULTIES,
)
from .models import (
    TowerSpec,
    FloatingText,
    Projectile,
    RunState,
)


from .account import AccountMixin, LOADOUT_LIMIT
from .maps import MapMixin
from .persistence import PersistenceMixin
from .waves import WaveMixin
from .enemies import EnemyMixin
from .towers import TowerMixin
from .combat import CombatMixin
from .progression import ProgressionMixin
from .effects import EffectsMixin
from .rendering import RenderingMixin
from .input import InputMixin
from .pathfinding import RouteCache


class RogueTD(
    AccountMixin,
    MapMixin,
    PersistenceMixin,
    WaveMixin,
    EnemyMixin,
    TowerMixin,
    CombatMixin,
    ProgressionMixin,
    EffectsMixin,
    RenderingMixin,
    InputMixin,
):
    """Game initialization, state transitions and main loop."""

    def __init__(self, debug=False):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption(VERSION)
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("consolas", 18)
        self.font_small = pygame.font.SysFont("consolas", 16)
        self.font_big = pygame.font.SysFont("consolas", 28)
        self.running = True
        self.debug = debug
        self._route_cache = None
        self.state = "menu"
        self.menu_sel = 0
        self.mode_sel = 0
        self.diff_sel = 1
        self.selected_tkey = None
        self.sidebar_scroll = 0
        self.sidebar_scroll_max = 0
        self._last_log = ""
        self.ftexts: List[FloatingText] = []
        self.projectiles: List[Projectile] = []
        # Tower catalog: cost, damage, attacks per second, range, and special traits.
        self.specs = {
            "arrow": TowerSpec("arrow", "Arrow", 50, 9, 1.3, 4, (100, 190, 255)),
            "cannon": TowerSpec(
                "cannon", "Cannon", 90, 22, 0.40, 6, (220, 170, 90), splash=2
            ),
            "frost": TowerSpec(
                "frost", "Frost", 60, 5, 0.9, 4, (160, 220, 255), slow=0.45
            ),
            "storm": TowerSpec("storm", "Storm", 110, 6, 2.2, 5, (200, 120, 240)),
            "poison": TowerSpec("poison", "Poison", 70, 3, 1.0, 4, (120, 220, 120)),
            "chain": TowerSpec("chain", "Chain", 120, 5, 1.6, 4, (200, 200, 120)),
            "sniper": TowerSpec("sniper", "Sniper", 140, 28, 0.35, 7, (220, 120, 160)),
        }
        self.short = {
            "arrow": "A",
            "cannon": "C",
            "frost": "F",
            "storm": "S",
            "poison": "P",
            "chain": "Ch",
            "sniper": "Sn",
        }
        self.run: Optional[RunState] = None
        self.loadout_draft = []
        self.loadout_status = ""
        self.load_profile()
        self.load_save_if_exists()

    def new_run(self, mode, loadout=None):
        keys = list(self.profile.loadout if loadout is None else loadout)
        if (not 1 <= len(keys) <= LOADOUT_LIMIT or len(set(keys)) != len(keys)
                or not set(keys).issubset(self.profile.unlocked)):
            raise ValueError("Invalid run loadout")
        diff = DIFFICULTIES[self.diff_sel]
        layout = self.new_map(mode)
        base_coins = {"Easy": 240, "Normal": 180, "Hard": 150}[diff]
        lives = {"Easy": 30, "Normal": 20, "Hard": 15}[diff]
        self.run = RunState(
            mode=mode,
            ranked=not self.debug,
            run_id=uuid4().hex,
            legacy_loadout=False,
            loadout=keys,
            unlocked={key: key in keys for key in self.specs},
            difficulty=diff,
            coins=base_coins,
            lives=lives,
            grid=layout.grid,
            starts=layout.starts,
            exits=layout.exits,
            route_plan=layout.routes,
            route_policy=layout.policy,
            map_seed=layout.seed,
        )
        self.selected_tkey = None
        self.sidebar_scroll = 0
        self.ftexts.clear()
        self.projectiles.clear()
        self.state = "game"
        self.clear_save()
        self.log(f"{diff} run started")

    def routes(self):
        """Reuse route fields until the grid is replaced or a save is loaded."""
        if self._route_cache is None or self._route_cache.grid is not self.run.grid:
            self._route_cache = RouteCache(self.run.grid)
        return self._route_cache

    def continue_run(self):
        if self.run:
            if self.debug:
                self.run.ranked = False
            self.state = "game"

    def end_run(self):
        if not self.run:
            return
        self.state = "name_entry"
        self.run.name_entry = ""
        self.clear_save()

    def log(self, msg):
        self._last_log = msg

    def update_game(self, dt):
        r = self.run
        if r is None or self.state != "game":
            return

        # Repeat the same simulation step at 2x rather than doubling movement
        # alone. Cooldowns, spawns, status effects and movement share this clock.
        steps = 2 if r.fast else 1
        for _ in range(steps):
            if self.state != "game" or r.phase != COMBAT or r.ui_mode != "none":
                break
            r.sim_time += dt
            self.tick_towers(dt)
            self.tick_enemies(dt)

        # Cosmetic effects can finish during the build phase.
        visual_dt = dt * steps
        for ft in self.ftexts[:]:
            ft.ttl -= visual_dt
            ft.y += ft.vy * visual_dt
            if ft.ttl <= 0:
                self.ftexts.remove(ft)
        for p in self.projectiles[:]:
            p.ttl -= visual_dt
            if p.ttl <= 0:
                self.projectiles.remove(p)

    def run_loop(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.save_run()
                    self.running = False
                if self.state == "menu":
                    self.handle_menu_event(ev)
                elif self.state == "leaderboard":
                    self.handle_leader_event(ev)
                elif self.state == "loadout":
                    self.handle_loadout_event(ev)
                elif self.state == "name_entry":
                    self.handle_name_event(ev)
                elif self.state == "game":
                    self.handle_game_event(ev)
            if self.state == "menu":
                self.draw_menu()
            elif self.state == "leaderboard":
                self.draw_leaderboards()
            elif self.state == "loadout":
                self.draw_loadout()
            elif self.state == "name_entry":
                self.draw_name_entry()
            elif self.state == "game":
                self.update_game(dt)
                self.draw_game()
            pygame.display.flip()
        pygame.quit()


def main():
    parser = argparse.ArgumentParser(description="Rogue TD")
    parser.add_argument("--debug", action="store_true", help="Enable unranked development controls")
    RogueTD(debug=parser.parse_args().debug).run_loop()
