"""Tower catalog and economy constants; keep balance values in one place."""

from .models import TowerSpec

# A copy is 20% of base cost more for each previous purchase of its type.
COPY_COST_STEP = 20
SELL_PERCENT = 60
MINT_WAVE_GOLD = 6
MINT_KILL_GOLD = 2
MINT_KILL_UPGRADE_CAP = 3
BEACON_DAMAGE = 0.15
BEACON_RATE = 0.10
BEACON_UPGRADE_CAP = 3
SUPPORT_RANGE_CAP = 4

# Tower: Arrow — inexpensive general-purpose damage.
TOWER_SPECS = {
    "arrow": TowerSpec("arrow", "Arrow", 50, 9, 1.3, 4, (100, 190, 255)),
    # Tower: Cannon — area damage.
    "cannon": TowerSpec("cannon", "Cannon", 90, 22, 0.40, 6, (220, 170, 90), splash=2),
    # Tower: Frost — slowing.
    "frost": TowerSpec("frost", "Frost", 60, 5, 0.9, 4, (160, 220, 255), slow=0.45),
    "storm": TowerSpec("storm", "Storm", 110, 6, 2.2, 5, (200, 120, 240)),
    "poison": TowerSpec("poison", "Poison", 70, 3, 1.0, 4, (120, 220, 120)),
    "chain": TowerSpec("chain", "Chain", 120, 5, 1.6, 4, (200, 200, 120)),
    "sniper": TowerSpec("sniper", "Sniper", 140, 28, 0.35, 7, (220, 120, 160)),
    # Tower: Mint — nearby final kills and wave-completion income.
    "mint": TowerSpec("mint", "Mint", 85, 0, 0, 3, (245, 200, 80), role="economy"),
    # Tower: Beacon — nearby offensive tower damage and fire rate.
    "beacon": TowerSpec("beacon", "Beacon", 100, 0, 0, 2, (112, 225, 205), role="support"),
    # Tower: Ballista — dependable armor penetration rather than critical hits.
    "ballista": TowerSpec("ballista", "Ballista", 115, 24, 0.55, 5,
                          (190, 150, 105), pierce=0.5),
}
TOWER_SHORT = dict(zip(TOWER_SPECS, ("A", "C", "F", "S", "P", "Ch", "Sn", "M", "B", "Bl")))
LEGACY_TOWERS = tuple(TOWER_SPECS)[:7]
