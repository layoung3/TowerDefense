"""Wave composition, spawning schedule and completion."""

import math
import random
from collections import (
    defaultdict,
)
from typing import (
    List,
)
from .config import (
    BUILD,
    COMBAT,
)
from .models import SpawnGroup
from .spawning import plan_spawns


class WaveMixin:
    """Wave composition, spawning schedule and completion."""

    def base_wave_params(self, wave):
        diff_mul = {"Easy": 0.85, "Normal": 1.0, "Hard": 1.12}[self.run.difficulty]
        late_wave = max(0, wave - 45)
        very_late_wave = max(0, wave - 75)
        speed_wave = min(wave, 50)

        mid_wave = max(0, wave - 25)
        count = max(
            6,
            5
            + int(2.25 * math.sqrt(wave))
            + int(0.08 * wave)
            + int(0.60 * math.sqrt(very_late_wave)),
        )
        hp_scale = (
            1.0 + 0.095 * (wave - 1) + 0.0020 * mid_wave**2 + 0.0060 * late_wave**2
        )
        hp = 14 * hp_scale * diff_mul
        spd = (1.02 + 0.02 * (speed_wave - 1)) * (0.95 + 0.05 * diff_mul)
        return (count, hp, spd)

    def composition_for_wave(self, wave):
        count, hp, spd = self.base_wave_params(wave)
        groups: List[SpawnGroup] = []
        grunt = int(count * 0.6)
        runner = int(count * 0.2) if wave >= 3 and wave % 2 == 0 else 0
        tank = int(count * 0.15) if wave >= 5 and wave % 3 == 0 else 0
        shield = int(count * 0.12) if wave >= 7 and wave % 4 == 0 else 0
        swarm = int(count * 0.25) if wave >= 9 and wave % 2 == 1 else 0
        used = grunt + runner + tank + shield + swarm
        if used < count:
            grunt += count - used
        # Enemy: Grunt
        if grunt > 0:
            groups.append(SpawnGroup("grunt", grunt, hp, spd, armor=0.0))
        # Enemy: Runner
        if runner > 0:
            groups.append(SpawnGroup("runner", runner, hp * 0.6, spd * 1.55, armor=0.0))
        # Enemy: Tank
        if tank > 0:
            groups.append(SpawnGroup("tank", tank, hp * 1.9, spd * 0.68, armor=0.0))
        # Enemy: Shield
        if shield > 0:
            groups.append(SpawnGroup("shield", shield, hp * 1.2, spd * 0.92, armor=3.0))
        # Enemy: Swarm
        if swarm > 0:
            groups.append(SpawnGroup("swarm", swarm, hp * 0.5, spd * 1.25, armor=0.0))
        # Enemy: Boss
        if wave % 5 == 0:
            groups.append(
                SpawnGroup("boss", 1, hp * 3.0, spd * 1.05, armor=3.0, boss=True)
            )
        return groups

    def preview_text_for_wave(self, wave):
        groups = self.composition_for_wave(wave)
        agg = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
        for g in groups:
            agg[g.etype][0] += g.count
            agg[g.etype][1] += g.hp * g.count
            agg[g.etype][2] += g.speed * g.count
            agg[g.etype][3] += g.armor * g.count
        lines = []
        for et in ["grunt", "runner", "tank", "shield", "swarm", "boss"]:
            if et in agg:
                c, H, S, A = agg[et]
                H /= c
                S /= c
                A /= c
                name = et.capitalize()
                lines.append(
                    f"{name}: x{c}  HP {int(H)}  SPD {S:.2f}"
                    + (f"  ARM {A:.1f}" if A > 0 else "")
                )
        return (lines, groups)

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
        return gap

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
        r.wave_clear_at = 0.0
        r.enemies.clear()
        _, groups = self.preview_text_for_wave(r.wave)
        r.spawn_groups = [
            SpawnGroup(g.etype, g.count, g.hp, g.speed, g.armor, g.boss) for g in groups
        ]
        r.spawn_group_idx = 0
        r.spawn_rot = 0
        # A new wave starts with all towers ready to fire.
        for tower in r.towers:
            tower.last_shot = -1e9
        r.next_spawn_t = r.sim_time
        self.prepare_spawn_lanes()
        self.log(f"Wave {r.wave} begins!")

    def prepare_spawn_lanes(self):
        r = self.run
        r.spawn_lanes = plan_spawns(r.spawn_groups, len(r.starts),
                                   r.map_seed or 0, r.wave, r.sim_time,
                                   self.spawn_gap_for_wave)

    def finish_wave(self):
        r = self.run
        r.phase = BUILD
        r.spawn_lanes.clear()
        r.wave_clear_at = 0.0
        base_reward = {"Easy": 95, "Normal": 90, "Hard": 85}[r.difficulty]
        reward = base_reward + 12 * r.wave + int(8 * math.sqrt(r.wave))
        r.coins += reward
        r.score += 55 + 14 * r.wave
        just_cleared = r.wave
        r.wave += 1
        self.log(f"Wave cleared! +{reward} coins")
        r.ui_data["pending_relic"] = just_cleared % 10 == 0
        self.open_recap_modal()
