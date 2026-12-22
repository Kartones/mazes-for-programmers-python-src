from collections.abc import Collection, Iterable, Mapping
from random import Random
from typing import NamedTuple

from base.cell import Cell
from base.grid import Grid
from exporters.quake.directions import Direction, linked_directions, neighbour_at


Key = tuple[int, int]

# A lit cell gives light to the cells at this number of links, or fewer.
# Light does not go around a corner: the longer reach is only for links that all go in the same direction
LIGHT_REACH_AROUND_CORNER = 1
LIGHT_REACH_STRAIGHT = 2


class LightSpot(NamedTuple):
    row: int
    column: int
    wall: Direction | None


def lit_cells(grid: Grid, start: Key, forced: Iterable[Key]) -> tuple[Key, ...]:
    """
    Forced cells, plus every cell that no lit cell covers when a breadth-first walk from the start comes to it
    """
    lit = dict.fromkeys(forced)

    for cell in _breadth_first_cells(_cell_at(grid, start)):
        if is_covered(cell, lit):
            continue

        lit[_key_of(cell)] = None

    return tuple(lit)


def is_covered(cell: Cell, lit: Collection[Key]) -> bool:
    return any(key in lit for key in _keys_within(cell, LIGHT_REACH_AROUND_CORNER) | _keys_in_straight_lines(cell))


def place_lights(
    grid: Grid, start: Key, forced: Iterable[Key], taken_walls: Mapping[Key, Direction], rng: Random
) -> tuple[LightSpot, ...]:
    return tuple(
        LightSpot(*key, _pick_wall(_cell_at(grid, key), taken_walls.get(key), rng))
        for key in lit_cells(grid, start, forced)
    )


def _pick_wall(cell: Cell, taken_wall: Direction | None, rng: Random) -> Direction | None:
    used_walls = {*linked_directions(cell), taken_wall}
    free_walls = [direction for direction in Direction if direction not in used_walls]

    if not free_walls:
        return None

    return rng.choice(free_walls)


def _keys_within(cell: Cell, steps: int) -> set[Key]:
    keys = {_key_of(cell)}
    frontier = [cell]

    for _ in range(steps):
        frontier = [linked for near in frontier for linked in near.links if _key_of(linked) not in keys]
        keys.update(_key_of(linked) for linked in frontier)

    return keys


def _keys_in_straight_lines(cell: Cell) -> set[Key]:
    return {key for direction in Direction for key in _keys_in_straight_line(cell, direction)}


def _keys_in_straight_line(cell: Cell, direction: Direction) -> list[Key]:
    keys = []
    current = cell

    for _ in range(LIGHT_REACH_STRAIGHT):
        linked = neighbour_at(current, direction)
        if linked is None or not current.linked_to(linked):
            break

        keys.append(_key_of(linked))
        current = linked

    return keys


def _breadth_first_cells(start: Cell) -> list[Cell]:
    visited = {_key_of(start)}
    ordered = [start]

    for cell in ordered:
        for neighbour in cell.links:
            if _key_of(neighbour) in visited:
                continue

            visited.add(_key_of(neighbour))
            ordered.append(neighbour)

    return ordered


def _cell_at(grid: Grid, key: Key) -> Cell:
    cell = grid[key]
    if cell is None:
        raise ValueError("Cell not found at row {} column {}".format(*key))

    return cell


def _key_of(cell: Cell) -> Key:
    return cell.row, cell.column
