"""In-run upgrades, unlocks, recap and relic choices."""

import random
from collections import (
    defaultdict,
)
from .config import (
    BUILD,
)
from .models import (
    Tower,
)


class ProgressionMixin:
    """In-run upgrades, unlocks, recap and relic choices."""

    def open_upgrades(self):
        r = self.run
        if r.phase != BUILD or r.ui_mode != "none":
            return
        sel = next((t for t in r.towers if t.selected), None)
        if not sel:
            self.log("Click a tower to select, then press U.")
            return
        base_cost = self.upgrade_cost(sel)
        opts = [
            ("[1] +10% Damage", "dmg", +0.1),
            ("[2] +10% Fire Rate", "rof", +0.1),
            ("[3] +1 Range", "rng", +1),
        ]
        if sel.tkey == "poison":
            opts.append(("[4] +1 Poison Potency", "pois", +1))
        elif sel.tkey == "chain":
            opts.append(("[4] +1 Chain Bounce", "bounce", +1))
        elif sel.tkey == "sniper":
            opts.append(("[4] +5% Crit Chance", "crit", +0.05))
        r.ui_mode = "upgrade"
        r.ui_data = {"tower": sel, "cost": base_cost, "options": opts}
        self.log(f"Upgrade cost: {base_cost}. Press option key or ESC to cancel.")

    def apply_upgrade_choice(self, key_idx):
        r = self.run
        if r.ui_mode != "upgrade":
            return
        sel: Tower = r.ui_data["tower"]
        cost = r.ui_data["cost"]
        opts = r.ui_data["options"]
        if not 0 <= key_idx < len(opts):
            return
        if r.coins < cost:
            self.log(f"Need {cost} coins")
            r.ui_mode = "none"
            r.ui_data.clear()
            return
        tag = opts[key_idx][1]
        if tag == "crit" and sel.crit_chance >= 0.5:
            self.log("Critical chance upgrade is already at its cap.")
            return
        r.coins -= cost
        if tag == "dmg":
            sel.dmg_mod += 0.1
            self.log("+10% damage applied")
        elif tag == "rof":
            sel.rof_mod += 0.1
            self.log("+10% fire rate applied")
        elif tag == "rng":
            sel.rng_mod += 1
            self.log("+1 range applied")
        elif tag == "pois":
            sel.poison_bonus += 1.0
            self.log("+1 poison potency")
        elif tag == "bounce":
            sel.chain_bounces += 1
            self.log("+1 chain bounce")
        elif tag == "crit":
            sel.crit_chance = min(0.5, sel.crit_chance + 0.05)
            self.log("+5% crit chance")
        r.ui_mode = "none"
        r.ui_data.clear()

    def open_unlocks(self):
        r = self.run
        if r.phase != BUILD or r.ui_mode != "none":
            return
        choices = [
            k
            for k in ["frost", "storm", "poison", "chain", "sniper"]
            if not r.unlocked.get(k, False)
        ]
        if not choices:
            self.log("All run unlocks taken.")
            return
        opts = []
        costs = []
        for k in choices:
            spec = self.specs[k]
            cost = int(spec.base_cost * 2.4)
            opts.append(f"{spec.name}  —  Cost: {cost}")
            costs.append(cost)
        r.ui_mode = "unlock"
        r.ui_data = {"choices": choices, "labels": opts, "costs": costs}
        self.log("Choose a tower to unlock (1–5) or ESC to cancel.")

    def apply_unlock_choice(self, idx):
        r = self.run
        if r.ui_mode != "unlock":
            return
        labels = r.ui_data["labels"]
        choices = r.ui_data["choices"]
        costs = r.ui_data["costs"]
        if not 0 <= idx < len(choices):
            return
        cost = costs[idx]
        key = choices[idx]
        if r.coins < cost:
            self.log(f"Need {cost} coins")
            r.ui_mode = "none"
            r.ui_data.clear()
            return
        r.coins -= cost
        r.unlocked[key] = True
        self.log(f"Unlocked {self.specs[key].name} (-{cost})")
        r.ui_mode = "none"
        r.ui_data.clear()

    def open_recap_modal(self):
        r = self.run
        towers_stats = [
            (i, t.tkey, t.level, t.dmg_done, t.shots, t.hits, t.label_idx)
            for i, t in enumerate(r.towers)
        ]
        by_type = defaultdict(lambda: {"dmg": 0.0, "shots": 0, "hits": 0, "count": 0})
        for i, key, lv, dmg, shots, hits, idx in towers_stats:
            by_type[key]["dmg"] += dmg
            by_type[key]["shots"] += shots
            by_type[key]["hits"] += hits
            by_type[key]["count"] += 1
        top_sorted = sorted(towers_stats, key=lambda e: e[3], reverse=True)[:8]
        r.ui_mode = "recap"
        r.ui_data = {
            "top": top_sorted,
            "by_type": by_type,
            "pending_relic": r.ui_data.get("pending_relic", False),
        }

    def open_relic_modal(self):
        r = self.run
        all_opts = [
            ("Runic Engravings", "global_rng", 1, "All towers +1 range"),
            ("Wind Totem", "global_rof", 0.1, "+10% fire rate (all towers)"),
            ("Battle Hymn", "global_dmg", 0.1, "+10% damage (all towers)"),
            ("Lucky Pouch", "coin_kill", 1, "+1 coin on kill"),
            ("Sacred Idol", "life", 1, "+1 life now"),
            ("Frost Sigil", "frost_slow", 0.05, "Frost slow +5%"),
            ("Static Capacitor", "chain_bounce", 1, "Chain +1 bounce"),
            ("Toxic Phials", "poison_potency", 1, "Poison +1 potency & +0.5 hit dmg"),
            ("Sharpscope", "sniper_crit", 0.05, "Sniper +5% crit chance"),
        ]
        random.shuffle(all_opts)
        picks = all_opts[:3]
        r.ui_mode = "relic"
        r.ui_data = {"relics": picks}
        self.log("Choose a relic (1–3) or ESC to skip.")

    def apply_relic_choice(self, idx):
        r = self.run
        if r.ui_mode != "relic":
            return
        relics = r.ui_data["relics"]
        if not 0 <= idx < len(relics):
            return
        name, key, val, desc = relics[idx]
        if key == "life":
            r.lives += int(val)
        else:
            r.relics[key] = r.relics.get(key, 0.0) + val
        self.log(f"Relic taken: {name} — {desc}")
        r.ui_mode = "none"
        r.ui_data.clear()
