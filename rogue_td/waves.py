"""Wave composition, spawning schedule and completion."""

import math
import random
from .config import (
    BUILD,
    COMBAT,
)
from .models import SpawnGroup
from .spawning import plan_spawns
from .enemy_types import ENEMY_TYPES, BOSS_TYPES

# Modifier name, health multiplier, speed multiplier, spawn-gap multiplier.
WAVE_MODIFIERS = (("Rush", 1.0, 1.20, 1.0),
                  ("Fortified", 1.20, 1.0, 1.0),
                  ("Surge", 1.0, 1.0, 0.70))


class WaveMixin:
    """Wave composition, spawning schedule and completion."""

    def base_wave_params(self, wave):
        diff_mul = {"Easy": 0.85, "Normal": 1.0, "Hard": 1.12}[self.run.difficulty]
        late_wave = max(0, wave - 45)
        very_late_wave = max(0, wave - 75)
        speed_wave = min(wave, 50)

        mid_wave = max(0, wave - 15)
        count = max(
            6,
            5
            + int(2.25 * math.sqrt(wave))
            + int(0.08 * wave)
            + int(0.35 * (wave - 1))
            + int(0.60 * math.sqrt(very_late_wave)),
        )
        hp_scale = (
            1.0 + 0.18 * (wave - 1) + 0.0020 * mid_wave**2 + 0.0060 * late_wave**2
        )
        hp = 14 * hp_scale * diff_mul
        spd = (1.02 + 0.02 * (speed_wave - 1)) * (0.95 + 0.05 * diff_mul)
        return (count, hp, spd)

    def wave_modifier(self, wave):
        if wave >= 8 and wave % 4 == 0 and wave % 5 != 0:
            return WAVE_MODIFIERS[((self.run.map_seed or 0) + wave // 4) % len(WAVE_MODIFIERS)]
        return ("Normal", 1.0, 1.0, 1.0)

    def boss_for_wave(self, wave):
        if wave % 5 != 0:
            return None
        return BOSS_TYPES[((self.run.map_seed or 0) + wave // 5 - 1) % len(BOSS_TYPES)]

    def next_boss_warning(self, wave):
        boss_wave = ((wave + 4) // 5) * 5
        if boss_wave - wave <= 3:
            return boss_wave, ENEMY_TYPES[self.boss_for_wave(boss_wave)]
        return None

    def composition_for_wave(self, wave):
        """Seeded varied roster with the scaled normal enemy budget."""
        count, hp, spd = self.base_wave_params(wave)
        rng = random.Random(((self.run.map_seed or 0) << 16) ^ wave)
        _, health_mod, speed_mod, _ = self.wave_modifier(wave)
        # Introduce support enemies gradually; guarantee their first appearance.
        counts = {}
        for key, unlock_wave in (("healer", 6), ("regenerator", 8), ("commander", 12), ("skeleton", 10)):
            if wave >= unlock_wave and (wave == unlock_wave or rng.random() < 0.55):
                counts[key] = 1
        basic = [("grunt", 6)]
        for key, first, weight in (("runner", 3, 2), ("tank", 5, 1.5),
                                   ("shield", 7, 1.2), ("swarm", 9, 2)):
            if wave >= first:
                basic.append((key, weight))
        for key in rng.choices([key for key, _ in basic],
                               weights=[weight for _, weight in basic],
                               k=count - sum(counts.values())):
            counts[key] = counts.get(key, 0) + 1
        groups = []
        for key, spec in ENEMY_TYPES.items():
            if counts.get(key):
                groups.append(SpawnGroup(key, counts[key], hp * spec.hp * health_mod,
                                         spd * spec.speed * speed_mod, spec.armor))
        boss = self.boss_for_wave(wave)
        if boss:
            spec = ENEMY_TYPES[boss]
            groups.append(SpawnGroup(boss, 1, hp * spec.hp * 3.2, spd * spec.speed,
                                     spec.armor, boss=True))
        return groups

    def preview_text_for_wave(self, wave):
        groups = self.composition_for_wave(wave)
        return ([f"{ENEMY_TYPES[g.etype].name}: x{g.count} HP {int(g.hp)} SPD {g.speed:.2f}"
                 for g in groups], groups)

    def spawn_gap_for_wave(self, wave, rng=None):
        rng = rng if rng is not None else random
        speed_wave = min(max(1, wave), 50)
        progress = (speed_wave - 1) / 49.0
        min_gap = 1.45 + (0.64 - 1.45) * progress
        max_gap = 2.30 + (1.25 - 2.30) * progress

        if wave <= 2:
            min_gap, max_gap = 1.55, 2.45
        elif wave <= 5:
            min_gap, max_gap = 1.35, 2.15

        gap = rng.uniform(min_gap, max_gap)
        if rng.random() < 0.22:
            gap += rng.uniform(0.35, 1.35)
        # Preserve a gentle opening, then increase pressure from simultaneous arrivals.
        pacing = 1.0 if wave <= 2 else 0.85
        return gap * pacing * self.wave_modifier(wave)[3]

    def start_is_clear(self, start_index, etype=None):
        r = self.run
        sx, sy = r.starts[start_index]
        for e in r.enemies:
            if etype is not None and e.etype != etype:
                continue
            if abs(e.gx - sx) + abs(e.gy - sy) <= 1:
                return False
        return True

    def start_wave(self):
        r = self.run
        if not r or r.phase != BUILD or r.ui_mode != "none":
            return
        r.phase = COMBAT
        r.boss_defeated = False
        r.wave_clear_at = 0.0
        r.enemies.clear()
        r.fallen_skeletons.clear()
        _, groups = self.preview_text_for_wave(r.wave)
        r.spawn_groups = [
            SpawnGroup(g.etype, g.count, g.hp, g.speed, g.armor, g.boss) for g in groups
        ]
        # Towers present at wave start qualify for the Mint's completion payout.
        # New towers built during this wave do not qualify until the next one.
        for tower in r.towers:
            tower.last_shot = -1e9
            tower.placed_wave = min(tower.placed_wave, r.wave - 1)
        self.prepare_spawn_lanes()
        self.log(f"Wave {r.wave} begins!")

    def prepare_spawn_lanes(self):
        r = self.run
        r.spawn_lanes = plan_spawns(r.spawn_groups, len(r.starts),
                                   r.map_seed or 0, r.wave, r.sim_time,
                                   self.spawn_gap_for_wave)

    def wave_ready_to_finish(self):
        r = self.run
        return (r.phase == COMBAT and r.lives > 0
                and bool(r.spawn_groups)
                and all(group.count <= 0 for group in r.spawn_groups)
                and not any(lane.pending for lane in r.spawn_lanes)
                and not r.enemies and not r.fallen_skeletons
                and 0 < r.wave_clear_at <= r.sim_time)

    def finish_wave(self):
        r = self.run
        if not self.wave_ready_to_finish():
            return
        boss_reward = r.wave % 5 == 0 and r.boss_defeated
        tokens = self.award_boss_currency() if boss_reward else 0
        r.phase = BUILD
        r.spawn_lanes.clear()
        r.wave_clear_at = 0.0
        base_reward = {"Easy": 70, "Normal": 60, "Hard": 55}[r.difficulty]
        reward = base_reward + 8 * r.wave + int(5 * math.sqrt(r.wave))
        mint_income = self.mint_wave_income()
        r.coins += reward + mint_income
        r.score += 55 + 14 * r.wave
        just_cleared = r.wave
        r.wave += 1
        self.log(f"Wave cleared! +{reward} coins" + (f" | Mint +{mint_income}" if mint_income else "") + (f" | +{tokens} boss tokens" if tokens else ""))
        r.ui_data["pending_relic"] = boss_reward
        r.ui_data["boss_tokens"] = tokens
        r.boss_defeated = False
        self.open_recap_modal()
