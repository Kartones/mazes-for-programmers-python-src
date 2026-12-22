from random import Random
from typing import cast

import pytest

from base.cell import Cell
from exporters.quake.directions import Direction, neighbour_at
from exporters.quake.doors import Door, place_doors
import pathfinders.longest_path as LongestPath

from test.quake_grids import (
    build_grid, build_serpentine_grid, build_spiral_grid, CORRIDOR_LINKS, SPIRAL_EXIT, SPIRAL_START
)


SEED = 2468
SPIRAL_CANDIDATES = {
    Door(0, 1, Direction.EAST),
    Door(0, 2, Direction.SOUTH),
    Door(1, 2, Direction.SOUTH),
    Door(2, 1, Direction.EAST),
    Door(2, 0, Direction.EAST),
    Door(1, 0, Direction.SOUTH),
}


def test_only_link_away_from_start_and_exit_gets_the_door() -> None:
    grid = build_grid(2, 2, CORRIDOR_LINKS)
    start, end = LongestPath.calculate(grid)

    doors = place_doors(grid, start, end, Random(SEED))

    assert doors == (Door(0, 1, Direction.SOUTH),)
    assert doors[0].cells == ((0, 1), (1, 1))


def test_door_cells_of_an_east_door_are_the_cell_and_its_east_neighbour() -> None:
    assert Door(3, 4, Direction.EAST).cells == ((3, 4), (3, 5))


def test_small_map_gets_one_door_at_a_random_link_away_from_start_and_exit() -> None:
    grid = build_spiral_grid()

    doors = [place_doors(grid, SPIRAL_START, SPIRAL_EXIT, Random(seed)) for seed in range(40)]

    assert all(len(placed) == 1 for placed in doors)
    assert {placed[0] for placed in doors} == SPIRAL_CANDIDATES


def test_map_without_candidate_links_gets_no_door() -> None:
    grid = build_grid(2, 2, [((0, 0), (0, 1))])
    start, end = LongestPath.calculate(grid)

    assert place_doors(grid, start, end, Random(SEED)) == ()


@pytest.mark.parametrize("rows, columns, expected_count", [(10, 10, 7), (20, 15, 21), (30, 30, 63)])
def test_doors_count_grows_with_map_size(rows: int, columns: int, expected_count: int) -> None:
    grid = build_serpentine_grid(rows, columns)
    start, end = LongestPath.calculate(grid)

    doors = place_doors(grid, start, end, Random(SEED))

    assert len(doors) == expected_count
    assert len(set(doors)) == expected_count

    for door in doors:
        cell = cast(Cell, grid[door.row, door.column])
        assert door.wall in (Direction.EAST, Direction.SOUTH)
        assert cell.linked_to(neighbour_at(cell, door.wall))
        assert start not in door.cells
        assert end not in door.cells


def test_same_seed_gives_the_same_doors_and_another_seed_does_not() -> None:
    grid = build_serpentine_grid(10, 10)
    start, end = LongestPath.calculate(grid)

    assert place_doors(grid, start, end, Random(SEED)) == place_doors(grid, start, end, Random(SEED))
    assert place_doors(grid, start, end, Random(SEED)) != place_doors(grid, start, end, Random(SEED + 1))
