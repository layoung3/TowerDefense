"""Tower targeting rules and preferred enemy categories.

A priority filters candidates when possible; the targeting rule ranks that
subset. If no preferred enemy is in range, the tower uses all candidates.
"""

TARGET_MODES = (
    ("First", "Closest to its assigned goal"),
    ("Last", "Farthest from its assigned goal"),
    ("Closest", "Nearest to the tower"),
    ("Highest Health", "Most current HP"),
    ("Lowest Health", "Least current HP"),
    ("Highest Max Health", "Largest maximum HP"),
    ("Highest Armor", "Greatest armor value"),
    ("Highest Shield", "Largest remaining barrier"),
    ("Fastest", "Highest current movement speed"),
)

PRIORITIES = (
    ("None", "All enemies equally"),
    ("Boss", "Any boss"),
    ("Shield", "Shield enemies or active barriers"),
    ("Armored", "Any enemy with armor"),
    ("Fast", "Runner or swarm"),
    ("Swarm", "Swarm enemies"),
    ("Healer", "Enemy healers"),
    ("Commander", "Movement support"),
    ("Regenerator", "Self-healing enemies"),
    ("Skeleton", "Resurrecting enemies"),
)


def matches_priority(enemy, priority):
    if priority == "Boss":
        return enemy.boss
    if priority == "Shield":
        return enemy.etype == "shield" or enemy.barrier > 0
    if priority == "Armored":
        return enemy.armor > 0
    if priority == "Fast":
        return enemy.tag_fast
    if priority == "Swarm":
        return enemy.tag_swarm
    return enemy.etype == priority.lower()


def select_target(candidates, tower, effective_speed):
    preferred = [item for item in candidates if matches_priority(item[0], tower.prio)]
    pool = preferred or candidates
    mode = tower.target_mode
    # All ties prefer the enemy closest to its goal, then the stable enemy ID.
    def key(item):
        enemy, remaining = item
        if mode == "Last":
            value = -remaining
        elif mode == "Closest":
            value = (enemy.gx - tower.gx) ** 2 + (enemy.gy - tower.gy) ** 2
        elif mode in ("Strongest", "Highest Health"):
            value = -enemy.hp
        elif mode == "Lowest Health":
            value = enemy.hp
        elif mode == "Highest Max Health":
            value = -enemy.max_hp
        elif mode == "Highest Armor":
            value = -enemy.armor
        elif mode == "Highest Shield":
            value = -enemy.barrier
        elif mode == "Fastest":
            value = -effective_speed(enemy)
        else:
            value = remaining
        return value, remaining, enemy.id
    return min(pool, key=key)[0]
