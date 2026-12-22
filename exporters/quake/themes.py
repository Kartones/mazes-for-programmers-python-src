from enum import Enum
from random import Random
from typing import NamedTuple


PRIMARY_WALL_WEIGHT = 3
PRIMARY_FLOOR_WEIGHT = 6
SECONDARY_TEXTURE_WEIGHT = 1


class LightFixture(Enum):
    TORCH = "torch"
    LAMP_PANEL = "lamp_panel"


class Theme(NamedTuple):
    worldtype: int
    walls: tuple[str, ...]
    floors: tuple[str, ...]
    ceiling: str
    door: str
    door_width: int
    door_height: int
    door_sounds: int
    arrow: str
    light_fixture: LightFixture


THEMES: dict[str, Theme] = {
    "medieval": Theme(
        worldtype=0,
        walls=("city4_7", "city4_8", "city4_6", "city4_2", "city4_1", "wbrick1_5"),
        floors=("afloor1_4", "afloor1_8", "afloor1_3"),
        ceiling="ceiling5",
        door="door03_2", door_width=128, door_height=192, door_sounds=3, arrow="arrow_m",
        light_fixture=LightFixture.TORCH,
    ),
    "metal": Theme(
        worldtype=1,
        walls=("metal1_2", "metal1_1", "metal1_3", "metal1_7", "metal1_4", "metal2_2"),
        floors=("mmetal1_2", "mmetal1_1"),
        ceiling="metal4_4",
        door="adoor02_2", door_width=128, door_height=192, door_sounds=4, arrow="rune_a",
        light_fixture=LightFixture.TORCH,
    ),
    "base": Theme(
        worldtype=2,
        walls=("tech01_1", "tech01_5", "tech01_6", "tech01_3", "tech01_7"),
        floors=("sfloor4_1", "sfloor4_2", "sfloor4_6"),
        ceiling="ecop1_4",
        door="edoor01_1", door_width=128, door_height=128, door_sounds=2, arrow="rune_a",
        light_fixture=LightFixture.LAMP_PANEL,
    ),
}


def get_theme(name: str) -> Theme:
    if name not in THEMES:
        raise ValueError("Invalid theme. Valid themes: {}".format("|".join(THEMES)))

    return THEMES[name]


def pick_theme_name(rng: Random) -> str:
    return rng.choice(list(THEMES))


def pick_wall_texture(theme: Theme, rng: Random) -> str:
    return _pick_texture(theme.walls, PRIMARY_WALL_WEIGHT, rng)


def pick_floor_texture(theme: Theme, rng: Random) -> str:
    return _pick_texture(theme.floors, PRIMARY_FLOOR_WEIGHT, rng)


def _pick_texture(textures: tuple[str, ...], primary_weight: int, rng: Random) -> str:
    weights = [primary_weight] + [SECONDARY_TEXTURE_WEIGHT] * (len(textures) - 1)

    return rng.choices(textures, weights)[0]
