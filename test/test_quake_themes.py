from collections import Counter
from random import Random

import pytest

from exporters.quake.themes import get_theme, LightFixture, pick_floor_texture, pick_wall_texture, Theme, THEMES


SEED = 4321
DRAWS = 3000


@pytest.mark.parametrize("theme", THEMES.values())
def test_first_wall_texture_is_picked_three_times_more_often_than_each_of_the_others(theme: Theme) -> None:
    rng = Random(SEED)

    counts = Counter(pick_wall_texture(theme, rng) for _ in range(DRAWS))
    total_weight = 3 + len(theme.walls) - 1

    assert set(counts) == set(theme.walls)
    assert counts[theme.walls[0]] / DRAWS == pytest.approx(3 / total_weight, abs=0.04)
    assert all(counts[texture] / DRAWS == pytest.approx(1 / total_weight, abs=0.03) for texture in theme.walls[1:])


@pytest.mark.parametrize("theme", THEMES.values())
def test_first_floor_texture_is_picked_six_times_more_often_than_each_of_the_others(theme: Theme) -> None:
    rng = Random(SEED)

    counts = Counter(pick_floor_texture(theme, rng) for _ in range(DRAWS))
    total_weight = 6 + len(theme.floors) - 1

    assert set(counts) == set(theme.floors)
    assert counts[theme.floors[0]] / DRAWS == pytest.approx(6 / total_weight, abs=0.04)
    assert all(counts[texture] / DRAWS == pytest.approx(1 / total_weight, abs=0.03) for texture in theme.floors[1:])


def test_themes_have_the_expected_wall_textures() -> None:
    assert get_theme("medieval").walls == ("city4_7", "city4_8", "city4_6", "city4_2", "city4_1", "wbrick1_5")
    assert get_theme("metal").walls == ("metal1_2", "metal1_1", "metal1_3", "metal1_7", "metal1_4", "metal2_2")
    assert get_theme("base").walls == ("tech01_1", "tech01_5", "tech01_6", "tech01_3", "tech01_7")


def test_themes_have_their_own_fixtures_and_door_sounds() -> None:
    assert get_theme("medieval").light_fixture == LightFixture.TORCH
    assert get_theme("metal").light_fixture == LightFixture.TORCH
    assert get_theme("base").light_fixture == LightFixture.LAMP_PANEL
    assert [get_theme(name).door_sounds for name in ("medieval", "metal", "base")] == [3, 4, 2]


def test_unknown_theme_is_rejected() -> None:
    with pytest.raises(ValueError):
        get_theme("hell")
