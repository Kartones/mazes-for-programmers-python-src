from random import Random

import pytest

from exporters.quake.items import free_cells, place_health, place_weapons

from test.quake_grids import build_grid, build_spiral_grid, SPIRAL_EXIT, SPIRAL_START


SEED = 1357
AMMO_OF_WEAPON = {
    "weapon_supershotgun": "item_shells",
    "weapon_nailgun": "item_spikes",
    "weapon_supernailgun": "item_spikes",
    "weapon_grenadelauncher": "item_rockets",
    "weapon_rocketlauncher": "item_rockets",
    "weapon_lightning": "item_cells",
}
CANDIDATES = [(row, column) for row in range(20) for column in range(20)]


def test_free_cells_leave_out_start_exit_and_taken_cells() -> None:
    cells = free_cells(build_spiral_grid(), SPIRAL_START, SPIRAL_EXIT, taken={(2, 1), (0, 2)})

    assert sorted(cells) == [(0, 1), (1, 0), (1, 2), (2, 0), (2, 2)]


def test_free_cells_leave_out_cells_that_the_player_cannot_reach() -> None:
    grid = build_grid(2, 3, [((0, 0), (0, 1)), ((0, 1), (1, 1))])

    assert free_cells(grid, (1, 1), (0, 0), taken=()) == [(0, 1)]


@pytest.mark.parametrize("grid_size, expected_count", [(9, 1), (100, 10), (400, 40)])
def test_weapons_count_grows_with_map_size(grid_size: int, expected_count: int) -> None:
    weapons = place_weapons(CANDIDATES, grid_size, Random(SEED))
    cells = [(spot.row, spot.column) for spot in weapons]

    assert len(weapons) == expected_count
    assert len(set(cells)) == expected_count
    assert set(cells) <= set(CANDIDATES)


def test_every_weapon_comes_with_its_own_ammo() -> None:
    weapons = place_weapons(CANDIDATES, 400, Random(SEED))

    assert all(AMMO_OF_WEAPON[spot.weapon] == spot.ammo for spot in weapons)


@pytest.mark.parametrize("seed", range(10))
def test_weapon_kinds_do_not_repeat_until_all_kinds_are_used(seed: int) -> None:
    kinds = [spot.weapon for spot in place_weapons(CANDIDATES, 400, Random(seed))]

    assert set(kinds[:6]) == set(AMMO_OF_WEAPON)
    assert len(kinds) == 40
    assert kinds == (kinds[:6] * 7)[:40]


@pytest.mark.parametrize("grid_size, expected_count", [(9, 1), (400, 40)])
def test_guaranteed_cell_gets_the_first_weapon_and_counts_as_one_of_the_weapons(
    grid_size: int, expected_count: int
) -> None:
    for seed in range(10):
        weapons = place_weapons(CANDIDATES, grid_size, Random(seed), guaranteed=(5, 5))
        cells = [(spot.row, spot.column) for spot in weapons]

        assert cells[0] == (5, 5)
        assert len(weapons) == expected_count
        assert len(set(cells)) == expected_count
        assert len({spot.weapon for spot in weapons[:6]}) == min(6, expected_count)


def test_guaranteed_cell_gets_no_weapon_when_no_cell_is_free() -> None:
    assert place_weapons([], 400, Random(SEED), guaranteed=None) == ()
    only_cell = place_weapons([(5, 5)], 400, Random(SEED), guaranteed=(5, 5))

    assert place_weapons([], 400, Random(SEED), guaranteed=(5, 5)) == ()
    assert [(spot.row, spot.column) for spot in only_cell] == [(5, 5)]


def test_weapon_kinds_order_depends_on_the_seed() -> None:
    orders = {tuple(spot.weapon for spot in place_weapons(CANDIDATES, 400, Random(seed))) for seed in range(10)}

    assert len(orders) > 1


@pytest.mark.parametrize("candidates, expected_count", [([(0, 1), (3, 3)], 2), ([], 0)])
def test_weapons_count_is_capped_at_the_number_of_candidate_cells(
    candidates: list[tuple[int, int]], expected_count: int
) -> None:
    assert len(place_weapons(candidates, 900, Random(SEED))) == expected_count


@pytest.mark.parametrize("grid_size, expected_count", [(9, 1), (100, 5), (400, 20)])
def test_health_count_grows_with_map_size(grid_size: int, expected_count: int) -> None:
    health = place_health(CANDIDATES, grid_size, Random(SEED))

    assert len(health) == expected_count
    assert len(set(health)) == expected_count
    assert set(health) <= set(CANDIDATES)


@pytest.mark.parametrize("candidates, expected_count", [([(0, 1), (3, 3)], 2), ([], 0)])
def test_health_count_is_capped_at_the_number_of_candidate_cells(
    candidates: list[tuple[int, int]], expected_count: int
) -> None:
    assert len(place_health(candidates, 900, Random(SEED))) == expected_count


def test_same_seed_gives_the_same_items() -> None:
    assert place_weapons(CANDIDATES, 400, Random(SEED)) == place_weapons(CANDIDATES, 400, Random(SEED))
    assert place_health(CANDIDATES, 400, Random(SEED)) == place_health(CANDIDATES, 400, Random(SEED))
