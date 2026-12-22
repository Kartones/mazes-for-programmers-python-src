from typing import cast

import pytest

from algorithms.base_algorithm import Algorithm
from algorithms.recursive_backtracker import RecursiveBacktracker
from base.cell import Cell
from base.grid import Grid
from demos.demo_utils import ALGORITHMS


ROWS = 8
COLUMNS = 6


def assert_perfect_maze(grid: Grid) -> None:
    links_count = sum(len(cell.links) for cell in grid.each_cell()) // 2
    reachable_cells = cast(Cell, grid[0, 0]).distances.cells

    assert links_count == grid.size - 1
    assert len(reachable_cells) == grid.size


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_one_algorithm_instance_makes_a_perfect_maze_on_each_grid_it_runs_on(algorithm: type[Algorithm]) -> None:
    instance = algorithm()
    first_grid = Grid(ROWS, COLUMNS)
    second_grid = Grid(ROWS, COLUMNS)

    instance.on(first_grid)
    instance.on(second_grid)

    assert_perfect_maze(first_grid)
    assert_perfect_maze(second_grid)


def test_recursive_backtracker_starts_at_the_given_cell_of_the_grid() -> None:
    grid = Grid(ROWS, COLUMNS)
    starting_cell = cast(Cell, grid[3, 2])

    RecursiveBacktracker(starting_cell).on(grid)

    assert_perfect_maze(grid)


def test_recursive_backtracker_rejects_a_starting_cell_of_another_grid() -> None:
    grid = Grid(ROWS, COLUMNS)
    foreign_cell = cast(Cell, Grid(ROWS, COLUMNS)[3, 2])

    with pytest.raises(ValueError):
        RecursiveBacktracker(foreign_cell).on(grid)

    assert not any(cell.links for cell in grid.each_cell())
