from collections import Counter
from random import Random
from typing import cast

import pytest

from base.cell import Cell
from exporters.quake.directions import neighbour_at
from exporters.quake.monsters import monsters_per_skill, place_monsters, SkillCounts, tier_counts

import pathfinders.longest_path as LongestPath

from test.quake_grids import (
    build_grid, build_serpentine_grid, build_spiral_grid, CORRIDOR_LINKS, SPIRAL_EXIT, SPIRAL_START
)


SEED = 1234
MIN_DISTANCE_TO_START = 3
ALL_SKILLS = 0
NOT_ON_EASY = 256
NOT_ON_EASY_AND_NORMAL = 768

EASY_POOL = {"monster_army", "monster_dog", "monster_knight", "monster_ogre"}
NORMAL_POOL = {
    "monster_army", "monster_dog", "monster_knight", "monster_ogre", "monster_enforcer", "monster_wizard",
    "monster_shambler",
}
HARD_POOL = {
    "monster_ogre", "monster_wizard", "monster_hell_knight", "monster_demon1", "monster_shalrath",
    "monster_shambler", "monster_enforcer",
}


@pytest.mark.parametrize("grid_size, candidates, expected", [
    (100, 98, (10, 6, 16)),
    (600, 590, (60, 36, 96)),
    (9, 5, (1, 1, 1)),
    (4, 2, (1, 0, 1)),
    (100, 20, (10, 6, 4)),
    (100, 12, (10, 2, 0)),
    (100, 7, (7, 0, 0)),
    (100, 0, (0, 0, 0)),
])
def test_tier_counts_grow_with_map_size_and_the_hard_tier_is_cut_first_when_cells_run_out(
    grid_size: int, candidates: int, expected: tuple[int, int, int]
) -> None:
    assert tier_counts(grid_size, candidates) == expected


@pytest.mark.parametrize("rows, columns, expected", [
    (10, 10, {ALL_SKILLS: 10, NOT_ON_EASY: 6, NOT_ON_EASY_AND_NORMAL: 16}),
    (20, 30, {ALL_SKILLS: 60, NOT_ON_EASY: 36, NOT_ON_EASY_AND_NORMAL: 96}),
])
def test_monsters_of_each_tier_carry_the_spawnflags_of_the_skills_without_them(
    rows: int, columns: int, expected: dict[int, int]
) -> None:
    grid = build_serpentine_grid(rows, columns)
    start, end = LongestPath.calculate(grid)

    monsters = place_monsters(grid, start, end, Random(SEED))

    assert Counter(monster.spawnflags for monster in monsters) == expected


def test_monsters_per_skill_are_nested_from_easy_to_hard() -> None:
    grid = build_serpentine_grid(30, 30)
    start, end = LongestPath.calculate(grid)

    monsters = place_monsters(grid, start, end, Random(SEED))

    assert monsters_per_skill(monsters) == SkillCounts(easy=90, normal=144, hard=288)


def test_small_map_gets_one_monster_of_each_tier() -> None:
    monsters = place_monsters(build_spiral_grid(), SPIRAL_START, SPIRAL_EXIT, Random(SEED))

    assert sorted(monster.spawnflags for monster in monsters) == [ALL_SKILLS, NOT_ON_EASY, NOT_ON_EASY_AND_NORMAL]


def test_map_without_candidate_cells_gets_no_monster() -> None:
    grid = build_grid(2, 2, CORRIDOR_LINKS)
    start, end = LongestPath.calculate(grid)

    assert place_monsters(grid, start, end, Random(SEED)) == ()


@pytest.mark.parametrize("seed", range(20))
def test_monsters_stay_away_from_start_and_exit_cells(seed: int) -> None:
    monsters = place_monsters(build_spiral_grid(), SPIRAL_START, SPIRAL_EXIT, Random(seed))

    assert {(monster.row, monster.column) for monster in monsters} <= {(2, 1), (2, 2), (1, 2), (0, 2), (0, 1)}


@pytest.mark.parametrize("seed", range(10))
def test_monsters_do_not_use_taken_cells_and_the_last_tiers_are_cut_when_cells_run_out(seed: int) -> None:
    taken = {(2, 1), (2, 2), (1, 2)}

    monsters = place_monsters(build_spiral_grid(), SPIRAL_START, SPIRAL_EXIT, Random(seed), taken)

    assert {(monster.row, monster.column) for monster in monsters} == {(0, 2), (0, 1)}
    assert [monster.spawnflags for monster in monsters] == [ALL_SKILLS, NOT_ON_EASY]


def test_placement_rules_hold_on_a_big_map() -> None:
    grid = build_serpentine_grid(30, 30)
    start, end = LongestPath.calculate(grid)
    distances = cast(Cell, grid[start]).distances

    monsters = place_monsters(grid, start, end, Random(SEED))
    positions = [(monster.row, monster.column) for monster in monsters]

    assert len(set(positions)) == len(positions)
    assert end not in positions
    assert all(cast(int, distances[cast(Cell, grid[position])]) >= MIN_DISTANCE_TO_START for position in positions)

    for monster in monsters:
        cell = cast(Cell, grid[monster.row, monster.column])
        assert cell.linked_to(neighbour_at(cell, monster.facing))


@pytest.mark.parametrize("spawnflags, pool", [
    (ALL_SKILLS, EASY_POOL),
    (NOT_ON_EASY, NORMAL_POOL),
    (NOT_ON_EASY_AND_NORMAL, HARD_POOL),
])
def test_every_kind_of_the_tier_pool_and_no_other_appears_on_a_big_map(spawnflags: int, pool: set[str]) -> None:
    grid = build_serpentine_grid(30, 30)
    start, end = LongestPath.calculate(grid)

    monsters = place_monsters(grid, start, end, Random(SEED))

    assert {monster.classname for monster in monsters if monster.spawnflags == spawnflags} == pool


def test_same_seed_gives_the_same_monsters_and_another_seed_does_not() -> None:
    grid = build_serpentine_grid(10, 10)
    start, end = LongestPath.calculate(grid)

    first = place_monsters(grid, start, end, Random(SEED))
    second = place_monsters(grid, start, end, Random(SEED))
    other = place_monsters(grid, start, end, Random(SEED + 1))

    assert first == second
    assert first != other
