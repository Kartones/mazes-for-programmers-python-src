from enum import Enum

from base.cell import Cell


HALF_TURN = 180
FULL_TURN = 360


class Direction(Enum):
    EAST = 0
    NORTH = 90
    WEST = 180
    SOUTH = 270

    @property
    def angle(self) -> int:
        return self.value

    @property
    def opposite(self) -> "Direction":
        return Direction((self.value + HALF_TURN) % FULL_TURN)


def neighbour_at(cell: Cell, direction: Direction) -> Cell | None:
    neighbours = {
        Direction.EAST: cell.east,
        Direction.NORTH: cell.north,
        Direction.WEST: cell.west,
        Direction.SOUTH: cell.south,
    }

    return neighbours[direction]


def linked_directions(cell: Cell) -> tuple[Direction, ...]:
    return tuple(direction for direction in Direction if cell.linked_to(neighbour_at(cell, direction)))
