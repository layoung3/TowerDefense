"""Seeded procedural maps built from explicit, validated routes.

Waypoints are easy to edit or reuse for authored maps. The grid is derived
from the route network, so every displayed path belongs to a usable route.
"""

import random
import time

from .config import GRID_W, GRID_H, MODE_SINGLE, MODE_BRANCH, MODE_MULTI
from .routing import MapLayout, MapRoute, expand_waypoints, validate_routes


def _single_routes(rng):
    # A winding single lane, with alternating long vertical sections.
    rows = [rng.randint(2, 5), rng.randint(14, 17)]
    if rng.randrange(2):
        rows.reverse()
    xs = [rng.randint(5, 7), rng.randint(12, 14),
          rng.randint(19, 21), rng.randint(25, 27)]
    points = [(1, rows[0])]
    y = rows[0]
    for x in xs:
        points.append((x, y))
        y = rows[1] if y == rows[0] else rows[0]
        points.append((x, y))
    points.append((GRID_W - 2, y))
    return [MapRoute(expand_waypoints(points))], "assigned"


def _branch_routes(rng, multi):
    # Entrances merge into a trunk; two lanes split and rejoin before the exits.
    middle = rng.randint(8, 11)
    upper, lower = rng.randint(2, 5), rng.randint(14, 17)
    merge_x, split_x = rng.randint(5, 7), rng.randint(10, 12)
    join_x, exit_x = rng.randint(20, 22), rng.randint(26, 28)
    start_rows = [middle]
    if multi:
        start_rows = [upper, lower]
        if rng.randrange(2):
            start_rows.insert(1, middle)
    goal_rows = [middle]
    if multi and rng.randrange(2):
        goal_rows = [upper, lower]
    policy = "assigned" if len(goal_rows) == 1 or rng.randrange(2) else "weighted"
    routes = []
    for i, sy in enumerate(start_rows):
        goals = [goal_rows[i % len(goal_rows)]] if policy == "assigned" else goal_rows
        for gy in goals:
            for lane in (upper, lower):
                points = [(1, sy), (merge_x, sy), (merge_x, middle),
                          (split_x, middle), (split_x, lane),
                          (join_x, lane), (join_x, middle),
                          (exit_x, middle), (exit_x, gy), (GRID_W - 2, gy)]
                routes.append(MapRoute(expand_waypoints(points), rng.randint(1, 3)))
    return routes, policy


def generate_map(mode, seed):
    """Return a fully connected, reproducible map for the selected layout."""
    if mode not in (MODE_SINGLE, MODE_BRANCH, MODE_MULTI):
        raise ValueError("Unknown map mode")
    rng = random.Random(seed)
    routes, policy = (_single_routes(rng) if mode == MODE_SINGLE
                      else _branch_routes(rng, mode == MODE_MULTI))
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
