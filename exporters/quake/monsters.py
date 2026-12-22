from collections.abc import Collection
from enum import IntFlag
from random import Random
from typing import NamedTuple

from base.cell import Cell
from base.grid import Grid
from exporters.quake.directions import Direction, linked_directions


Key = tuple[int, int]

MIN_DISTANCE_TO_START = 3


class SkillFlag(IntFlag):
    """
    Quake spawnflags that leave an entity out of a skill. Hard and nightmare share one flag
    """
    ALL_SKILLS = 0
    NOT_ON_EASY = 256
    NOT_ON_NORMAL = 512
    NOT_ON_HARD = 1024


class MonsterTier(NamedTuple):
    density: float
    min_count: int
    spawnflags: SkillFlag
    weights: tuple[tuple[str, int], ...]


class Monster(NamedTuple):
    classname: str
    row: int
    column: int
    facing: Direction
    spawnflags: int


class SkillCounts(NamedTuple):
    easy: int = 0
    normal: int = 0
    hard: int = 0


# A monster of a tier is also present on the skills above it. When the cells run out, the last tiers are cut first
MONSTER_TIERS: tuple[MonsterTier, ...] = (
    MonsterTier(density=0.10, min_count=1, spawnflags=SkillFlag.ALL_SKILLS, weights=(
        ("monster_army", 4),
        ("monster_dog", 3),
        ("monster_knight", 3),
        ("monster_ogre", 2),
    )),
    MonsterTier(density=0.06, min_count=0, spawnflags=SkillFlag.NOT_ON_EASY, weights=(
        ("monster_army", 3),
        ("monster_dog", 2),
        ("monster_knight", 3),
        ("monster_ogre", 2),
        ("monster_enforcer", 2),
        ("monster_wizard", 1),
        ("monster_shambler", 1),
    )),
    MonsterTier(density=0.16, min_count=0, spawnflags=SkillFlag.NOT_ON_EASY | SkillFlag.NOT_ON_NORMAL, weights=(
        ("monster_ogre", 3),
        ("monster_wizard", 2),
        ("monster_hell_knight", 3),
        ("monster_demon1", 3),
        ("monster_shalrath", 2),
        ("monster_shambler", 2),
        ("monster_enforcer", 1),
    )),
)


def tier_counts(grid_size: int, candidates_count: int) -> tuple[int, ...]:
    counts = []
    remaining = candidates_count

    for tier in MONSTER_TIERS:
        count = min(remaining, max(tier.min_count, round(grid_size * tier.density)))
        counts.append(count)
        remaining -= count

    return tuple(counts)


def place_monsters(
    grid: Grid, start: Key, end: Key, rng: Random, taken: Collection[Key] = ()
) -> tuple[Monster, ...]:
    candidates = [cell for cell in _candidate_cells(grid, start, end) if (cell.row, cell.column) not in taken]
    counts = tier_counts(grid.size, len(candidates))
    cells = rng.sample(candidates, sum(counts))
    tiers = [tier for tier, count in zip(MONSTER_TIERS, counts) for _ in range(count)]

    return tuple(_spawn_monster(cell, tier, rng) for cell, tier in zip(cells, tiers))


def monsters_per_skill(monsters: tuple[Monster, ...]) -> SkillCounts:
    return SkillCounts(
        easy=_count_without(monsters, SkillFlag.NOT_ON_EASY),
        normal=_count_without(monsters, SkillFlag.NOT_ON_NORMAL),
        hard=_count_without(monsters, SkillFlag.NOT_ON_HARD),
    )


def _count_without(monsters: tuple[Monster, ...], flag: SkillFlag) -> int:
    return sum(1 for monster in monsters if not monster.spawnflags & flag)


def _candidate_cells(grid: Grid, start: Key, end: Key) -> list[Cell]:
    start_cell = grid[start]
    if start_cell is None:
        raise ValueError("Start cell not found at row {} column {}".format(*start))

    distances = start_cell.distances

    return [
        cell for cell in grid.each_cell()
        if (cell.row, cell.column) != end and _is_far_enough(distances[cell])
    ]


def _is_far_enough(distance: int | None) -> bool:
    return distance is not None and distance >= MIN_DISTANCE_TO_START


def _spawn_monster(cell: Cell, tier: MonsterTier, rng: Random) -> Monster:
    classnames = [classname for classname, _ in tier.weights]
    weights = [weight for _, weight in tier.weights]
    classname = rng.choices(classnames, weights)[0]
    facing = rng.choice(linked_directions(cell))

    return Monster(classname, cell.row, cell.column, facing, int(tier.spawnflags))
