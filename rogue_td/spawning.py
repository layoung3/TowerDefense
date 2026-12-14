"""Independent, deterministic entrance scheduling for a finite wave budget."""

from collections import Counter
from random import Random

from .models import SpawnLane, SpawnTicket


def plan_spawns(groups, entrances, seed, wave, start_at, gap_for_wave):
    """Allocate each planned enemy exactly once, with independent lane clocks.

    The aggregate expected pacing stays comparable to a single entrance:
    an entrance's normal gap scales by the entrance count. First arrivals
    use independent jitter, so arrivals can overlap without extra enemies.
    """
    rng = Random((seed << 32) ^ (wave * 0x9E3779B1))
    indices = [i for i, group in enumerate(groups) for _ in range(group.count)]
    rng.shuffle(indices)
    lanes = [SpawnLane(i, start_at + gap_for_wave(wave, rng))
             for i in range(entrances)]
    for index in indices:
        lane = rng.choice(lanes)
        lane.pending.append(SpawnTicket(index, gap_for_wave(wave, rng) * entrances))
    return lanes


def validate_schedule(lanes, groups, entrance_count):
    """The remaining ticket multiset must equal remaining wave group counts."""
    if sorted(lane.entrance for lane in lanes) != list(range(entrance_count)):
        raise ValueError("Invalid entrance schedule")
    counts = Counter()
    for lane in lanes:
        if not 0 <= lane.next_at < float("inf"):
            raise ValueError("Invalid spawn timer")
        for ticket in lane.pending:
            if (type(ticket.group_index) is not int or not 0 <= ticket.group_index < len(groups)
                    or not 0 < ticket.gap_after < float("inf")):
                raise ValueError("Invalid spawn ticket")
            counts[ticket.group_index] += 1
    if any(group.count != counts[i] or group.count < 0 for i, group in enumerate(groups)):
        raise ValueError("Spawn schedule does not match wave budget")
