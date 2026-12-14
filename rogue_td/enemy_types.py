"""Enemy and boss definitions. Stats are multipliers of the wave baseline."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EnemyType:
    name: str
    hp: float
    speed: float
    armor: float = 0
    ability: str = ""
    description: str = ""
    color: tuple[int, int, int] = (240, 120, 120)


ENEMY_TYPES = {
    # Enemy: Grunt
    "grunt": EnemyType("Grunt", 1, 1, description="Standard enemy."),
    # Enemy: Runner
    "runner": EnemyType("Runner", 0.6, 1.55, description="Fast, low health.",
                        color=(255, 170, 70)),
    # Enemy: Tank
    "tank": EnemyType("Tank", 1.9, 0.68, description="Slow, high health.",
                      color=(165, 105, 220)),
    # Enemy: Shield
    "shield": EnemyType("Shield", 1.2, 0.92, 3, description="Armored against direct hits.",
                        color=(100, 180, 255)),
    # Enemy: Swarm
    "swarm": EnemyType("Swarm", 0.5, 1.25, description="Small, fast enemy.",
                       color=(120, 235, 130)),
    # Enemy: Healer
    "healer": EnemyType("Healer", 0.9, 0.88, ability="heal",
                        description="Every 3s heals nearby allies by 12% of max HP.",
                        color=(250, 222, 140)),
    # Enemy: Regenerator
    "regenerator": EnemyType("Regenerator", 1.1, 0.9, ability="regenerate",
                             description="Regains 2% of maximum HP per second.",
                             color=(82, 200, 165)),
    # Enemy: Commander
    "commander": EnemyType("Commander", 1.25, 0.9, ability="haste",
                           description="Nearby normal enemies move 15% faster.",
                           color=(220, 130, 250)),
    # Enemy: Skeleton
    "skeleton": EnemyType("Skeleton", 0.85, 0.95, ability="revive",
                          description="Revives once after 3s with 50% HP at its death location.",
                          color=(222, 216, 193)),
    # Legacy boss remains available for older saves.
    "boss": EnemyType("Boss", 3, 1.05, 3, description="Heavy enemy; immune to slows."),
    # Boss: Iron Warden
    "iron_warden": EnemyType("Iron Warden", 3.0, 0.82, 5,
                             description="Heavy armor reduces direct damage; poison bypasses armor.",
                             color=(175, 180, 195)),
    # Boss: Aegis Keeper
    "aegis_keeper": EnemyType("Aegis Keeper", 2.6, 1.0, 1, "barrier",
                              "A barrier absorbs damage equal to 35% of max HP.",
                              (105, 205, 255)),
    # Boss: Brood Marshal
    "brood_marshal": EnemyType("Brood Marshal", 2.8, 0.92, 2, "summon",
                               "Summons up to two swarm escorts at 5s intervals.",
                               (235, 150, 85)),
}

BOSS_TYPES = ("iron_warden", "aegis_keeper", "brood_marshal")
