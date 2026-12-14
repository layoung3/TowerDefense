"""Meaningful route-network invariants and repeatable map generation."""

import unittest

from rogue_td.config import ALL_MODES, MODE_SINGLE, MODE_MULTI, MODE_BRANCH
from rogue_td.maps import generate_map
from rogue_td.routing import MapRoute, choose_route, validate_routes


class RouteTests(unittest.TestCase):
    def test_generated_networks_are_valid_and_reproducible(self):
        policies = set()
        exit_counts = set()
        branch_exit_counts = set()
        independent = False
        merging = False
        crossing = False
        for mode in ALL_MODES:
            for seed in range(64):
                layout = generate_map(mode, seed)
                self.assertEqual(layout, generate_map(mode, seed))
                validate_routes(layout.grid, layout.starts, layout.exits,
                                layout.routes, layout.policy)
                self.assertTrue(any(2 in row for row in layout.grid))
                if mode == MODE_SINGLE:
                    self.assertEqual((len(layout.starts), len(layout.exits), len(layout.routes)), (1, 1, 1))
                elif mode == MODE_BRANCH:
                    self.assertEqual((len(layout.starts), len(layout.routes)), (1, 2))
                    branch_exit_counts.add(len(layout.exits))
                    self.assertNotEqual(layout.routes[0].points, layout.routes[1].points)
                else:
                    self.assertGreaterEqual(len(layout.starts), 2)
                    policies.add(layout.policy)
                    exit_counts.add(len(layout.exits))
                    if len(layout.routes) == len(layout.starts):
                        sets = [set(route.points) for route in layout.routes]
                        independent |= all(not a.intersection(b) for i, a in enumerate(sets)
                                           for b in sets[i+1:])
                        merging |= len(layout.exits) == 1
                        if len(sets) == 2 and len(sets[0] & sets[1]) == 1:
                            crossing = True
        self.assertEqual(policies, {"assigned", "weighted"})
        self.assertEqual(exit_counts, {1, 2, 3})
        self.assertEqual(branch_exit_counts, {1, 2})
        self.assertTrue(independent and merging and crossing)

    def test_weighted_selection_and_assigned_goals(self):
        layout = generate_map(MODE_BRANCH, 42)
        start = layout.starts[0]
        choices = [choose_route(layout.routes, start, layout.seed, i) for i in range(1, 101)]
        self.assertEqual(set(choices), {0, 1})
        self.assertEqual(choices, [choose_route(layout.routes, start, layout.seed, i)
                                   for i in range(1, 101)])
        assigned = next(m for seed in range(64)
                        if (m := generate_map(MODE_MULTI, seed)).policy == "assigned"
                        and len(m.exits) == 2)
        for start in assigned.starts:
            goals = {assigned.routes[choose_route(assigned.routes, start, assigned.seed, i)].points[-1]
                     for i in range(1, 50)}
            self.assertEqual(len(goals), 1)

    def test_invalid_route_is_rejected(self):
        layout = generate_map(MODE_BRANCH, 42)
        route = layout.routes[0]
        invalid = MapRoute((route.points[0], route.points[-1]))
        with self.assertRaises(ValueError):
            validate_routes(layout.grid, layout.starts, layout.exits,
                            [invalid, layout.routes[1]], layout.policy)

    def test_crossing_routes_do_not_switch_lanes(self):
        layout = next(m for seed in range(100)
                      if len((m := generate_map(MODE_MULTI, seed)).routes) == 2
                      and len(set(m.routes[0].points) & set(m.routes[1].points)) == 1)
        crossing = next(iter(set(layout.routes[0].points) & set(layout.routes[1].points)))
        directions = []
        for route in layout.routes:
            i = route.points.index(crossing)
            before, after = route.points[i-1], route.points[i+1]
            directions.append((after[0]-before[0], after[1]-before[1]))
        self.assertEqual(directions[0][0] * directions[1][0] +
                         directions[0][1] * directions[1][1], 0)
