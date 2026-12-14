"""Target selection, damage and tower combat."""

import random
from .models import (
    Tower,
    Enemy,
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
                dist_to_exit = min(
                    (abs(e.gx - ex) + abs(e.gy - ey) for ex, ey in r.exits)
                )
                cand.append((e, dist_to_exit))
        if not cand:
            return (None, dmg, rof, spec)
        subset = cand
        if t.prio != "None":
            if t.prio == "Boss":
                subset = [ed for ed in cand if ed[0].boss]
            elif t.prio == "Fast":
                subset = [ed for ed in cand if ed[0].tag_fast]
            elif t.prio == "Armored":
                subset = [ed for ed in cand if ed[0].armor > 0.0]
            elif t.prio == "Swarm":
                subset = [ed for ed in cand if ed[0].tag_swarm]
            if not subset:
                subset = cand
        mode = t.target_mode
        if mode == "First":
            target = min(subset, key=lambda ed: ed[1])[0]
        elif mode == "Last":
            target = max(subset, key=lambda ed: ed[1])[0]
        elif mode == "Strongest":
            target = max(subset, key=lambda ed: ed[0].hp)[0]
        else:
            target = min(
                subset, key=lambda ed: abs(ed[0].gx - t.gx) + abs(ed[0].gy - t.gy)
            )[0]
        return (target, dmg, rof, spec)

    def on_kill(self, t, spec):
        r = self.run
        r.coins += 5 + r.wave // 3 + int(r.relics.get("coin_kill", 0.0))
        r.score += 3 + r.wave // 2
        t.xp += 1.0
        self.spawn_text(
            *self.enemy_center(self._dummy_enemy_for_pos(t.gx, t.gy)),
            "K.O.",
            (255, 220, 120),
        )
        xp_needed = 8 + 4 * t.level + 2 * (t.level - 1) ** 2
        if t.xp >= xp_needed and t.level < 7:
            t.level += 1
            t.xp = 0.0
            self.log(f"{spec.name} #{t.label_idx} leveled to {t.level}!")

    def _dummy_enemy_for_pos(self, gx, gy):
        return Enemy(gx, gy, 1, 1, 0.0)

    def _register_shot(self, t: Tower):
        t.shots += 1

    def _register_hit(self, t: Tower, count: int = 1):
        t.hits += count

    def deal_damage(self, t, target, amount, spec, splash=False):
        if not splash:
            radius = 5 if spec.key == "cannon" else 3
            self.spawn_projectile(t, target, spec.color, radius=radius)
        eff = amount * (1.0 - min(0.8, target.armor * (1.0 - t.armor_pierce) / 10.0))
        target.hp -= eff
        t.dmg_done += max(0.0, min(eff, target.hp + eff))
        self.spawn_text(
            *self.enemy_center(target),
            f"{int(eff)}",
            (255, 220, 220) if not splash else (255, 200, 160),
        )
        self._register_hit(t, 1)
        slow_amt = spec.slow
        if spec.key == "frost":
            slow_amt = min(0.9, slow_amt + self.run.relics.get("frost_slow", 0.0))
        if slow_amt > 0 and (not splash) and (not target.boss):
            target.slow_until = self.run.sim_time + 1.1
        if target.hp <= 0:
            try:
                self.run.enemies.remove(target)
            except:
                pass
            self.on_kill(t, spec)

    def tick_towers(self, dt):
        r = self.run
        now = r.sim_time
        for t in r.towers:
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
                    hits = 0
                    for e in r.enemies[:]:
                        if abs(e.gx - target.gx) + abs(e.gy - target.gy) <= spec.splash:
                            self.deal_damage(
                                t,
                                e,
                                dmg * (0.66 if e is not target else 1.0),
                                spec,
                                splash=e is not target,
                            )
                            hits += 1
                    if hits > 1:
                        self._register_hit(t, hits - 1)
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
                    target.dots.append((dot, now + 2.5))
                # Tower: Chain — bouncing attacks
                elif key == "chain":
                    extra = int(self.run.relics.get("chain_bounce", 0.0))
                    remaining = t.chain_bounces + 2 + extra
                    victim = target
                    dealt_first = False
                    visited = set()
                    local_hits = 0
                    while remaining > 0 and victim:
                        self.deal_damage(
                            t, victim, dmg * (0.85 if dealt_first else 1.0), spec
                        )
                        visited.add(victim.id)
                        dealt_first = True
                        remaining -= 1
                        local_hits += 1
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
                    if local_hits > 1:
                        self._register_hit(t, local_hits - 1)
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
