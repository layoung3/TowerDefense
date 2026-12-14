"""Tower placement, sale and derived stats."""

from .config import (
    GRID_W,
    GRID_H,
)
from .models import Tower
from .tower_catalog import (COPY_COST_STEP, SELL_PERCENT, MINT_WAVE_GOLD,
                            MINT_KILL_GOLD, BEACON_DAMAGE, BEACON_RATE,
                            SUPPORT_RANGE_CAP)


class TowerMixin:
    """Tower placement, sale and derived stats."""

    def purchase_cost(self, key):
        base = self.specs[key].base_cost
        count = self.run.tower_purchases.get(key, 0)
        return (base * (100 + COPY_COST_STEP * count) + 99) // 100

    def place_tower(self, gx, gy):
        r = self.run
        if r.ui_mode != "none":
            return
        if not (0 <= gx < GRID_W and 0 <= gy < GRID_H):
            return
        for t in r.towers:
            t.selected = False
        for t in r.towers:
            if t.gx == gx and t.gy == gy:
                t.selected = True
                self.selected_tkey = None
                self.log(f"Selected {self.specs[t.tkey].name}")
                return
        if r.grid[gy][gx] != 2:
            return
        if any((t.gx == gx and t.gy == gy for t in r.towers)):
            return
        if not self.selected_tkey or not r.unlocked.get(self.selected_tkey, False):
            return
        spec = self.specs[self.selected_tkey]
        cost = self.purchase_cost(spec.key)
        if r.coins < cost:
            self.log(f"Not enough coins for {spec.name} (need {cost}).")
            return
        r.coins -= cost
        idx = r.tower_purchases.get(spec.key, 0) + 1
        r.tower_purchases[spec.key] = idx
        tw = Tower(spec.key, gx, gy, label_idx=idx, id=r.next_tower_id,
                   purchase_price=cost, placed_wave=r.wave)
        r.next_tower_id += 1
        r.towers.append(tw)
        self.log(f"Placed {spec.name} #{idx} ({cost})")

    def sell_tower(self, gx, gy):
        r = self.run
        if r.ui_mode != "none":
            return
        for i, t in enumerate(r.towers):
            if t.gx == gx and t.gy == gy:
                refund = (t.purchase_price or self.specs[t.tkey].base_cost) * SELL_PERCENT // 100
                r.coins += refund
                r.towers.pop(i)
                self.log(f"Sold (+{refund})")
                return

    def upgrade_cost(self, tower: Tower):
        investment = (
            tower.dmg_mod / 0.1
            + tower.rof_mod / 0.1
            + tower.rng_mod
            + tower.poison_bonus
            + tower.chain_bounces
            + tower.crit_chance / 0.05
            + tower.income_upgrade
            + tower.aura_upgrade
            + tower.armor_pierce / 0.1
        )
        return round(35 + 12 * (tower.level - 1) + 14 * investment)

    def support_range(self, tower):
        return min(SUPPORT_RANGE_CAP, self.specs[tower.tkey].rng + tower.rng_mod)

    @staticmethod
    def within_range(tower, x, y, radius):
        return (tower.gx - x) ** 2 + (tower.gy - y) ** 2 <= radius ** 2

    def beacon_strength(self, beacon):
        levels = beacon.level - 1
        return (BEACON_DAMAGE + 0.05 * beacon.aura_upgrade + 0.01 * levels,
                BEACON_RATE + 0.03 * beacon.aura_upgrade + 0.01 * levels)

    def active_beacon(self, tower):
        # Only the strongest aura applies; support towers cannot buff each other.
        if self.specs[tower.tkey].role != "attack":
            return None
        beacons = [b for b in self.run.towers if b.tkey == "beacon"
                   and self.within_range(b, tower.gx, tower.gy, self.support_range(b))]
        return max(beacons, key=lambda b: (*self.beacon_strength(b), -b.id), default=None)

    def beacon_bonuses(self, tower):
        beacon = self.active_beacon(tower)
        return self.beacon_strength(beacon) if beacon else (0.0, 0.0)

    def mint_payout(self, mint):
        return MINT_WAVE_GOLD + 2 * mint.income_upgrade + mint.level - 1

    def mint_kill_bonus(self, enemy):
        """A final kill pays at most one nearby Mint, including poison kills."""
        mints = [m for m in self.run.towers if m.tkey == "mint"
                 and self.within_range(m, enemy.gx, enemy.gy, self.support_range(m))]
        if not mints:
            return
        mint = max(mints, key=lambda m: (m.income_upgrade, -m.id))
        bonus = MINT_KILL_GOLD + mint.income_upgrade
        self.run.coins += bonus
        mint.gold_generated += bonus
        mint.support_assists += 1
        self.gain_tower_xp(mint)

    def mint_wave_income(self):
        # No last-second placement payout: Mint must be present before wave start.
        total = 0
        for mint in self.run.towers:
            if mint.tkey == "mint" and mint.placed_wave < self.run.wave:
                payout = self.mint_payout(mint)
                mint.gold_generated += payout
                total += payout
        return total

    def calc_stats(self, t: Tower):
        spec = self.specs[t.tkey]
        if spec.role != "attack":
            return (0.0, 0.0, self.support_range(t))
        dmg, rof, rng = t.base_stats(spec)
        r = self.run
        rel = r.relics
        dmg *= 1.0 + rel.get("global_dmg", 0.0)
        rof *= 1.0 + rel.get("global_rof", 0.0)
        rng += int(rel.get("global_rng", 0.0))
        damage_bonus, rate_bonus = self.beacon_bonuses(t)
        return (dmg * (1 + damage_bonus), rof * (1 + rate_bonus), rng)
