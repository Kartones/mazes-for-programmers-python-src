import random
from collections.abc import Iterator
from random import Random
from typing import cast

import pytest

from algorithms.base_algorithm import Algorithm
from base.cell import Cell
from base.colored_grid import ColoredGrid
from demos.demo_utils import ALGORITHMS
from exporters.quake.directions import Direction, neighbour_at
from exporters.quake.lights import LIGHT_REACH, lit_cells, place_lights
import pathfinders.longest_path as LongestPath

from test.quake_grids import build_grid, build_spiral_grid, CORRIDOR_LINKS, SPIRAL_START


Key = tuple[int, int]

MAZE_SEED = 777
STRAIGHT_LINKS = tuple(((0, column), (0, column + 1)) for column in range(8))
ZIGZAG_LINKS = (
    ((0, 0), (0, 1)),
    ((0, 1), (1, 1)),
    ((1, 1), (1, 2)),
    ((1, 2), (2, 2)),
    ((2, 2), (2, 3)),
    ((2, 3), (3, 3)),
)
SEEDS = range(30)
PLUS_LINKS = (((1, 1), (0, 1)), ((1, 1), (2, 1)), ((1, 1), (1, 0)), ((1, 1), (1, 2)))
T_LINKS = (((1, 1), (0, 1)), ((1, 1), (2, 1)), ((1, 1), (1, 0)))


@pytest.fixture
def seeded_mazes() -> Iterator[None]:
    state = random.getstate()
    random.seed(MAZE_SEED)
    yield
    random.setstate(state)


def is_covered(grid: ColoredGrid, key: Key, lit: set[Key]) -> bool:
    """
    Lit, or a lit cell 1 link away
    """
    linked_keys = {(linked.row, linked.column) for linked in cast(Cell, grid[key]).links}

    return key in lit or bool(linked_keys & lit)


def test_light_reaches_one_link() -> None:
    assert LIGHT_REACH == 1


def test_straight_corridor_has_a_light_every_two_cells() -> None:
    grid = build_grid(2, 9, STRAIGHT_LINKS)

    lit = lit_cells(grid, (0, 0), forced=())

    assert lit == ((0, 0), (0, 2), (0, 4), (0, 6), (0, 8))


def test_zigzag_corridor_has_a_light_every_two_cells() -> None:
    grid = build_grid(4, 4, ZIGZAG_LINKS)

    lit = lit_cells(grid, (0, 0), forced=())

    assert lit == ((0, 0), (1, 1), (2, 2), (3, 3))


def test_cells_are_lit_in_breadth_first_order_when_no_linked_neighbour_is_lit() -> None:
    lit = lit_cells(build_spiral_grid(), SPIRAL_START, forced=())

    assert set(lit) == {(1, 1), (2, 0), (2, 2), (0, 2), (0, 0)}
    assert len(lit) == 5


def test_forced_cells_are_lit_and_cover_their_linked_neighbours() -> None:
    lit = lit_cells(build_spiral_grid(), SPIRAL_START, forced=[(2, 2), (2, 1)])

    assert set(lit) == {(2, 2), (2, 1), (1, 1), (0, 2), (0, 0)}
    assert len(lit) == 5


@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("rows, columns", [(5, 5), (12, 9), (20, 20)])
def test_every_cell_of_a_random_maze_is_covered_by_a_light(
    seeded_mazes: None, algorithm: type[Algorithm], rows: int, columns: int
) -> None:
    grid = ColoredGrid(rows, columns)
    algorithm().on(grid)
    start, _ = LongestPath.calculate(grid)
    forced = [(1, 1), (1, 2), (rows - 1, columns - 2)]

    lit = set(lit_cells(grid, start, forced))
    keys = [(cell.row, cell.column) for cell in grid.each_cell()]
    free_lit = lit - set(forced)

    assert set(forced) <= lit
    assert all(is_covered(grid, key, lit) for key in keys)
    assert not any(is_covered(grid, key, lit - {key}) for key in free_lit)


def test_same_cell_is_not_lit_twice() -> None:
    lit = lit_cells(build_spiral_grid(), SPIRAL_START, forced=[(1, 1), (1, 1), (0, 0)])

    assert len(lit) == len(set(lit))


@pytest.mark.parametrize("seed", SEEDS)
def test_light_goes_on_a_wall_without_link(seed: int) -> None:
    grid = build_spiral_grid()

    spots = place_lights(grid, SPIRAL_START, forced=(), taken_walls={}, rng=Random(seed))

    assert {(spot.row, spot.column) for spot in spots} == {(1, 1), (2, 0), (2, 2), (0, 2), (0, 0)}
    for spot in spots:
        cell = cast(Cell, grid[spot.row, spot.column])
        assert spot.wall is not None
        assert not cell.linked_to(neighbour_at(cell, spot.wall))


def test_light_wall_is_random_among_the_free_walls_and_never_a_taken_wall() -> None:
    grid = build_grid(2, 2, CORRIDOR_LINKS)
    start = (1, 0)

    walls = {
        spot.wall
        for seed in SEEDS
        for spot in place_lights(grid, start, forced=(), taken_walls={start: Direction.WEST}, rng=Random(seed))
        if (spot.row, spot.column) == start
    }

    assert walls == {Direction.NORTH, Direction.SOUTH}


def test_lit_cell_with_four_links_has_no_wall_for_its_light() -> None:
    grid = build_grid(3, 3, PLUS_LINKS)

    spots = place_lights(grid, (1, 1), forced=(), taken_walls={}, rng=Random(1))

    assert [(spot.row, spot.column, spot.wall) for spot in spots] == [(1, 1, None)]


def test_lit_cell_whose_only_free_wall_is_taken_has_no_wall_for_its_light() -> None:
    grid = build_grid(3, 3, T_LINKS)

    spots = place_lights(grid, (1, 1), forced=(), taken_walls={(1, 1): Direction.EAST}, rng=Random(1))

    assert [(spot.row, spot.column, spot.wall) for spot in spots] == [(1, 1, None)]


def test_same_seed_gives_the_same_lights() -> None:
    grid = build_spiral_grid()

    first = place_lights(grid, SPIRAL_START, forced=[(2, 1)], taken_walls={}, rng=Random(5))
    second = place_lights(grid, SPIRAL_START, forced=[(2, 1)], taken_walls={}, rng=Random(5))

    assert first == second
