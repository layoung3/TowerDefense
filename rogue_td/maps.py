"""Seeded procedural maps built from explicit, validated routes.

Waypoints are easy to edit or reuse for authored maps. The grid is derived
from the route network, so every displayed path belongs to a usable route.
"""

import random
import time

from .config import GRID_W, GRID_H, MODE_SINGLE, MODE_BRANCH, MODE_MULTI
from .routing import MapLayout, MapRoute, expand_waypoints, validate_routes


def _single_routes(rng):
    # Vary the number and height of turns, leaving space between vertical legs.
    turns = rng.randint(3, 5)
    bands = [(2, 5), (14, 17)]
    if rng.randrange(2):
        bands.reverse()
    xs = [5 + 5 * i + rng.randint(0, 2) for i in range(turns)]
    y = rng.randint(*bands[0])
    points = [(1, y)]
    for i, x in enumerate(xs):
        points.append((x, y))
        y = rng.randint(*bands[(i + 1) % 2])
        points.append((x, y))
    points.append((GRID_W - 2, y))
    return [MapRoute(expand_waypoints(points))], "assigned"


def _branch_routes(rng, multi, rejoin):
    # Shared trunk with two genuine alternate lanes, with or without a rejoin.
    middle = rng.randint(8, 11)
    upper, lower = rng.randint(2, 5), rng.randint(14, 17)
    merge_x, split_x = rng.randint(5, 7), rng.randint(10, 12)
    join_x, exit_x = rng.randint(20, 22), rng.randint(26, 28)
    start_rows = [middle]
    if multi:
        start_rows = [upper, lower]
        if rng.randrange(2):
            start_rows.insert(1, middle)
    goal_rows = [middle] if rejoin else [upper, lower]
    if rejoin and multi and rng.randrange(2):
        goal_rows = [upper, lower]
    policy = "assigned" if len(goal_rows) == 1 or (multi and rng.randrange(2)) else "weighted"
    routes = []
    for i, sy in enumerate(start_rows):
        goals = [goal_rows[i % len(goal_rows)]] if policy == "assigned" else goal_rows
        for gy in goals:
            lanes = (upper, lower) if rejoin else (gy,)
            for lane in lanes:
                points = [(1, sy), (merge_x, sy), (merge_x, middle),
                          (split_x, middle), (split_x, lane)]
                if rejoin:
                    points.extend([(join_x, lane), (join_x, middle),
                                   (exit_x, middle), (exit_x, gy)])
                points.append((GRID_W - 2, gy))
                routes.append(MapRoute(expand_waypoints(points), rng.randint(1, 3)))
    return routes, policy


def _independent_routes(rng):
    # Separate lanes require defending more than one area of the map.
    bands = [(2, 7), (12, 17)] if rng.randrange(2) else [(2, 5), (8, 11), (14, 17)]
    routes = []
    for low, high in bands:
        rows = [low, high]
        if rng.randrange(2):
            rows.reverse()
        y = rows[0]
        points = [(1, y)]
        for x in (rng.randint(5, 8), rng.randint(12, 16), rng.randint(22, 25)):
            points.append((x, y))
            y = rows[1] if y == rows[0] else rows[0]
            points.append((x, y))
        points.append((GRID_W - 2, y))
        routes.append(MapRoute(expand_waypoints(points)))
    return routes, "assigned"


def _merging_routes(rng):
    # Separate entrances join a single winding route to one goal.
    middle = rng.randint(8, 11)
    upper, lower = rng.randint(2, 5), rng.randint(14, 17)
    starts = [upper, lower]
    if rng.randrange(2):
        starts.insert(1, middle)
    merge_x = rng.randint(6, 8)
    bend_x, last_x = rng.randint(13, 16), rng.randint(23, 26)
    shared = [(merge_x, middle), (bend_x, middle), (bend_x, upper),
              (last_x, upper), (last_x, lower), (GRID_W - 2, lower)]
    return [MapRoute(expand_waypoints([(1, y), (merge_x, y), *shared]))
            for y in starts], "assigned"


def _crossing_routes(rng):
    # A horizontal lane crosses a vertical lane at one shared tile.
    # The explicit route sequence prevents an enemy from turning at the crossing.
    y = rng.randint(7, 12)
    x = rng.randint(12, 21)
    side = rng.choice((2, GRID_W - 3))
    return [
        MapRoute(expand_waypoints([(1, y), (GRID_W - 2, y)])),
        MapRoute(expand_waypoints([(side, 1), (x, 1), (x, GRID_H - 2)])),
    ], "assigned"


def generate_map(mode, seed):
    """Return a reproducible map with valid routes for every terminal."""
    if mode not in (MODE_SINGLE, MODE_BRANCH, MODE_MULTI):
        raise ValueError("Unknown map mode")
    rng = random.Random(seed)
    if mode == MODE_SINGLE:
        routes, policy = _single_routes(rng)
    elif mode == MODE_BRANCH:
        routes, policy = _branch_routes(rng, multi=False, rejoin=bool(rng.randrange(2)))
    else:
        topology = rng.randrange(5)
        if topology == 0:
            routes, policy = _independent_routes(rng)
        elif topology == 1:
            routes, policy = _merging_routes(rng)
        elif topology == 4:
            routes, policy = _crossing_routes(rng)
        else:
            routes, policy = _branch_routes(rng, multi=True, rejoin=topology == 2)
    # Flip the entire network together; paths and terminal assignments stay valid.
    flip_x, flip_y = rng.randrange(2), rng.randrange(2)
    routes = [MapRoute(tuple((GRID_W - 1 - x if flip_x else x,
                              GRID_H - 1 - y if flip_y else y)
                             for x, y in route.points), route.weight)
              for route in routes]
    starts = list(dict.fromkeys(route.points[0] for route in routes))
    exits = list(dict.fromkeys(route.points[-1] for route in routes))
    grid = [[0] * GRID_W for _ in range(GRID_H)]
    path = {point for route in routes for point in route.points}
    for x, y in path:
        grid[y][x] = 1
    # Preserve the original two-tile orthogonal construction buffer.
    for x, y in path:
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1),(2,0),(-2,0),(0,2),(0,-2)):
            nx, ny = x + dx, y + dy
            if 1 <= nx < GRID_W - 1 and 1 <= ny < GRID_H - 1 and grid[ny][nx] == 0:
                grid[ny][nx] = 2
    validate_routes(grid, starts, exits, routes, policy)
    return MapLayout(grid, starts, exits, routes, seed, policy)


class MapMixin:
    def new_map(self, mode, seed=None):
        if seed is None:
            seed = int(time.time() * 1000) % 2**32
        return generate_map(mode, seed)
