"""Legacy run saves and local leaderboards."""

import json
import os
import time
from dataclasses import (
    asdict,
)
from .config import (
    VERSION,
    SAVE_PATH,
    LEADERBOARD_PATH,
)
from .models import (
    RunState,
)


class PersistenceMixin:
    """Legacy run saves and local leaderboards."""

    def save_run(self):
        if not self.run:
            return
        json.dump({"version": VERSION, "run": asdict(self.run)}, open(SAVE_PATH, "w"))

    def load_save_if_exists(self):
        if os.path.exists(SAVE_PATH):
            try:
                data = json.load(open(SAVE_PATH, "r"))
                if data.get("version") != VERSION:
                    self.run = None
                else:
                    self.run = RunState(**data["run"])
            except Exception:
                self.run = None

    def clear_save(self):
        if os.path.exists(SAVE_PATH):
            try:
                os.remove(SAVE_PATH)
            except:
                pass

    def add_leader(self, mode, name, score):
        board = {}
        if os.path.exists(LEADERBOARD_PATH):
            try:
                board = json.load(open(LEADERBOARD_PATH, "r"))
            except:
                board = {}
        board.setdefault(mode, []).append(
            {"name": name, "score": score, "ts": int(time.time())}
        )
        board[mode] = sorted(board[mode], key=lambda e: e["score"], reverse=True)[:20]
        json.dump(board, open(LEADERBOARD_PATH, "w"))

    def get_board(self, mode):
        if os.path.exists(LEADERBOARD_PATH):
            try:
                return json.load(open(LEADERBOARD_PATH, "r")).get(mode, [])
            except:
                return []
        return []
