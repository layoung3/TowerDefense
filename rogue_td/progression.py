"""In-run upgrades, unlocks, recap and relic choices."""

import random
from .targeting import TARGET_MODES, PRIORITIES
from .tower_catalog import SUPPORT_RANGE_CAP, MINT_KILL_UPGRADE_CAP, BEACON_UPGRADE_CAP
from collections import (
    defaultdict,
)
from .models import (
    Tower,
)


class ProgressionMixin:
    """In-run upgrades, unlocks, recap and relic choices."""

    def open_upgrades(self):
        # Upgrade and unlock dialogs pause simulation in either phase.
        r = self.run
        if r.ui_mode != "none":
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
        if sel.tkey == "mint":
            opts = [("[1] +1 gold per kill / +2 per wave", "income", 1),
                    ("[2] +1 support range", "rng", 1)]
        elif sel.tkey == "beacon":
            opts = [("[1] +5% damage / +3% fire rate aura", "aura", 1),
                    ("[2] +1 support range", "rng", 1)]
        elif sel.tkey == "ballista":
            opts.append(("[4] +10% armor penetration", "pierce", 0.1))
        elif sel.tkey == "poison":
            opts.append(("[4] +1 Poison Potency", "pois", +1))
        elif sel.tkey == "chain":
            opts.append(("[4] +1 Chain Bounce", "bounce", +1))
        elif sel.tkey == "sniper":
            opts.append(("[4] +5% Crit Chance", "crit", +0.05))
        r.ui_mode = "upgrade"
        r.ui_data = {"tower": sel, "cost": base_cost, "options": opts, "cursor": 0}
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
        if ((tag == "income" and sel.income_upgrade >= MINT_KILL_UPGRADE_CAP)
                or (tag == "aura" and sel.aura_upgrade >= BEACON_UPGRADE_CAP)
                or (tag == "rng" and self.specs[sel.tkey].role != "attack" and self.support_range(sel) >= SUPPORT_RANGE_CAP)
                or (tag == "pierce" and self.specs[sel.tkey].pierce + sel.armor_pierce >= 0.9 - 1e-9)):
            self.log("Upgrade is already at its cap.")
            return
        r.coins -= cost
        if tag == "income":
            sel.income_upgrade += 1
        elif tag == "aura":
            sel.aura_upgrade += 1
        elif tag == "pierce":
            sel.armor_pierce = min(0.9 - self.specs[sel.tkey].pierce, sel.armor_pierce + 0.1)
        elif tag == "dmg":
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

    def open_target_menu(self, kind):
        run = self.run
        if run.ui_mode != "none" or kind not in ("targeting", "priority"):
            return
        tower = next((t for t in run.towers if t.selected), None)
        if tower is None:
            self.log("Click a tower to select it first.")
            return
        if self.specs[tower.tkey].role != "attack":
            self.log("Support towers do not target enemies.")
            return
        options = TARGET_MODES if kind == "targeting" else PRIORITIES
        value = tower.target_mode if kind == "targeting" else tower.prio
        if value == "Strongest":
            value = "Highest Health"
        cursor = next((i for i, option in enumerate(options) if option[0] == value), 0)
        run.ui_mode = kind
        run.ui_data = {"tower": tower, "cursor": cursor}

    def apply_target_choice(self, index):
        run = self.run
        if run.ui_mode not in ("targeting", "priority"):
            return
        options = TARGET_MODES if run.ui_mode == "targeting" else PRIORITIES
        if not 0 <= index < len(options):
            return
        tower = run.ui_data["tower"]
        value = options[index][0]
        if run.ui_mode == "targeting":
            tower.target_mode = value
        else:
            tower.prio = value
        self.log(f"{run.ui_mode.title()} → {value}")
        run.ui_mode = "none"
        run.ui_data.clear()

    def open_unlocks(self):
        r = self.run
        if r.ui_mode != "none":
            return
        if not r.legacy_loadout:
            self.log("Unlock towers in the main menu before your next run.")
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
        if r.ui_mode != "unlock" or not r.legacy_loadout:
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
            "boss_tokens": r.ui_data.get("boss_tokens", 0),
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
