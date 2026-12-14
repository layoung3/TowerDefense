"""Shared compact tower-menu geometry for drawing and mouse input."""

import pygame
from .config import SCREEN_W, SCREEN_H
from .targeting import TARGET_MODES, PRIORITIES


def menu_options(run):
    if run.ui_mode == "upgrade":
        return [(option[0].split("] ", 1)[-1], "") for option in run.ui_data["options"]]
    if run.ui_mode == "targeting":
        return TARGET_MODES
    if run.ui_mode == "priority":
        return PRIORITIES
    return ()


def menu_layout(run):
    count = len(menu_options(run))
    columns = 1 if run.ui_mode == "upgrade" else 2
    rows = (count + columns - 1) // columns
    width = 440 if columns == 1 else 680
    height = 102 + rows * 48
    panel = pygame.Rect((SCREEN_W - width) // 2, (SCREEN_H - height) // 2,
                        width, height)
    option_width = (width - 36 - (columns - 1) * 8) // columns
    options = [pygame.Rect(panel.x + 18 + (i % columns) * (option_width + 8),
                           panel.y + 58 + (i // columns) * 48,
                           option_width, 42)
               for i in range(count)]
    return panel, options, columns
