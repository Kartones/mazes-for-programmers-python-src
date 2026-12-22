from collections.abc import Collection, Sequence
from random import Random
from typing import NamedTuple

from base.grid import Grid


Key = tuple[int, int]

WEAPON_DENSITY = 0.1
HEALTH_DENSITY = 0.05
MIN_ITEMS = 1

WEAPON_AMMO: dict[str, str] = {
    "weapon_supershotgun": "item_shells",
    "weapon_nailgun": "item_spikes",
    "weapon_supernailgun": "item_spikes",
    "weapon_grenadelauncher": "item_rockets",
    "weapon_rocketlauncher": "item_rockets",
    "weapon_lightning": "item_cells",
}


class WeaponSpot(NamedTuple):
    row: int
    column: int
    weapon: str
    ammo: str


def free_cells(grid: Grid, start: Key, end: Key, taken: Collection[Key]) -> list[Key]:
    start_cell = grid[start]
    if start_cell is None:
        raise ValueError("Start cell not found at row {} column {}".format(*start))

    distances = start_cell.distances
    reachable = [(cell.row, cell.column) for cell in grid.each_cell() if distances[cell] is not None]

    return [key for key in reachable if key not in (start, end) and key not in taken]


def place_weapons(
    candidates: Sequence[Key], grid_size: int, rng: Random, guaranteed: Key | None = None
) -> tuple[WeaponSpot, ...]:
    """
    The guaranteed cell, when it is a candidate, gets the first weapon. It counts as one of the weapons of the map
    """
    kinds = rng.sample(list(WEAPON_AMMO), len(WEAPON_AMMO))
    count = _items_count(candidates, grid_size, WEAPON_DENSITY)
    first_cells = [key for key in candidates if key == guaranteed][:count]
    other_cells = [key for key in candidates if key != guaranteed]
    cells = first_cells + rng.sample(other_cells, count - len(first_cells))

    return tuple(
        WeaponSpot(row, column, kinds[index % len(kinds)], WEAPON_AMMO[kinds[index % len(kinds)]])
        for index, (row, column) in enumerate(cells)
    )


def place_health(candidates: Sequence[Key], grid_size: int, rng: Random) -> tuple[Key, ...]:
    return tuple(rng.sample(candidates, _items_count(candidates, grid_size, HEALTH_DENSITY)))


def _items_count(candidates: Sequence[Key], grid_size: int, density: float) -> int:
    return min(len(candidates), max(MIN_ITEMS, round(grid_size * density)))
