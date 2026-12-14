"""Tower placement, sale and derived stats."""

from .config import (
    GRID_W,
    GRID_H,
)
from .models import (
    Tower,
)


class TowerMixin:
    """Tower placement, sale and derived stats."""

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
        cost = spec.base_cost
        if r.coins < cost:
            self.log(f"Not enough coins for {spec.name} (need {cost}).")
            return
        r.coins -= cost
        idx = 1 + max((t.label_idx for t in r.towers
                       if t.tkey == self.selected_tkey), default=0)
        tw = Tower(self.selected_tkey, gx, gy, label_idx=idx, id=r.next_tower_id)
        r.next_tower_id += 1
        r.towers.append(tw)
        self.log(f"Placed {spec.name} #{idx} ({cost})")

    def sell_tower(self, gx, gy):
        r = self.run
        if r.ui_mode != "none":
            return
        for i, t in enumerate(r.towers):
            if t.gx == gx and t.gy == gy:
                refund = int(self.specs[t.tkey].base_cost * 0.6)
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
        )
        return int(35 + 12 * (tower.level - 1) + 14 * investment)

    def calc_stats(self, t: Tower):
        spec = self.specs[t.tkey]
        dmg, rof, rng = t.base_stats(spec)
        r = self.run
        rel = r.relics
        dmg *= 1.0 + rel.get("global_dmg", 0.0)
        rof *= 1.0 + rel.get("global_rof", 0.0)
        rng += int(rel.get("global_rng", 0.0))
        return (dmg, rof, rng)
