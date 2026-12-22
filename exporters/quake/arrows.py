from collections.abc import Collection, Mapping
from random import Random
from typing import NamedTuple

from base.cell import Cell
from base.grid import Grid
from exporters.quake.directions import Direction, linked_directions, neighbour_at


Key = tuple[int, int]

ARROW_DENSITY = 0.08
MIN_ARROWS = 1
JUNCTION_LINKS = 3


class ArrowSign(NamedTuple):
    row: int
    column: int
    wall: Direction
    pointing: Direction


def exit_directions(grid: Grid, end: Key) -> dict[Key, Direction]:
    """
    For every cell that can reach the exit, but the exit itself: the direction of its next step to the exit
    """
    end_cell = grid[end]
    if end_cell is None:
        raise ValueError("Exit cell not found at row {} column {}".format(*end))

    distances = end_cell.distances
    steps = {(cell.row, cell.column): distance for cell in distances.cells if (distance := distances[cell])}

    return {key: _direction_to_exit(grid, key, steps) for key in steps}


def place_arrows(
    grid: Grid, end: Key, used_walls: Mapping[Key, Collection[Direction]], rng: Random
) -> tuple[ArrowSign, ...]:
    """
    Junctions get their arrows before the other cells
    """
    directions = exit_directions(grid, end)
    free_walls = {
        key: _free_walls(grid, key, pointing, used_walls.get(key, ())) for key, pointing in directions.items()
    }
    candidates = [key for key, walls in free_walls.items() if walls]
    count = min(len(candidates), max(MIN_ARROWS, round(grid.size * ARROW_DENSITY)))

    junctions = [key for key in candidates if _is_junction(grid, key)]
    others = [key for key in candidates if not _is_junction(grid, key)]
    ordered = rng.sample(junctions, len(junctions)) + rng.sample(others, len(others))

    return tuple(ArrowSign(*key, rng.choice(free_walls[key]), directions[key]) for key in ordered[:count])


def _direction_to_exit(grid: Grid, key: Key, steps: Mapping[Key, int]) -> Direction:
    cell = _cell_at(grid, key)

    for direction in linked_directions(cell):
        linked = neighbour_at(cell, direction)
        if linked is not None and steps.get((linked.row, linked.column), 0) == steps[key] - 1:
            return direction

    raise ValueError("Cell at row {} column {} has no step to the exit".format(*key))


def _free_walls(grid: Grid, key: Key, pointing: Direction, used_walls: Collection[Direction]) -> list[Direction]:
    """
    Walls of the cell that are parallel to the direction of the arrow, and that hold nothing else
    """
    taken = {pointing, pointing.opposite, *linked_directions(_cell_at(grid, key)), *used_walls}

    return [wall for wall in Direction if wall not in taken]


def _is_junction(grid: Grid, key: Key) -> bool:
    return len(_cell_at(grid, key).links) >= JUNCTION_LINKS


def _cell_at(grid: Grid, key: Key) -> Cell:
    cell = grid[key]
    if cell is None:
        raise ValueError("Cell not found at row {} column {}".format(*key))

    return cell
