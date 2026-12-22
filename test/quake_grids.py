from collections.abc import Iterable
from typing import cast

from base.cell import Cell
from base.colored_grid import ColoredGrid


Key = tuple[int, int]
Link = tuple[Key, Key]

# 3x3 spiral, a single corridor from the northwest corner to the center:
# +---+---+---+
# | E         |
# +---+---+   +
# |     S |   |
# +   +---+   +
# |           |
# +---+---+---+
# LongestPath gives start (S) = (1, 1), linked to the west, and exit (E) = (0, 0), linked to the east
SPIRAL_LINKS: tuple[Link, ...] = (
    ((0, 0), (0, 1)),
    ((0, 1), (0, 2)),
    ((0, 2), (1, 2)),
    ((1, 2), (2, 2)),
    ((2, 2), (2, 1)),
    ((2, 1), (2, 0)),
    ((2, 0), (1, 0)),
    ((1, 0), (1, 1)),
)
SPIRAL_START: Key = (1, 1)
SPIRAL_EXIT: Key = (0, 0)

# 2x2 corridor: (0, 0) -> (0, 1) -> (1, 1) -> (1, 0)
CORRIDOR_LINKS: tuple[Link, ...] = (
    ((0, 0), (0, 1)),
    ((0, 1), (1, 1)),
    ((1, 1), (1, 0)),
)


def build_grid(rows: int, columns: int, links: Iterable[Link]) -> ColoredGrid:
    grid = ColoredGrid(rows, columns)

    for first, second in links:
        cast(Cell, grid[first]).link(cast(Cell, grid[second]))

    return grid


def build_spiral_grid() -> ColoredGrid:
    return build_grid(3, 3, SPIRAL_LINKS)


def build_serpentine_grid(rows: int, columns: int) -> ColoredGrid:
    """
    A single corridor that runs along every row, and goes down at alternating ends
    """
    row_links = [((row, column), (row, column + 1)) for row in range(rows) for column in range(columns - 1)]
    turn_links = [
        ((row, _turn_column(row, columns)), (row + 1, _turn_column(row, columns))) for row in range(rows - 1)
    ]

    return build_grid(rows, columns, row_links + turn_links)


def _turn_column(row: int, columns: int) -> int:
    return columns - 1 if row % 2 == 0 else 0
