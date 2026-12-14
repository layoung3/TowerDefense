"""Target selection, damage and tower combat."""

import random
from .targeting import select_target
from .models import (
    Tower,
    Enemy,
    PoisonEffect,
)


class CombatMixin:
    """Target selection, damage and tower combat."""

    def tower_targets(self, t):
        r = self.run
        spec = self.specs[t.tkey]
        dmg, rof, rng = self.calc_stats(t)
        R2 = rng * rng
        cand = []
        for e in r.enemies:
            dx = e.gx - t.gx
            dy = e.gy - t.gy
            if dx * dx + dy * dy <= R2:
                dist_to_exit = self.remaining_route(e)
                cand.append((e, dist_to_exit))
        if not cand:
            return (None, dmg, rof, spec)
        target = select_target(cand, t, self.effective_enemy_speed)
        return (target, dmg, rof, spec)

    def on_kill(self, t, spec):
        r = self.run
        r.coins += 4 + r.wave // 5 + int(r.relics.get("coin_kill", 0.0))
        r.score += 3 + r.wave // 2
        if t is None:
            return
        t.kills += 1
        self.gain_tower_xp(t)
        self.spawn_text(
            *self.enemy_center(self._dummy_enemy_for_pos(t.gx, t.gy)),
            "K.O.",
            (255, 220, 120),
        )
        beacon = self.active_beacon(t)
        if beacon is not None:
            beacon.support_assists += 1
            self.gain_tower_xp(beacon)

    def gain_tower_xp(self, tower):
        if tower.level >= 7:
            return
        tower.xp += 1
        xp_needed = 8 + 4 * tower.level + 2 * (tower.level - 1) ** 2
        if tower.xp >= xp_needed:
            tower.level += 1
            tower.xp -= xp_needed
            self.log(f"{self.specs[tower.tkey].name} #{tower.label_idx} leveled to {tower.level}!")

    def _dummy_enemy_for_pos(self, gx, gy):
        return Enemy(gx, gy, 1, 1, 0.0)

    def _register_shot(self, t: Tower):
        t.shots += 1

    def _register_hit(self, t: Tower, count: int = 1):
        t.hits += count

    def _apply_damage(self, target, amount, tower, color):
        """Credit actual health removed and award each kill exactly once."""
        if target.hp <= 0:
            return
        amount = max(0.0, amount)
        absorbed = min(target.barrier, amount)
        target.barrier -= absorbed
        damage = min(target.hp, amount - absorbed)
        target.hp -= damage
        if tower is not None:
            tower.dmg_done += damage + absorbed
        if damage + absorbed >= 1 or target.hp <= 0:
            self.spawn_text(*self.enemy_center(target), f"{damage + absorbed:.0f}", color)
        if target.hp <= 0:
            self.run.enemies.remove(target)
            # Skeleton: the first defeat creates an untargetable corpse, not a kill reward.
            if target.etype == "skeleton" and target.revives_left > 0:
                target.revives_left -= 1
                target.revive_at = self.run.sim_time + 3.0
                target.dots.clear()
                self.run.fallen_skeletons.append(target)
            else:
                self.on_kill(tower, self.specs[tower.tkey] if tower is not None else None)
                self.mint_kill_bonus(target)
                if target.boss:
                    self.run.boss_defeated = True

    def apply_poison_damage(self, target, effect, amount):
        # Poison bypasses armor as before. Sold towers cannot credit replacements.
        tower = next((t for t in self.run.towers if t.id == effect.tower_id), None)
        self._apply_damage(target, amount, tower, (180, 255, 140))

    def deal_damage(self, t, target, amount, spec, splash=False):
        if target.hp <= 0:
            return
        if not splash:
            radius = 5 if spec.key == "cannon" else 3
            self.spawn_projectile(t, target, spec.color, radius=radius)
        pierce = min(0.9, spec.pierce + t.armor_pierce)
        eff = amount * (1.0 - min(0.8, target.armor * (1.0 - pierce) / 10.0))
        self._register_hit(t, 1)
        self._apply_damage(target, eff, t, (255, 200, 160) if splash else (255, 220, 220))

        # Frost slows normal enemies; bosses retain their existing immunity.
        slow = spec.slow
        if spec.key == "frost":
            slow = min(0.9, slow + self.run.relics.get("frost_slow", 0.0))
        if slow > 0 and not splash and not target.boss and target.hp > 0:
            if target.slow_until <= self.run.sim_time:
                target.slow_amount = 0.0
            target.slow_amount = max(target.slow_amount, slow)
            target.slow_until = self.run.sim_time + 1.1

    def tick_towers(self, dt):
        r = self.run
        now = r.sim_time
        for t in r.towers:
            if self.specs[t.tkey].role != "attack":
                continue
            target, dmg, rof, spec = self.tower_targets(t)
            if not target:
                continue
            delay = 1.0 / max(0.1, rof)
            if now - t.last_shot >= delay:
                t.last_shot = now
                self._register_shot(t)
                key = t.tkey
                # Tower: Cannon — splash damage
                if key == "cannon" and spec.splash > 0:
                    for e in r.enemies[:]:
                        if abs(e.gx - target.gx) + abs(e.gy - target.gy) <= spec.splash:
                            self.deal_damage(
                                t,
                                e,
                                dmg * (0.66 if e is not target else 1.0),
                                spec,
                                splash=e is not target,
                            )
                # Tower: Poison — damage over time
                elif key == "poison":
                    self.deal_damage(
                        t,
                        target,
                        dmg * 0.6 + 0.5 * self.run.relics.get("poison_potency", 0.0),
                        spec,
                    )
                    dot = (
                        2.0
                        + 1.0 * t.poison_bonus
                        + self.run.relics.get("poison_potency", 0.0)
                    )
                    if target.hp > 0:
                        target.dots.append(PoisonEffect(dot, now + 2.5, t.id, now))
                # Tower: Chain — bouncing attacks
                elif key == "chain":
                    extra = int(self.run.relics.get("chain_bounce", 0.0))
                    remaining = t.chain_bounces + 2 + extra
                    victim = target
                    dealt_first = False
                    visited = set()
                    while remaining > 0 and victim:
                        self.deal_damage(
                            t, victim, dmg * (0.85 if dealt_first else 1.0), spec
                        )
                        visited.add(victim.id)
                        dealt_first = True
                        remaining -= 1
                        nxt = None
                        bestd = 1000000000.0
                        for e in r.enemies:
                            if e.id in visited:
                                continue
                            d = abs(e.gx - victim.gx) + abs(e.gy - victim.gy)
                            if d <= 2 and d < bestd:
                                bestd = d
                                nxt = e
                        victim = nxt
                # Tower: Sniper — critical strikes
                elif key == "sniper":
                    crit = random.random() < 0.12 + t.crit_chance + self.run.relics.get(
                        "sniper_crit", 0.0
                    )
                    amt = dmg * (1.8 if crit else 1.0)
                    if crit:
                        self.spawn_text(
                            *self.enemy_center(target), "CRIT!", (255, 255, 120)
                        )
                    t.armor_pierce = min(0.7, t.armor_pierce)
                    self.deal_damage(t, target, amt, spec)
                else:
                    self.deal_damage(t, target, dmg, spec)
