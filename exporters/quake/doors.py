from random import Random
from typing import NamedTuple

from base.grid import Grid
from exporters.quake.directions import Direction, neighbour_at


Key = tuple[int, int]

DOOR_DENSITY = 0.07
MIN_DOORS = 1

# Each link is seen one time only, from its west or north cell
DOOR_WALLS = (Direction.EAST, Direction.SOUTH)


class Door(NamedTuple):
    row: int
    column: int
    wall: Direction

    @property
    def cells(self) -> tuple[Key, Key]:
        if self.wall == Direction.EAST:
            return (self.row, self.column), (self.row, self.column + 1)

        return (self.row, self.column), (self.row + 1, self.column)


def place_doors(grid: Grid, start: Key, end: Key, rng: Random) -> tuple[Door, ...]:
    candidates = _candidate_doors(grid, start, end)
    count = min(len(candidates), max(MIN_DOORS, round(grid.size * DOOR_DENSITY)))

    return tuple(rng.sample(candidates, count))


def _candidate_doors(grid: Grid, start: Key, end: Key) -> list[Door]:
    doors = [
        Door(cell.row, cell.column, wall)
        for cell in grid.each_cell()
        for wall in DOOR_WALLS
        if cell.linked_to(neighbour_at(cell, wall))
    ]

    return [door for door in doors if start not in door.cells and end not in door.cells]
