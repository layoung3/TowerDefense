"""Run state and gameplay data models."""

from dataclasses import (
    dataclass,
    field,
)
from typing import (
    List,
    Tuple,
    Dict,
)
from .routing import MapRoute
from .config import (
    MODE_SINGLE,
    BUILD,
)


@dataclass
class TowerSpec:
    key: str
    name: str
    base_cost: int
    dmg: float
    rof: float
    rng: int
    color: Tuple[int, int, int]
    slow: float = 0.0
    splash: int = 0
    role: str = "attack"
    pierce: float = 0.0


@dataclass
class Tower:
    tkey: str
    gx: int
    gy: int
    level: int = 1
    xp: float = 0.0
    dmg_mod: float = 0.0
    rof_mod: float = 0.0
    rng_mod: int = 0
    last_shot: float = -1e9
    selected: bool = False
    dmg_done: float = 0.0
    shots: int = 0
    hits: int = 0
    poison_bonus: float = 0.0
    chain_bounces: int = 0
    crit_chance: float = 0.0
    armor_pierce: float = 0.0
    target_mode: str = "First"
    prio: str = "None"
    label_idx: int = 0
    id: int = 0
    kills: int = 0
    purchase_price: int = 0
    gold_generated: int = 0
    support_assists: int = 0
    income_upgrade: int = 0
    aura_upgrade: int = 0
    placed_wave: int = 0

    def base_stats(self, spec: "TowerSpec"):
        dmg = spec.dmg * (1.0 + 0.15 * (self.level - 1) + self.dmg_mod)
        rof = spec.rof * (1.0 + 0.1 * (self.level - 1) + self.rof_mod)
        rng = spec.rng + self.rng_mod
        return (dmg, rof, rng)


@dataclass
class PoisonEffect:
    dps: float
    until: float
    tower_id: int
    applied_at: float


@dataclass
class Enemy:
    gx: int
    gy: int
    hp: float
    max_hp: float
    speed: float
    etype: str = "grunt"
    boss: bool = False
    armor: float = 0.0
    slow_until: float = 0.0
    slow_amount: float = 0.0
    path_goal: Tuple[int, int] = (0, 0)
    progress: float = 0.0
    id: int = 0
    dots: List[PoisonEffect] = field(default_factory=list)
    tag_fast: bool = False
    tag_swarm: bool = False
    route_id: int | None = None
    route_index: int = 0
    barrier: float = 0.0
    barrier_max: float = 0.0
    ability_ready_at: float = 0.0
    summons_left: int = 0
    revives_left: int = 0
    revive_at: float = 0.0


@dataclass
class SpawnGroup:
    etype: str
    count: int
    hp: float
    speed: float
    armor: float = 0.0
    boss: bool = False


@dataclass
class SpawnTicket:
    group_index: int
    gap_after: float


@dataclass
class SpawnLane:
    entrance: int
    next_at: float
    pending: List[SpawnTicket] = field(default_factory=list)


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    ttl: float
    vy: float
    color: Tuple[int, int, int] = (255, 255, 255)


@dataclass
class Projectile:
    sx: float
    sy: float
    ex: float
    ey: float
    ttl: float
    max_ttl: float
    color: Tuple[int, int, int]
    radius: int = 3


@dataclass
class RunState:
    mode: str = MODE_SINGLE
    difficulty: str = "Normal"
    coins: int = 150
    wave: int = 1
    lives: int = 20
    phase: int = BUILD
    fast: bool = False
    unlocked: Dict[str, bool] = field(
        default_factory=lambda: {
            "arrow": True,
            "cannon": True,
            "frost": False,
            "storm": False,
            "poison": False,
            "chain": False,
            "sniper": False,
        }
    )
    grid: List[List[int]] = field(default_factory=list)
    starts: List[Tuple[int, int]] = field(default_factory=list)
    exits: List[Tuple[int, int]] = field(default_factory=list)
    towers: List[Tower] = field(default_factory=list)
    enemies: List[Enemy] = field(default_factory=list)
    spawn_groups: List[SpawnGroup] = field(default_factory=list)
    # Retained for decoding pre-independent-spawn saves; not used for new waves.
    next_spawn_t: float = 0.0
    spawn_group_idx: int = 0
    spawn_rot: int = 0
    score: int = 0
    name_entry: str = ""
    ui_mode: str = "none"
    ui_data: dict = field(default_factory=dict)
    wave_clear_at: float = 0.0
    relics: Dict[str, float] = field(default_factory=dict)
    # Combat time advances only while a wave is running.
    sim_time: float = 0.0
    next_tower_id: int = 1
    next_enemy_id: int = 1
    ranked: bool = True
    route_plan: List[MapRoute] = field(default_factory=list)
    route_policy: str = "legacy"
    map_seed: int | None = None
    show_arrows: bool = True
    spawn_lanes: List[SpawnLane] = field(default_factory=list)
    fallen_skeletons: List[Enemy] = field(default_factory=list)
    run_id: str = ""
    legacy_loadout: bool = True
    loadout: List[str] = field(default_factory=list)
    # A boss kill is recorded until the entire wave has resolved.
    boss_defeated: bool = False
    tower_purchases: Dict[str, int] = field(default_factory=dict)
