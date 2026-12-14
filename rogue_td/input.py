"""Pygame keyboard and mouse event handling."""

import pygame
from .tower_menu import menu_options, menu_layout
from .account import LOADOUT_LIMIT, valid_loadout
from .tower_catalog import LEGACY_TOWERS
from .config import (
    SCREEN_W,
    SIDEBAR_W,
    GRID_W,
    GRID_H,
    MARGIN_X,
    MARGIN_Y,
    ALL_MODES,
    BUILD,
    DIFFICULTIES,
)


class InputMixin:
    """Pygame keyboard and mouse event handling."""

    def open_loadout(self, start_new):
        self.loadout_draft = list(self.profile.loadout)
        self.loadout_start_new = start_new
        self.state = "loadout"
        self.loadout_status = "Choose towers for your next run."

    def handle_menu_event(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_UP:
                self.menu_sel = (self.menu_sel - 1) % 5
            elif ev.key == pygame.K_DOWN:
                self.menu_sel = (self.menu_sel + 1) % 5
            elif ev.key == pygame.K_LEFT and self.menu_sel == 0:
                self.mode_sel = (self.mode_sel - 1) % len(ALL_MODES)
            elif ev.key == pygame.K_RIGHT and self.menu_sel == 0:
                self.mode_sel = (self.mode_sel + 1) % len(ALL_MODES)
            elif ev.key == pygame.K_d:
                self.diff_sel = (self.diff_sel + 1) % len(DIFFICULTIES)
            elif ev.key == pygame.K_RETURN:
                if self.menu_sel == 0:
                    self.open_loadout(True)
                elif self.menu_sel == 1 and self.run:
                    self.continue_run()
                elif self.menu_sel == 2:
                    self.state = "leaderboard"
                elif self.menu_sel == 3:
                    self.open_loadout(False)
                elif self.menu_sel == 4:
                    self.running = False

    def loadout_toggle(self, key):
        self.loadout_status = "Choose towers for your next run."
        if key not in self.profile.unlocked:
            self.loadout_status = "Locked — purchase it with boss tokens first."
        elif key in self.loadout_draft:
            self.loadout_draft.remove(key)
        elif len(self.loadout_draft) < LOADOUT_LIMIT:
            self.loadout_draft.append(key)
        else:
            self.loadout_status = f"Only {LOADOUT_LIMIT} slots. Remove a tower first."

    def handle_loadout_event(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.state = "menu"
            elif ev.key == pygame.K_RETURN:
                if not valid_loadout(self.loadout_draft, self.profile.unlocked):
                    self.loadout_status = "Select at least one unlocked attacking tower."
                    return
                if self.profile_read_only:
                    if self.loadout_start_new:
                        self.new_run(ALL_MODES[self.mode_sel], self.loadout_draft)
                    else:
                        self.state = "menu"
                    return
                if not self.save_loadout(self.loadout_draft):
                    self.loadout_status = "Could not save loadout."
                    return
                if self.loadout_start_new:
                    self.new_run(ALL_MODES[self.mode_sel], self.loadout_draft)
                else:
                    self.state = "menu"
            elif pygame.K_1 <= ev.key <= pygame.K_9 or ev.key == pygame.K_0:
                index = 9 if ev.key == pygame.K_0 else ev.key - pygame.K_1
                if index >= len(self.specs):
                    return
                key = list(self.specs)[index]
                if pygame.key.get_mods() & pygame.KMOD_SHIFT:
                    if self.purchase_tower(key):
                        self.loadout_status = f"{self.specs[key].name} permanently unlocked."
                    else:
                        self.loadout_status = self._last_log or "Already unlocked."
                else:
                    self.loadout_toggle(key)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for key, toggle_rect, buy_rect in self.loadout_rows():
                if toggle_rect.collidepoint(ev.pos):
                    self.loadout_toggle(key)
                    return
                if buy_rect.collidepoint(ev.pos):
                    if self.purchase_tower(key):
                        self.loadout_status = f"{self.specs[key].name} permanently unlocked."
                    else:
                        self.loadout_status = self._last_log or "Already unlocked."
                    return

    def handle_leader_event(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self.state = "menu"
            elif ev.key == pygame.K_d:
                self.diff_sel = (self.diff_sel + 1) % len(DIFFICULTIES)

    def handle_name_event(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_RETURN:
                name = self.run.name_entry.strip() or "Anonymous"
                if self.run.ranked and not self.debug:
                    self.add_leader(self.run.mode, name, self.run.wave, self.run.difficulty)
                self.clear_save()
                self.run = None
                self.state = "menu"
            elif ev.key == pygame.K_BACKSPACE:
                self.run.name_entry = self.run.name_entry[:-1]
            else:
                ch = ev.unicode
                if ch.isprintable() and len(self.run.name_entry) < 18:
                    self.run.name_entry += ch

    def handle_game_event(self, ev):
        r = self.run
        if ev.type == pygame.MOUSEWHEEL and r.ui_mode == "none":
            if pygame.mouse.get_pos()[0] >= SCREEN_W - SIDEBAR_W:
                self.scroll_sidebar(-ev.y * 54)
            return
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_a:
                r.show_arrows = not r.show_arrows
                return
            if ev.key == pygame.K_s:
                if self.save_run():
                    self.log("Saved.")
                return
            if r.ui_mode == "wave_info":
                if ev.key in (pygame.K_i, pygame.K_ESCAPE):
                    r.ui_mode = "none"
                return
            if ev.key == pygame.K_i and r.ui_mode == "none":
                r.ui_mode = "wave_info"
                return
            if r.ui_mode in ("upgrade", "targeting", "priority"):
                self.handle_tower_menu_key(ev.key)
                return
            if r.ui_mode == "unlock":
                if ev.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    r.ui_mode = "none"
                    r.ui_data.clear()
                    self.log("Unlock canceled.")
                elif ev.key in (
                    pygame.K_1,
                    pygame.K_2,
                    pygame.K_3,
                    pygame.K_4,
                    pygame.K_5,
                ):
                    key_to_idx = {
                        pygame.K_1: 0,
                        pygame.K_2: 1,
                        pygame.K_3: 2,
                        pygame.K_4: 3,
                        pygame.K_5: 4,
                    }
                    idx = key_to_idx.get(ev.key, -1)
                    if idx != -1:
                        self.apply_unlock_choice(idx)
                return
            if r.ui_mode == "recap":
                if ev.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE):
                    pending = r.ui_data.get("pending_relic", False)
                    r.ui_mode = "none"
                    r.ui_data.clear()
                    self.log("Recap closed.")
                    if pending:
                        self.open_relic_modal()
                return
            if r.ui_mode == "relic":
                if ev.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    idx = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2}[ev.key]
                    self.apply_relic_choice(idx)
                    return
                if ev.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    r.ui_mode = "none"
                    r.ui_data.clear()
                    self.log("Relic skipped.")
                    return
                return
            if ev.key == pygame.K_ESCAPE:
                if self.selected_tkey is not None:
                    self.selected_tkey = None
                    self.log("Placement canceled.")
                else:
                    self.save_run()
                    self.state = "menu"
            elif ev.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                self.scroll_sidebar(-240 if ev.key == pygame.K_PAGEUP else 240)
            elif ev.key == pygame.K_SPACE and r.phase == BUILD:
                self.start_wave()
            elif ev.key == pygame.K_f:
                r.fast = not r.fast
                self.log(f"Speed {('2x' if r.fast else '1x')}")
            elif ev.key == pygame.K_m and r.phase == BUILD:
                # Free rerolls are allowed before any investment; later rerolls are debug-only.
                if r.wave != 1 or r.next_tower_id > 1 or r.score or r.sim_time:
                    if not self.debug:
                        self.log("Reroll is only available before the first wave or tower.")
                        return
                    r.ranked = False
                layout = self.new_map(r.mode)
                r.grid, r.starts, r.exits = layout.grid, layout.starts, layout.exits
                r.route_plan, r.route_policy = layout.routes, layout.policy
                r.map_seed = layout.seed
                r.towers.clear()
                r.enemies.clear()
                r.fallen_skeletons.clear()
                r.spawn_lanes.clear()
                self.ftexts.clear()
                self.projectiles.clear()
                self.log("Map rerolled.")
            elif ev.key == pygame.K_0 and r.phase == BUILD and self.debug:
                r.ranked = False
                r.wave = 50
                r.enemies.clear()
                r.fallen_skeletons.clear()
                r.spawn_groups.clear()
                r.spawn_lanes.clear()
                r.wave_clear_at = 0.0
                self.log("Test mode: jumped to wave 50. Press SPACE to start.")
            elif ev.key in (
                pygame.K_1,
                pygame.K_2,
                pygame.K_3,
                pygame.K_4,
                pygame.K_5,
                pygame.K_6,
                pygame.K_7,
            ):
                idx = {
                    pygame.K_1: 0,
                    pygame.K_2: 1,
                    pygame.K_3: 2,
                    pygame.K_4: 3,
                    pygame.K_5: 4,
                    pygame.K_6: 5,
                    pygame.K_7: 6,
                }[ev.key]
                order = LEGACY_TOWERS if r.legacy_loadout else r.loadout
                if idx < len(order) and r.unlocked.get(order[idx], False):
                    self.selected_tkey = order[idx]
                    for tower in r.towers:
                        tower.selected = False
                    self.log(f"Selected {self.specs[self.selected_tkey].name}")
            elif ev.key == pygame.K_u:
                self.open_upgrades()
            elif ev.key == pygame.K_r:
                self.open_unlocks()
            elif ev.key == pygame.K_t:
                self.open_target_menu("targeting")
            elif ev.key == pygame.K_y:
                self.open_target_menu("priority")
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            if r.ui_mode in ("upgrade", "targeting", "priority"):
                if ev.button == 1:
                    _, buttons, _ = menu_layout(r)
                    for index, rect in enumerate(buttons):
                        if rect.collidepoint(ev.pos):
                            self.choose_tower_menu_option(index)
                            break
                return
            if r.ui_mode != "none":
                return
            T = self.tile_size()
            mx, my = ev.pos
            gx = (mx - MARGIN_X) // T
            gy = (my - MARGIN_Y) // T
            if 0 <= gx < GRID_W and 0 <= gy < GRID_H:
                if ev.button == 1:
                    self.place_tower(gx, gy)
                elif ev.button == 3:
                    self.sell_tower(gx, gy)

    def choose_tower_menu_option(self, index):
        if self.run.ui_mode == "upgrade":
            self.apply_upgrade_choice(index)
        else:
            self.apply_target_choice(index)

    def handle_tower_menu_key(self, key):
        run = self.run
        close_key = {"upgrade": pygame.K_u, "targeting": pygame.K_t,
                     "priority": pygame.K_y}[run.ui_mode]
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, close_key):
            run.ui_mode = "none"
            run.ui_data.clear()
            return
        options = menu_options(run)
        _, _, columns = menu_layout(run)
        cursor = run.ui_data.get("cursor", 0)
        moves = {pygame.K_UP: -columns, pygame.K_DOWN: columns,
                 pygame.K_LEFT: -1, pygame.K_RIGHT: 1}
        if key in moves:
            run.ui_data["cursor"] = (cursor + moves[key]) % len(options)
        elif key == pygame.K_RETURN:
            self.choose_tower_menu_option(cursor)
        elif pygame.K_1 <= key <= pygame.K_9:
            self.choose_tower_menu_option(key - pygame.K_1)
        elif key == pygame.K_0:
            self.choose_tower_menu_option(9)
