"""Versioned run saves and local leaderboards."""

import json
import os
import tempfile
import time
from dataclasses import fields, is_dataclass
from pathlib import Path

from .config import (
    ALL_MODES, BUILD, COMBAT, DIFFICULTIES, GRID_H, GRID_W,
    LEADERBOARD_PATH, SAVE_PATH, SAVE_SCHEMA, VERSION,
)
from .models import Enemy, PoisonEffect, RunState, SpawnGroup, SpawnLane, SpawnTicket, Tower
from .spawning import validate_schedule
from .routing import MapRoute, validate_routes


def _json_value(value):
    """Convert models and nested collections without defaultdict/asdict pitfalls."""
    if is_dataclass(value):
        return {field.name: _json_value(getattr(value, field.name))
                for field in fields(value)}
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value


def _write_json(path, data):
    """Replace the previous file only after a complete new file is written."""
    path = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=path.name + ".", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _encode_run(run):
    payload = _json_value(run)
    if run.ui_mode in ("upgrade", "targeting", "priority"):
        # The upgrade dialog must reference the actual tower after loading,
        # not a second deserialized copy of that tower.
        tower = run.ui_data["tower"]
        payload["ui_data"].pop("tower")
        payload["ui_data"]["tower_position"] = [tower.gx, tower.gy]
    return payload


def _migrate_schema_two(payload):
    """Preserve CP02A progress; old poison sources and ranking cannot be proven."""
    data = dict(payload)
    data["towers"] = [{**t, "id": index} for index, t in enumerate(data["towers"], 1)]
    data["enemies"] = [
        {**e, "id": index, "slow_amount": 0.4,
         "dots": [{"dps": dps, "until": until, "tower_id": 0,
                   "applied_at": data["sim_time"]} for dps, until in e["dots"]]}
        for index, e in enumerate(data["enemies"], 1)
    ]
    data["next_tower_id"] = len(data["towers"]) + 1
    data["next_enemy_id"] = len(data["enemies"]) + 1
    data["ranked"] = False
    return data


def _decode_run(payload):
    data = dict(payload)
    data["towers"] = [Tower(**item) for item in data["towers"]]
    def decode_enemy(item):
        return Enemy(**{**item, "path_goal": tuple(item["path_goal"]),
                        "dots": [PoisonEffect(**dot) for dot in item["dots"]]})
    data["enemies"] = [decode_enemy(item) for item in data["enemies"]]
    data["fallen_skeletons"] = [decode_enemy(item) for item in data.get("fallen_skeletons", [])]
    data["spawn_groups"] = [SpawnGroup(**item) for item in data["spawn_groups"]]
    data["spawn_lanes"] = [SpawnLane(item["entrance"], item["next_at"],
                                     [SpawnTicket(**ticket) for ticket in item["pending"]])
                           for item in data.get("spawn_lanes", [])]
    data["starts"] = [tuple(point) for point in data["starts"]]
    data["exits"] = [tuple(point) for point in data["exits"]]
    data["relics"] = dict(data["relics"])
    data["route_plan"] = [MapRoute(tuple(tuple(p) for p in route["points"]), route["weight"])
                          for route in data.get("route_plan", [])]
    run = RunState(**data)
    if not isinstance(run.tower_purchases, dict) or any(type(n) is not int or n < 0 for n in run.tower_purchases.values()):
        raise ValueError("Invalid tower purchase counts")
    # Older saves lack historical purchase counts: retain known labels and prices.
    for tower in run.towers:
        run.tower_purchases[tower.tkey] = max(run.tower_purchases.get(tower.tkey, 0), tower.label_idx,
                                             sum(t.tkey == tower.tkey for t in run.towers))
        if (type(tower.purchase_price) is not int or tower.purchase_price < 0
                or type(tower.income_upgrade) is not int or not 0 <= tower.income_upgrade <= 3
                or type(tower.aura_upgrade) is not int or not 0 <= tower.aura_upgrade <= 3):
            raise ValueError("Invalid tower economy or support upgrades")
    if (
        run.mode not in ALL_MODES or run.difficulty not in DIFFICULTIES
        or run.phase not in (BUILD, COMBAT) or run.lives <= 0
        or not isinstance(run.wave, int) or run.wave < 1
        or not isinstance(run.sim_time, (int, float)) or run.sim_time < 0
        or len(run.grid) != GRID_H or any(len(row) != GRID_W for row in run.grid)
        or not run.starts or not run.exits
        or run.ui_mode not in ("none", "upgrade", "unlock", "recap", "relic", "wave_info", "targeting", "priority")
    ):
        raise ValueError("Invalid run state")
    if not run.legacy_loadout:
        if (not run.run_id or not 1 <= len(run.loadout) <= 4
                or len(set(run.loadout)) != len(run.loadout)
                or set(run.loadout) != {key for key, enabled in run.unlocked.items() if enabled}
                or any(t.tkey not in run.loadout for t in run.towers)):
            raise ValueError("Invalid saved loadout")
    if run.spawn_lanes:
        validate_schedule(run.spawn_lanes, run.spawn_groups, len(run.starts))
    if any(e.etype != "skeleton" or e.hp != 0 or e.revives_left != 0
           or e.revive_at <= 0 for e in run.fallen_skeletons):
        raise ValueError("Invalid fallen skeleton")
    if run.route_plan:
        if type(run.map_seed) is not int:
            raise ValueError("Invalid map seed")
        validate_routes(run.grid, run.starts, run.exits, run.route_plan, run.route_policy)
        for enemy in run.enemies + run.fallen_skeletons:
            if type(enemy.route_id) is not int or not 0 <= enemy.route_id < len(run.route_plan):
                raise ValueError("Invalid enemy route")
            route = run.route_plan[enemy.route_id].points
            if (not 0 <= enemy.route_index < len(route) - 1
                    or route[enemy.route_index] != (enemy.gx, enemy.gy)
                    or route[-1] != enemy.path_goal):
                raise ValueError("Invalid saved route progress")
    elif run.route_policy != "legacy" or any(e.route_id is not None for e in run.enemies + run.fallen_skeletons):
        raise ValueError("Missing route network")
    if run.ui_mode in ("upgrade", "targeting", "priority"):
        position = tuple(run.ui_data.pop("tower_position"))
        tower = next((t for t in run.towers if (t.gx, t.gy) == position), None)
        if tower is None:
            raise ValueError("Upgrade dialog references a missing tower")
        run.ui_data["tower"] = tower
    return run


class PersistenceMixin:
    """Read and write the modular game's save and leaderboard files."""

    def save_run(self):
        if self.run is None or self.run.lives <= 0:
            return False
        try:
            _write_json(SAVE_PATH, {
                "schema": SAVE_SCHEMA,
                "version": VERSION,
                "selected_tkey": self.selected_tkey,
                "run": _encode_run(self.run),
            })
            return True
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.log("Save failed; previous save retained.")
            return False

    def load_save_if_exists(self):
        try:
            data = _read_json(SAVE_PATH)
            schema = data["schema"]
            if schema == 2:
                payload = _migrate_schema_two(data["run"])
            elif schema in (3, 4, 5, 6, 7, 8, SAVE_SCHEMA):
                payload = data["run"]
            else:
                raise ValueError("Unsupported save schema")
            if schema < 7:
                # Pre-CP05 runs retain their in-run unlocks and cannot earn account tokens.
                payload = {**payload, "run_id": "", "legacy_loadout": True, "loadout": []}
            run = _decode_run(payload)
            if schema < 8 and run.phase == COMBAT and run.wave % 5 == 0:
                # CP05C paid at boss death. Preserve existing claims, but never
                # infer a kill from a missing boss (it may have escaped).
                run.boss_defeated = run.wave in self.profile.boss_claims.get(run.run_id, [])
            selected = data.get("selected_tkey")
            if selected is not None and selected not in self.specs:
                raise ValueError("Unknown selected tower")
            if (any(t.tkey not in self.specs for t in run.towers)
                    or any(key not in self.specs for key in run.loadout)):
                raise ValueError("Unknown saved tower")
        except FileNotFoundError:
            return False
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.log("Save could not be loaded; file retained.")
            return False
        self.run = run
        if self.debug:
            run.ranked = False
        self.selected_tkey = selected if run.unlocked.get(selected, False) else None
        self.sidebar_scroll = 0
        self.ftexts.clear()
        self.projectiles.clear()
        return True

    def clear_save(self):
        try:
            Path(SAVE_PATH).unlink(missing_ok=True)
        except OSError:
            self.log("Could not remove the previous save.")

    def _read_board(self):
        try:
            board = _read_json(LEADERBOARD_PATH)
            if not isinstance(board, dict):
                return {}
            return board
        except (OSError, ValueError, TypeError):
            return {}

    def add_leader(self, mode, name, score, difficulty):
        board = self._read_board()
        key = f"{mode}:{difficulty}"
        entries = self.get_board(mode, difficulty)
        entries.append({"name": name, "score": score, "ts": int(time.time())})
        board[key] = sorted(entries, key=lambda e: e["score"], reverse=True)[:20]
        try:
            _write_json(LEADERBOARD_PATH, board)
        except OSError:
            self.log("Leaderboard could not be saved.")

    def get_board(self, mode, difficulty):
        entries = self._read_board().get(f"{mode}:{difficulty}", [])
        if not isinstance(entries, list):
            return []
        return [e for e in entries if isinstance(e, dict)
                and isinstance(e.get("name"), str)
                and type(e.get("score")) is int and e["score"] > 0]
