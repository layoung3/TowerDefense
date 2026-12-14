"""CP01: prove original method bodies and definitions are retained."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "rogue_td_update_v1_5_9.py"
PACKAGE = ROOT / "rogue_td"


def parse(path):
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def fingerprint(node):
    return ast.dump(node, include_attributes=False)


class StructuralParityTests(unittest.TestCase):
    def test_every_original_game_method_is_preserved_exactly_once(self):
        original = next(n for n in parse(LEGACY).body
                        if isinstance(n, ast.ClassDef) and n.name == "RogueTD")
        expected = {n.name: fingerprint(n) for n in original.body
                    if isinstance(n, ast.FunctionDef)}
        actual = {}
        for path in sorted(PACKAGE.glob("*.py")):
            if path.stem == "models":
                continue
            for cls in parse(path).body:
                if isinstance(cls, ast.ClassDef):
                    for node in cls.body:
                        if isinstance(node, ast.FunctionDef):
                            self.assertNotIn(node.name, actual)
                            actual[node.name] = fingerprint(node)
        self.assertEqual(expected, actual)

    def test_constants_models_and_helpers_are_preserved(self):
        source = parse(LEGACY)
        for module, types, excluded in (
            ("config", (ast.Assign,), set()),
            ("models", (ast.ClassDef,), {"RogueTD"}),
            ("pathfinding", (ast.FunctionDef,), {"main"}),
        ):
            expected = [fingerprint(n) for n in source.body
                        if isinstance(n, types) and getattr(n, "name", None) not in excluded]
            actual = [fingerprint(n) for n in parse(PACKAGE / (module + ".py")).body
                      if isinstance(n, types)]
            self.assertEqual(expected, actual, module)
