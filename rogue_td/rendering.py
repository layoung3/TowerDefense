"""Pygame drawing, layout and visual presentation."""

import time
import pygame
from .enemy_types import ENEMY_TYPES
from .tower_menu import menu_options, menu_layout
from .account import TOWER_COSTS, LOADOUT_LIMIT
from .tower_catalog import (LEGACY_TOWERS, MINT_WAVE_GOLD, MINT_KILL_GOLD,
                            BEACON_DAMAGE, BEACON_RATE)
from .config import (
    VERSION,
    SCREEN_W,
    SCREEN_H,
    GRID_W,
    GRID_H,
    MARGIN_X,
    MARGIN_Y,
    SIDEBAR_W,
    COL_BG,
    COL_TEXT,
    COL_UI,
    COL_PATH,
    COL_PAD,
    COL_TOWER_RING,
    COL_ENEMY,
    COL_BOSS,
    COL_HP_BG,
    COL_HP,
    COL_EXIT,
    COL_START,
    COL_PREVIEW_OK,
    COL_PREVIEW_BAD,
    COL_PANEL,
    COL_DIM,
    ALL_MODES,
    BUILD,
    COMBAT,
    DIFFICULTIES,
)
from .models import (
    Tower,
)


class RenderingMixin:
    """Pygame drawing, layout and visual presentation."""

    def tile_size(self):
        avail_w = SCREEN_W - SIDEBAR_W - 2 * MARGIN_X
        avail_h = SCREEN_H - 2 * MARGIN_Y
        t_w = max(16, avail_w // GRID_W)
        t_h = max(16, avail_h // GRID_H)
        return int(min(40, t_w, t_h))

    def grid_to_px(self, gx, gy):
        T = self.tile_size()
        return (MARGIN_X + gx * T, MARGIN_Y + gy * T)

    def _wrap(self, text, font, width_px):
        words = text.split()
        lines = []
        cur = ""
        for w in words:
            test = (cur + " " + w).strip()
            if font.size(test)[0] <= width_px:
                cur = test
            elif cur:
                lines.append(cur)
                cur = w
            else:
                lines.append(w)
                cur = ""
        if cur:
            lines.append(cur)
        return lines

    def dim_background(self, alpha=160):
        dim = pygame.Surface((SCREEN_W, SCREEN_H))
        dim.set_alpha(alpha)
        dim.fill(COL_DIM)
        self.screen.blit(dim, (0, 0))

    def draw_grid(self):
        r = self.run
        T = self.tile_size()
        for y in range(GRID_H):
            for x in range(GRID_W):
                px, py = self.grid_to_px(x, y)
                cell = r.grid[y][x]
                if cell == 1:
                    pygame.draw.rect(self.screen, COL_PATH, (px, py, T - 1, T - 1))
                elif cell == 2:
                    pygame.draw.rect(self.screen, COL_PAD, (px, py, T - 1, T - 1))
        if r.show_arrows:
            self.draw_route_directions()
        for sx, sy in r.starts:
            px, py = self.grid_to_px(sx, sy)
            pygame.draw.rect(self.screen, COL_START, (px, py, T - 1, T - 1))
        for ex, ey in r.exits:
            px, py = self.grid_to_px(ex, ey)
            pygame.draw.rect(self.screen, COL_EXIT, (px, py, T - 1, T - 1))
        self.draw_route_labels()
        mx, my = pygame.mouse.get_pos()
        gx = (mx - MARGIN_X) // T
        gy = (my - MARGIN_Y) // T
        if (self.selected_tkey and r.unlocked.get(self.selected_tkey, False)
                and 0 <= gx < GRID_W and 0 <= gy < GRID_H and r.ui_mode == "none"):
            px, py = self.grid_to_px(gx, gy)
            has = any((t.gx == gx and t.gy == gy for t in r.towers))
            if has:
                pygame.draw.rect(
                    self.screen, COL_PREVIEW_OK, (px + 2, py + 2, T - 4, T - 4), 2
                )
            else:
                ok = (
                    r.grid[gy][gx] == 2
                    and self.selected_tkey
                    and r.unlocked.get(self.selected_tkey, False)
                    and r.coins >= self.purchase_cost(self.selected_tkey)
                )
                pygame.draw.rect(
                    self.screen,
                    COL_PREVIEW_OK if ok else COL_PREVIEW_BAD,
                    (px + 2, py + 2, T - 4, T - 4),
                    2,
                )
            if (
                self.selected_tkey
                and r.unlocked.get(self.selected_tkey, False)
            ):
                spec = self.specs[self.selected_tkey]
                preview_rng = spec.rng if spec.role != "attack" else spec.rng + int(r.relics.get("global_rng", 0.0))
                pygame.draw.circle(
                    self.screen,
                    (200, 200, 220),
                    (px + T // 2, py + T // 2),
                    preview_rng * T,
                    1,
                )

    def draw_route_directions(self):
        """Show each permitted directed edge without drawing duplicate arrows."""
        edges = {(a, b) for route in self.run.route_plan
                 for a, b in zip(route.points, route.points[1:])}
        tile = self.tile_size()
        for (x, y), (nx, ny) in edges:
            px, py = self.grid_to_px(x, y)
            dx, dy = nx - x, ny - y
            cx, cy = px + tile // 2 + dx * 6, py + tile // 2 + dy * 6
            pygame.draw.polygon(self.screen, (145, 160, 184), [
                (cx + dx * 4, cy + dy * 4),
                (cx - dx * 2 - dy * 3, cy - dy * 2 + dx * 3),
                (cx - dx * 2 + dy * 3, cy - dy * 2 - dx * 3),
            ])

    def draw_route_labels(self):
        run = self.run
        tile = self.tile_size()
        for prefix, points in (("S", run.starts), ("G", run.exits)):
            for i, (x, y) in enumerate(points, 1):
                px, py = self.grid_to_px(x, y)
                label = self.font_small.render(f"{prefix}{i}", True, (15, 20, 24))
                self.screen.blit(label, (px + (tile - label.get_width()) // 2,
                                         py + (tile - label.get_height()) // 2))
        if run.route_plan:
            policy = "Assigned goals" if run.route_policy == "assigned" else "Weighted goals"
            info = f"Seed {run.map_seed} | {len(run.starts)} entrances | {len(run.exits)} goals | {len(run.route_plan)} routes | {policy}"
        else:
            info = "Legacy map — original routing"
        self.screen.blit(self.font_small.render(info, True, COL_TEXT),
                         (MARGIN_X, MARGIN_Y + GRID_H * tile + 12))
        # Show each entrance's actual destination choices and combined weights.
        if run.route_plan:
            for i, start in enumerate(run.starts, 1):
                weights = {}
                for route in run.route_plan:
                    if route.points[0] == start:
                        goal = run.exits.index(route.points[-1]) + 1
                        weights[goal] = weights.get(goal, 0) + route.weight
                total = sum(weights.values())
                choices = " / ".join(f"G{goal} {weight / total:.0%}"
                                     for goal, weight in sorted(weights.items()))
                text = self.font_small.render(f"S{i} → {choices}", True, COL_TEXT)
                self.screen.blit(text, (MARGIN_X, MARGIN_Y + GRID_H * tile + 12 + i * 19))

    def draw_projectiles(self):
        for p in self.projectiles:
            progress = 1.0 - p.ttl / max(0.001, p.max_ttl)
            x = p.sx + (p.ex - p.sx) * progress
            y = p.sy + (p.ey - p.sy) * progress
            pygame.draw.line(self.screen, p.color, (p.sx, p.sy), (x, y), 2)
            pygame.draw.circle(self.screen, p.color, (int(x), int(y)), p.radius)

    def draw_towers(self):
        r = self.run
        T = self.tile_size()
        for t in r.towers:
            spec = self.specs[t.tkey]
            px, py = self.grid_to_px(t.gx, t.gy)
            pygame.draw.rect(
                self.screen,
                spec.color,
                (
                    px + max(4, T // 8),
                    py + max(4, T // 8),
                    T - max(8, T // 4),
                    T - max(8, T // 4),
                ),
            )
            code = self.short.get(t.tkey, "?")
            txt = self.font_small.render(f"{code}{t.label_idx}", True, (20, 20, 30))
            self.screen.blit(txt, (px + 6, py + 4))
            if t.selected:
                dmg, rof, rng = self.calc_stats(t)
                cx, cy = (px + T // 2, py + T // 2)
                pygame.draw.circle(self.screen, COL_TOWER_RING, (cx, cy), rng * T, 1)

    def draw_enemies(self):
        r = self.run
        T = self.tile_size()
        # Fallen skeletons remain visible as bone piles with a revival countdown.
        for corpse in r.fallen_skeletons:
            px, py = self.grid_to_px(corpse.gx, corpse.gy)
            cx, cy = px + T // 2, py + T // 2
            color = ENEMY_TYPES["skeleton"].color
            pygame.draw.line(self.screen, color, (cx - 6, cy - 5), (cx + 6, cy + 5), 3)
            pygame.draw.line(self.screen, color, (cx - 6, cy + 5), (cx + 6, cy - 5), 3)
            remaining = max(0.0, corpse.revive_at - r.sim_time)
            pygame.draw.rect(self.screen, (245, 204, 100), (px + 3, py + T - 4, int((T - 6) * min(1, remaining / 3)), 3))
        for e in r.enemies:
            px, py = self.grid_to_px(e.gx, e.gy)
            cx, cy = px + T // 2, py + T // 2
            margin = max(5, T // 6)
            size = T - margin * 2

            if e.boss:
                color = ENEMY_TYPES[e.etype].color if e.etype != "boss" else COL_BOSS
                pygame.draw.rect(self.screen, color, (px + 4, py + 4, T - 8, T - 8))
                pygame.draw.rect(
                    self.screen, (255, 230, 120), (px + 4, py + 4, T - 8, T - 8), 2
                )
                pygame.draw.polygon(
                    self.screen,
                    (255, 235, 130),
                    [
                        (px + T // 3, py + 4),
                        (px + T // 2, py + 1),
                        (px + 2 * T // 3, py + 4),
                        (px + T // 2, py + 8),
                    ],
                )
            elif e.etype == "runner":
                col = (255, 170, 70)
                pygame.draw.polygon(
                    self.screen,
                    col,
                    [
                        (cx, py + margin),
                        (px + T - margin, py + T - margin),
                        (px + margin, py + T - margin),
                    ],
                )
            elif e.etype == "tank":
                col = (165, 105, 220)
                pygame.draw.rect(
                    self.screen,
                    col,
                    (px + margin - 2, py + margin - 2, size + 4, size + 4),
                )
                pygame.draw.rect(
                    self.screen,
                    (220, 190, 255),
                    (px + margin - 2, py + margin - 2, size + 4, size + 4),
                    2,
                )
            elif e.etype == "shield":
                col = (100, 180, 255)
                pygame.draw.polygon(
                    self.screen,
                    col,
                    [
                        (cx, py + margin),
                        (px + T - margin, cy),
                        (cx, py + T - margin),
                        (px + margin, cy),
                    ],
                )
                pygame.draw.polygon(
                    self.screen,
                    (210, 235, 255),
                    [
                        (cx, py + margin),
                        (px + T - margin, cy),
                        (cx, py + T - margin),
                        (px + margin, cy),
                    ],
                    2,
                )
            elif e.etype == "swarm":
                col = (120, 235, 130)
                small = max(3, T // 8)
                offsets = [(-small, -small), (small, -small), (0, small)]
                for ox, oy in offsets:
                    pygame.draw.circle(self.screen, col, (cx + ox, cy + oy), small)
            elif e.etype in ("healer", "regenerator", "commander", "skeleton"):
                pygame.draw.circle(self.screen, ENEMY_TYPES[e.etype].color, (cx, cy), size // 2)
                label = self.font_small.render({"healer": "+", "regenerator": "R", "commander": "C", "skeleton": "S"}[e.etype], True, (20, 24, 30))
                self.screen.blit(label, label.get_rect(center=(cx, cy)))
            else:
                col = COL_ENEMY
                pygame.draw.rect(
                    self.screen, col, (px + margin, py + margin, size, size)
                )

            pygame.draw.rect(self.screen, COL_HP_BG, (px + 4, py + T - 9, T - 8, 6))
            w = int((T - 8) * max(0.0, min(1.0, e.hp / max(1.0, e.max_hp))))
            pygame.draw.rect(self.screen, COL_HP, (px + 4, py + T - 9, w, 6))
            if e.barrier > 0:
                shield_width = int((T - 8) * e.barrier / max(1, e.barrier_max))
                pygame.draw.rect(self.screen, (100, 210, 255), (px + 4, py + 1, shield_width, 3))

    def draw_texts(self):
        for ft in self.ftexts:
            surf = self.font_small.render(ft.text, True, ft.color)
            self.screen.blit(surf, (ft.x - surf.get_width() // 2, ft.y))

    def scroll_sidebar(self, delta):
        self.sidebar_scroll = max(0, min(self.sidebar_scroll_max, self.sidebar_scroll + delta))

    def sidebar_rows(self):
        """Measure each wrapped line once; the viewport can scroll all content."""
        run = self.run
        rows = []
        def add(text, font=None, color=COL_TEXT, gap=3):
            font = font or self.font_small
            for line in self._wrap(text, font, SIDEBAR_W - 36):
                rows.append((font.render(line, True, color), gap))
        add(VERSION, self.font_big, gap=8)
        add(f"{run.mode} | {run.difficulty}")
        add(f"Wave {run.wave} | Lives {run.lives}", self.font)
        add(f"Coins {run.coins} | Score {run.score}", self.font)
        add(f"{'BUILD' if run.phase == BUILD else 'COMBAT'} | {'2x' if run.fast else '1x'}", gap=8)
        if self._last_log:
            add(self._last_log, color=(176, 205, 240), gap=6)
        if not run.ranked:
            add("Unranked run")
        add("Controls", self.font, gap=5)
        add(("1–7 select" if run.legacy_loadout else "1–4 select") + " | U upgrade | T targeting | Y priority" + (" | R unlock" if run.legacy_loadout else ""))
        add("Space start | RMB sell | F speed | A arrows | I wave info")
        add("M reroll | S save | Esc cancel/menu | Wheel / PgUp / PgDn scroll", gap=8)
        if self.debug:
            add("0: test wave 50")
        add(f"Boss tokens: {self.profile.currency}", color=(245, 210, 130), gap=8)
        add("Towers" if run.legacy_loadout else "Your Loadout", self.font_big, gap=6)
        order = LEGACY_TOWERS if run.legacy_loadout else run.loadout
        for i, key in enumerate(order, 1):
            spec = self.specs[key]
            locked = not run.unlocked.get(key, False)
            label = f"[{i}] {spec.name} ${self.purchase_cost(key)}" + (" (LOCKED)" if locked else "")
            if self.selected_tkey == key:
                label = "> " + label
            add(label, color=(150, 150, 160) if locked else COL_TEXT)
        selected = next((t for t in run.towers if t.selected), None)
        if self.selected_tkey and run.ui_mode == "none" and selected is None:
            spec = self.specs[self.selected_tkey]
            add("Build Preview", self.font_big, gap=6)
            add(f"{spec.name} — Cost {self.purchase_cost(spec.key)}")
            if spec.role == "economy":
                add(f"+{MINT_KILL_GOLD} gold / nearby final kill; +{MINT_WAVE_GOLD} per completed wave")
            elif spec.role == "support":
                add(f"+{BEACON_DAMAGE:.0%} damage / +{BEACON_RATE:.0%} fire rate aura")
            elif spec.pierce:
                add(f"Armor penetration: {spec.pierce:.0%}")
            if spec.role == "attack":
                add(f"Damage: {spec.dmg * (1 + run.relics.get('global_dmg', 0)):.1f}")
            if spec.role == "attack":
                add(f"Rate: {spec.rof * (1 + run.relics.get('global_rof', 0)):.2f}/s | Range: {spec.rng + int(run.relics.get('global_rng', 0))}")
            else:
                add(f"Support range: {spec.rng}")
            if spec.splash:
                add(f"Splash: {spec.splash}")
            if spec.slow:
                add(f"Slow: {min(0.9, spec.slow + run.relics.get('frost_slow', 0)):.0%}")
            add("Esc cancels placement.", gap=8)
        if selected:
            spec = self.specs[selected.tkey]
            damage, rate, reach = self.calc_stats(selected)
            add("Selected tower", self.font_big, gap=6)
            add(f"{spec.name} #{selected.label_idx} | Level {selected.level}")
            if spec.role == "economy":
                add(f"Range {reach} | Gold earned {selected.gold_generated}")
                add(f"+{MINT_KILL_GOLD + selected.income_upgrade}/kill | +{self.mint_payout(selected)}/wave")
                add(f"Nearby kills credited: {selected.support_assists}")
            elif spec.role == "support":
                add(f"Range {reach} | Strongest aura only")
                damage_bonus, rate_bonus = self.beacon_strength(selected)
                add(f"+{damage_bonus:.0%} damage / +{rate_bonus:.0%} rate")
                add(f"Supported kills: {selected.support_assists}")
            else:
                add(f"Targeting: {selected.target_mode}")
                add(f"Priority: {selected.prio}")
                add(f"Damage {damage:.1f} | Rate {rate:.2f}/s")
                add(f"Range {reach} | Kills {selected.kills}")
                add(f"Lifetime damage {selected.dmg_done:.0f}")
                add(f"Shots {selected.shots} | Hits {selected.hits}")
                aura_damage, aura_rate = self.beacon_bonuses(selected)
                if aura_damage:
                    add(f"Beacon: +{aura_damage:.0%} damage / +{aura_rate:.0%} rate")
                if spec.pierce:
                    add(f"Armor penetration {min(.9, spec.pierce + selected.armor_pierce):.0%}")
            if selected.tkey == "poison":
                add(f"Poison potency {selected.poison_bonus:g}")
            if selected.tkey == "chain":
                add(f"Extra bounces {selected.chain_bounces}")
            if selected.tkey == "sniper":
                add(f"Bonus crit chance {selected.crit_chance:.0%}")
            if selected.level < 7:
                xp_needed = 8 + 4 * selected.level + 2 * (selected.level - 1) ** 2
                add(f"XP: {selected.xp:g}/{xp_needed}")
            add(f"Upgrade cost: {self.upgrade_cost(selected)}", gap=8)
        if run.phase == BUILD and run.ui_mode == "none":
            add("Next Wave Preview", self.font_big, gap=6)
            lines, _ = self.preview_text_for_wave(run.wave)
            for line in lines:
                add(line)
        return rows

    def draw_sidebar(self):
        r = self.run
        x = SCREEN_W - SIDEBAR_W
        viewport = pygame.Rect(x, 0, SIDEBAR_W, SCREEN_H)
        pygame.draw.rect(self.screen, COL_UI, viewport)
        rows = self.sidebar_rows()
        content_height = 24 + sum(surface.get_height() + gap for surface, gap in rows)
        self.sidebar_scroll_max = max(0, content_height - SCREEN_H)
        self.scroll_sidebar(0)
        # Clip the right panel only; modal overlays and the map stay independent.
        old_clip = self.screen.get_clip()
        self.screen.set_clip(viewport)
        y = 12 - self.sidebar_scroll
        for surface, gap in rows:
            self.screen.blit(surface, (x + 12, y))
            y += surface.get_height() + gap
        self.screen.set_clip(old_clip)
        if self.sidebar_scroll_max:
            track = pygame.Rect(SCREEN_W - 8, 4, 5, SCREEN_H - 8)
            pygame.draw.rect(self.screen, (43, 51, 64), track, border_radius=2)
            height = max(24, int(track.height * SCREEN_H / content_height))
            top = track.y + round((track.height - height) * self.sidebar_scroll / self.sidebar_scroll_max)
            pygame.draw.rect(self.screen, (132, 154, 183), (track.x, top, track.width, height), border_radius=2)
        if r.ui_mode == "unlock":
            self.dim_background(160)
            panel_w, panel_h = (580, 260)
            px, py = (SCREEN_W // 2 - panel_w // 2, SCREEN_H // 2 - panel_h // 2)
            pygame.draw.rect(self.screen, COL_PANEL, (px, py, panel_w, panel_h))
            pygame.draw.rect(self.screen, (90, 90, 110), (px, py, panel_w, panel_h), 2)
            title = "Unlock a Tower"
            self.screen.blit(
                self.font_big.render(title, True, COL_TEXT), (px + 16, py + 14)
            )
            oy = 60
            labels = r.ui_data.get("labels", [])
            for i, label in enumerate(labels, start=1):
                col = (
                    COL_TEXT
                    if self.run.coins >= r.ui_data["costs"][i - 1]
                    else (180, 120, 120)
                )
                self.screen.blit(
                    self.font_small.render(f"[{i}] {label}", True, col),
                    (px + 20, py + oy),
                )
                oy += 26
            self.screen.blit(
                self.font_small.render(
                    "Press 1–5 to unlock, ESC to cancel.", True, COL_TEXT
                ),
                (px + 16, py + panel_h - 32),
            )
        if r.ui_mode == "recap":
            self.dim_background(160)
            panel_w, panel_h = (820, 560)
            px, py = (SCREEN_W // 2 - panel_w // 2, SCREEN_H // 2 - panel_h // 2)
            pygame.draw.rect(self.screen, COL_PANEL, (px, py, panel_w, panel_h))
            pygame.draw.rect(self.screen, (90, 90, 110), (px, py, panel_w, panel_h), 2)
            self.screen.blit(
                self.font_big.render("Wave Recap", True, COL_TEXT), (px + 16, py + 14)
            )
            oy = 60
            self.screen.blit(
                self.font.render("Top Towers (by damage)", True, COL_TEXT),
                (px + 16, py + oy),
            )
            oy += 26
            headers = ["#", "ID", "Type", "Lvl", "Damage", "Shots", "Hits"]
            cols = [30, 70, 160, 50, 120, 100, 100]
            xoffs = [px + 16]
            for c in cols[:-1]:
                xoffs.append(xoffs[-1] + c)
            for h, xx in zip(headers, xoffs):
                self.screen.blit(
                    self.font_small.render(h, True, COL_TEXT), (xx, py + oy)
                )
            oy += 22
            top = r.ui_data.get("top", [])
            for rank, entry in enumerate(top, start=1):
                _, key, lv, dmg, shots, hits, idx = entry
                vals = [
                    str(rank),
                    f"{self.short.get(key, '?')}{idx}",
                    self.specs[key].name,
                    f"{lv}",
                    f"{int(dmg)}",
                    f"{shots}",
                    f"{hits}",
                ]
                for v, xx in zip(vals, xoffs):
                    self.screen.blit(
                        self.font_small.render(v, True, COL_TEXT), (xx, py + oy)
                    )
                oy += 20
            oy += 16
            self.screen.blit(
                self.font.render("Per-Type Totals", True, COL_TEXT), (px + 16, py + oy)
            )
            oy += 26
            headers2 = ["Type", "Count", "Damage", "Shots", "Hits"]
            cols2 = [220, 80, 140, 120, 120]
            x2 = [px + 16]
            for c in cols2[:-1]:
                x2.append(x2[-1] + c)
            for h, xx in zip(headers2, x2):
                self.screen.blit(
                    self.font_small.render(h, True, COL_TEXT), (xx, py + oy)
                )
            oy += 22
            by_type = r.ui_data.get("by_type", {})
            for key, agg in by_type.items():
                vals = [
                    self.specs[key].name,
                    f"{agg['count']}",
                    f"{int(agg['dmg'])}",
                    f"{agg['shots']}",
                    f"{agg['hits']}",
                ]
                for v, xx in zip(vals, x2):
                    self.screen.blit(
                        self.font_small.render(v, True, COL_TEXT), (xx, py + oy)
                    )
                oy += 20
            hint = "Press ENTER or ESC to close"
            tokens = r.ui_data.get("boss_tokens", 0)
            if tokens:
                hint = f"+{tokens} boss tokens | ENTER/ESC: close"
            if r.ui_data.get("pending_relic", False):
                hint += " — then choose a Relic"
            self.screen.blit(
                self.font_small.render(hint, True, COL_TEXT),
                (px + 16, py + panel_h - 32),
            )
        if r.ui_mode == "relic":
            self.dim_background(160)
            panel_w, panel_h = (700, 280)
            px, py = (SCREEN_W // 2 - panel_w // 2, SCREEN_H // 2 - panel_h // 2)
            pygame.draw.rect(self.screen, COL_PANEL, (px, py, panel_w, panel_h))
            pygame.draw.rect(self.screen, (90, 90, 110), (px, py, panel_w, panel_h), 2)
            self.screen.blit(
                self.font_big.render("Relic Draft", True, COL_TEXT), (px + 16, py + 14)
            )
            oy = 60
            for i, (name, key, val, desc) in enumerate(
                r.ui_data.get("relics", []), start=1
            ):
                line = f"[{i}] {name} — {desc}"
                self.screen.blit(
                    self.font_small.render(line, True, COL_TEXT), (px + 20, py + oy)
                )
                oy += 30
            self.screen.blit(
                self.font_small.render(
                    "Press 1–3 to select, or ESC to skip.", True, COL_TEXT
                ),
                (px + 16, py + panel_h - 32),
            )
    def draw_menu(self):
        self.screen.fill(COL_BG)
        cx, cy = (SCREEN_W // 2, SCREEN_H // 2)
        items = [
            "New Game",
            "Continue" if self.run else "Continue (no save)",
            "Leaderboards",
            "Tower Collection / Loadout",
            "Quit",
        ]
        for i, it in enumerate(items):
            col = (120, 180, 255) if i == self.menu_sel else COL_TEXT
            self.screen.blit(
                self.font_big.render(it, True, col), (cx - 200, cy - 60 + i * 44)
            )
        mode = ALL_MODES[self.mode_sel]
        self.screen.blit(
            self.font.render(f"Mode: {mode} (←/→)", True, COL_TEXT),
            (cx - 120, cy - 140),
        )
        diff = DIFFICULTIES[self.diff_sel]
        self.screen.blit(
            self.font.render(f"Difficulty: {diff} (press D)", True, COL_TEXT),
            (cx - 160, cy - 100),
        )

    def loadout_rows(self):
        """Shared row hitboxes for the collection and pre-run selection."""
        return [(key, pygame.Rect(140, 130 + i * 46, 780, 43),
                 pygame.Rect(934, 130 + i * 46, 206, 43))
                for i, key in enumerate(self.specs)]

    def draw_loadout(self):
        self.screen.fill(COL_BG)
        title = "Choose Your Loadout" if self.loadout_start_new else "Tower Collection"
        self.screen.blit(self.font_big.render(title, True, COL_TEXT), (140, 26))
        status = f"Boss tokens: {self.profile.currency}   |   Equipped: {len(self.loadout_draft)}/{LOADOUT_LIMIT} | All slots unlocked"
        self.screen.blit(self.font.render(status, True, (245, 210, 130)), (140, 67))
        self.screen.blit(self.font_small.render("Click tower / press 1–9, 0 to toggle. Click unlock / Shift+number to buy.", True, COL_TEXT), (140, 100))
        for i, (key, rect, buy) in enumerate(self.loadout_rows(), 1):
            spec = self.specs[key]
            owned = key in self.profile.unlocked
            chosen = key in self.loadout_draft
            pygame.draw.rect(self.screen, (47, 70, 61) if chosen else (36, 43, 55), rect, border_radius=5)
            pygame.draw.rect(self.screen, spec.color, (rect.x + 12, rect.y + 13, 26, 26), border_radius=4)
            slot = f"Slot {self.loadout_draft.index(key)+1}" if chosen else "Unlocked" if owned else "Locked"
            label = f"[{i % 10}] {spec.name} — {slot}"
            self.screen.blit(self.font.render(label, True, COL_TEXT), (rect.x + 50, rect.y + 5))
            stats = f"Cost {spec.base_cost} coins | Range {spec.rng}"
            if spec.role == "economy":
                stats += " | Gold from kills and completed waves"
            elif spec.role == "support":
                stats += " | Nearby damage and fire-rate aura"
            else:
                stats += f" | Damage {spec.dmg:g} | Rate {spec.rof:g}/s"
                if spec.pierce:
                    stats += f" | {spec.pierce:.0%} pierce"
            self.screen.blit(self.font_small.render(stats, True, (175, 189, 208)), (rect.x + 50, rect.y + 23))
            cost = TOWER_COSTS[key]
            color = (50, 82, 65) if not owned and self.profile.currency >= cost else (39, 46, 58)
            pygame.draw.rect(self.screen, color, buy, border_radius=5)
            label = "Owned" if owned else f"Unlock: {cost} tokens"
            self.screen.blit(self.font.render(label, True, COL_TEXT), (buy.x + 12, buy.y + 17))
        self.screen.blit(self.font_small.render(self.loadout_status, True, COL_TEXT), (140, 600))
        action = "ENTER: Start new run" if self.loadout_start_new else "ENTER: Save loadout"
        self.screen.blit(self.font.render(action + "   |   ESC: Back", True, COL_TEXT), (140, 637))
        self.screen.blit(self.font_small.render("Defeat the boss and clear its wave: tokens + a relic choice (every 5 waves).", True, COL_TEXT), (140, 658))

    def draw_leaderboards(self):
        self.screen.fill(COL_BG)
        cx, cy = (SCREEN_W // 2, 120)
        self.screen.blit(
            self.font_big.render(f"Leaderboards — {DIFFICULTIES[self.diff_sel]}", True, COL_TEXT), (cx - 140, 40)
        )
        for column, mode in enumerate(ALL_MODES):
            x = 40 + column * 410
            self.screen.blit(self.font_big.render(mode, True, COL_TEXT), (x, 110))
            board = self.get_board(mode, DIFFICULTIES[self.diff_sel])
            for i, entry in enumerate(board[:10]):
                line = f"{i + 1:2d}. {entry['name'][:12]:12s} — Wave {entry['score']}"
                self.screen.blit(self.font.render(line, True, COL_TEXT), (x, 150 + i * 26))
        self.screen.blit(
            self.font.render("D: change difficulty | ESC to return", True, COL_TEXT), (40, SCREEN_H - 40)
        )

    def draw_name_entry(self):
        self.screen.fill(COL_BG)
        cx, cy = (SCREEN_W // 2, SCREEN_H // 2)
        self.screen.blit(
            self.font_big.render("Game Over!", True, COL_TEXT), (cx - 100, cy - 140)
        )
        self.screen.blit(
            self.font.render(f"You reached Wave {self.run.wave}", True, COL_TEXT),
            (cx - 120, cy - 100),
        )
        self.screen.blit(
            self.font.render("Enter your name:" if self.run.ranked else "Unranked run", True, COL_TEXT), (cx - 120, cy - 40)
        )
        self.screen.blit(
            self.font_big.render(self.run.name_entry, True, (120, 180, 255)),
            (cx - 120, cy),
        )
        self.screen.blit(
            self.font.render("Press ENTER to submit" if self.run.ranked else "Press ENTER to return", True, COL_TEXT),
            (cx - 120, cy + 40),
        )

    def draw_wave_brief(self):
        run = self.run
        y = 646
        modifier = self.wave_modifier(run.wave)[0]
        details = {"Normal": "", "Rush": " (+20% speed)",
                   "Fortified": " (+20% HP)", "Surge": " (30% shorter spawn gaps)"}
        text = f"Wave {run.wave}: {modifier}{details[modifier]} | I: wave details"
        self.screen.blit(self.font_small.render(text, True, COL_TEXT), (MARGIN_X, y))
        warning = self.next_boss_warning(run.wave)
        if warning:
            wave, spec = warning
            label = f"Boss wave {wave}: {spec.name} — {spec.description}"
            for index, line in enumerate(self._wrap(label, self.font_small, SCREEN_W - SIDEBAR_W - 48)):
                self.screen.blit(self.font_small.render(line, True, (255, 215, 125)),
                                 (MARGIN_X, y + 19 + index * 18))

    def draw_wave_info(self):
        run = self.run
        self.dim_background(175)
        x, y, width, height = 150, 65, 980, 590
        pygame.draw.rect(self.screen, COL_PANEL, (x, y, width, height))
        pygame.draw.rect(self.screen, (90, 90, 110), (x, y, width, height), 2)
        title = "Remaining spawns" if run.phase == COMBAT else "Upcoming roster"
        self.screen.blit(self.font_big.render(f"Wave {run.wave} — {self.wave_modifier(run.wave)[0]} — {title}", True, COL_TEXT), (x + 20, y + 14))
        yy = y + 55
        _, planned_groups = self.preview_text_for_wave(run.wave)
        groups = [g for g in run.spawn_groups if g.count > 0] if run.phase == COMBAT else planned_groups
        for group in groups:
            spec = ENEMY_TYPES[group.etype]
            line = f"{spec.name} x{group.count} | HP {group.hp:.0f} | Speed {group.speed:.2f} | Armor {group.armor:g}"
            self.screen.blit(self.font.render(line, True, spec.color), (x + 20, yy))
            yy += 20
            self.screen.blit(self.font_small.render(spec.description, True, COL_TEXT), (x + 35, yy))
            yy += 22
        warning = self.next_boss_warning(run.wave)
        if warning:
            wave, spec = warning
            self.screen.blit(self.font.render(f"Boss wave {wave}: {spec.name}", True, (255, 215, 125)), (x + 20, y + height - 74))
        self.screen.blit(self.font_small.render("I / ESC: close and resume", True, COL_TEXT), (x + 20, y + height - 32))

    def draw_tower_menu(self):
        run = self.run
        panel, buttons, _ = menu_layout(run)
        tower = run.ui_data["tower"]
        self.dim_background(135)
        pygame.draw.rect(self.screen, COL_PANEL, panel, border_radius=8)
        pygame.draw.rect(self.screen, (100, 115, 140), panel, 2, border_radius=8)
        title = f"{run.ui_mode.title()} — {self.specs[tower.tkey].name} #{tower.label_idx}"
        self.screen.blit(self.font_big.render(title, True, COL_TEXT), (panel.x + 18, panel.y + 10))
        if run.ui_mode == "upgrade":
            cost = run.ui_data["cost"]
            subtitle = f"Cost: {cost} coins | Available: {run.coins}"
        else:
            subtitle = "Preferred type first; targeting rule breaks ties." if run.ui_mode == "priority" else "Choose how this tower ranks enemies."
        self.screen.blit(self.font_small.render(subtitle, True, COL_TEXT), (panel.x + 18, panel.y + 37))
        current = tower.target_mode if run.ui_mode == "targeting" else tower.prio
        if current == "Strongest":
            current = "Highest Health"
        cursor = run.ui_data.get("cursor", 0)
        for index, ((label, description), rect) in enumerate(zip(menu_options(run), buttons)):
            selected = run.ui_mode != "upgrade" and label == current
            active = index == cursor or rect.collidepoint(pygame.mouse.get_pos())
            affordable = run.ui_mode != "upgrade" or run.coins >= run.ui_data["cost"]
            pygame.draw.rect(self.screen, (55, 72, 97) if active else (36, 43, 57), rect, border_radius=4)
            if selected:
                pygame.draw.rect(self.screen, (115, 210, 150), rect, 2, border_radius=4)
            digit = (index + 1) % 10
            color = COL_TEXT if affordable else (145, 145, 155)
            self.screen.blit(self.font_small.render(f"[{digit}] {label}", True, color), (rect.x + 9, rect.y + 4))
            if description:
                self.screen.blit(self.font_small.render(description, True, (165, 180, 199)), (rect.x + 9, rect.y + 21))
        footer = "Click / number / arrows + Enter | ESC: close"
        self.screen.blit(self.font_small.render(footer, True, COL_TEXT), (panel.x + 18, panel.bottom - 30))

    def draw_game(self):
        self.screen.fill(COL_BG)
        self.draw_grid()
        self.draw_projectiles()
        self.draw_towers()
        self.draw_enemies()
        self.draw_texts()
        self.draw_sidebar()
        if self.run.ui_mode == "none":
            self.draw_wave_brief()
        elif self.run.ui_mode == "wave_info":
            self.draw_wave_info()
        elif self.run.ui_mode in ("upgrade", "targeting", "priority"):
            self.draw_tower_menu()
