import random
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from algorithms.base_algorithm import Algorithm
from algorithms.recursive_backtracker import RecursiveBacktracker
from base.cell import Cell
from base.colored_grid import ColoredGrid
from base.grid import Grid
from demos.demo_utils import ALGORITHMS
from exporters.quake.brushes import Box
from exporters.quake.directions import Direction, linked_directions, neighbour_at
from exporters.quake.layout import MazeLayout
from exporters.quake.themes import THEMES
from exporters.quake_exporter import QuakeExporter
import pathfinders.longest_path as LongestPath

from test.quake_grids import build_grid, build_serpentine_grid, build_spiral_grid, CORRIDOR_LINKS
from test.quake_map_parser import parse_map, ParsedBrush, ParsedEntity


Key = tuple[int, int]

MAZE_SEED = 20261222
SEED = 99
SEEDS = range(8)
MAX_COORDINATE = 4096
INTERIOR_HALF_SIZE = 64
POINT_ENTITY_Z = 24
MONSTER_PREFIX = "monster_"
MONSTER_POOLS: dict[str | None, set[str]] = {
    None: {"monster_army", "monster_dog", "monster_knight", "monster_ogre"},
    "256": {
        "monster_army", "monster_dog", "monster_knight", "monster_ogre", "monster_enforcer", "monster_wizard",
        "monster_shambler",
    },
    "768": {
        "monster_ogre", "monster_wizard", "monster_hell_knight", "monster_demon1", "monster_shalrath",
        "monster_shambler", "monster_enforcer",
    },
}
WEAPON_PREFIX = "weapon_"
TORCH = "light_torch_small_walltorch"
AMMO_CLASSNAMES = {"item_shells", "item_spikes", "item_rockets", "item_cells"}
CORNER_ORIGIN_CLASSNAMES = AMMO_CLASSNAMES | {"item_health"}
ITEM_BOX_SIZE = 32
DOOR_WALLS = (Direction.EAST, Direction.SOUTH)

MEDIEVAL_WALLS = {"city4_7", "city4_8", "city4_6", "city4_2", "city4_1", "wbrick1_5"}
BASE_WALLS = {"tech01_1", "tech01_5", "tech01_6", "tech01_3", "tech01_7"}
DOOR_Y_SCALE = 152 / 192
MEDIEVAL_FLOORS = {"afloor1_4", "afloor1_8", "afloor1_3"}
PRIMARY_TEXTURES = {
    "medieval": ("city4_7", "afloor1_4"),
    "metal": ("metal1_2", "mmetal1_2"),
    "base": ("tech01_1", "sfloor4_1"),
}
BRUSH_CLASSNAMES = {
    "medieval": {"worldspawn", "func_wall", "trigger_changelevel", "func_door", "func_detail_illusionary"},
    "base": {"worldspawn", "func_wall", "trigger_changelevel", "func_door", "func_detail_illusionary"},
}
SPANS_3 = [(-256, -80), (-80, 80), (80, 256)]

SPIRAL_FLOOR_BOXES = {Box(x1, y1, -32, x2, y2, 0) for x1, x2 in SPANS_3 for y1, y2 in SPANS_3}
SPIRAL_CEILING_BOX = Box(-256, -256, 152, 256, 256, 184)
SPIRAL_WALL_BOXES = {
    Box(-256, 224, 0, -64, 256, 152),
    Box(-96, 224, 0, 96, 256, 152),
    Box(64, 224, 0, 256, 256, 152),
    Box(-256, -256, 0, -64, -224, 152),
    Box(-96, -256, 0, 96, -224, 152),
    Box(64, -256, 0, 256, -224, 152),
    Box(224, 64, 0, 256, 256, 152),
    Box(224, -96, 0, 256, 96, 152),
    Box(224, -256, 0, 256, -64, 152),
    Box(-256, 64, 0, -224, 256, 152),
    Box(-256, -96, 0, -224, 96, 152),
    Box(-256, -256, 0, -224, -64, 152),
    Box(64, -96, 0, 96, 96, 152),
    Box(-256, 64, 0, -64, 96, 152),
    Box(-96, 64, 0, 96, 96, 152),
    Box(-96, -96, 0, 96, -64, 152),
}
SPIRAL_START_DOOR_BOX = Box(56, -64, 0, 64, 64, 152)
SPIRAL_TELEPORT_BOX = Box(-224, 96, 0, -216, 224, 128)
SPIRAL_TRIGGER_BOX = Box(-216, 96, 0, -200, 224, 128)

# 2x2 corridor: start (1, 0), exit (0, 0), and its only door is between (0, 1) and (1, 1)
CORRIDOR_DOOR_BOX = Box(16, -8, 0, 144, 8, 152)
CORRIDOR_LOW_DOOR_BOX = Box(16, -8, 0, 144, 8, 128)
CORRIDOR_LINTEL_BOX = Box(16, -16, 128, 144, 16, 152)
CORRIDOR_TORCH_ORIGINS: dict[Key, set[tuple[int, int, int]]] = {
    (0, 1): {(80, 136, 64), (136, 80, 64)},
    (1, 1): {(136, -80, 64), (80, -136, 64)},
}
CORRIDOR_LAMPS = {
    (80, 128, 64): Box(64, 140, 32, 96, 144, 96),
    (128, 80, 64): Box(140, 64, 32, 144, 96, 96),
    (128, -80, 64): Box(140, -96, 32, 144, -64, 96),
    (80, -128, 64): Box(64, -144, 32, 96, -140, 96),
}

# Corridor (0, 0) -> (0, 1) -> (1, 1), with three dead ends around (1, 1)
CROSSING_LINKS = (
    ((0, 0), (0, 1)),
    ((0, 1), (1, 1)),
    ((1, 1), (1, 0)),
    ((1, 1), (1, 2)),
    ((1, 1), (2, 1)),
)


@pytest.fixture
def random_maze() -> Iterator[ColoredGrid]:
    state = random.getstate()
    random.seed(MAZE_SEED)

    grid = ColoredGrid(10, 10)
    RecursiveBacktracker().on(grid)
    yield grid

    random.setstate(state)


def export(grid: Grid, tmp_path: Path, name: str = "maze", **kwargs: object) -> list[ParsedEntity]:
    """
    Renders with the medieval theme, unless the test gives a theme (None: no theme, the exporter picks one)
    """
    kwargs.setdefault("theme", "medieval")
    if kwargs["theme"] is None:
        del kwargs["theme"]

    QuakeExporter().render(grid, filename=str(tmp_path / name), **kwargs)

    return parse_map((tmp_path / "{}.map".format(name)).read_text(encoding="ascii"))


def entities_of(entities: list[ParsedEntity], classname: str) -> list[ParsedEntity]:
    return [entity for entity in entities if entity.classname == classname]


def entities_with_prefix(entities: list[ParsedEntity], prefix: str) -> list[ParsedEntity]:
    return [entity for entity in entities if entity.classname.startswith(prefix)]


def brushes_with(world: ParsedEntity, textures: set[str]) -> list[ParsedBrush]:
    return [brush for brush in world.brushes if brush.textures <= textures]


def cell_at(point: tuple[int, int, int], grid: Grid) -> Key:
    """
    Grid (row, column) of a point. Fails if the point is not in the walkable interior of a cell
    """
    layout = MazeLayout(grid.rows, grid.columns)
    x, y, _ = point

    for cell in grid.each_cell():
        center_x, center_y = layout.cell_center(cell.row, cell.column)
        if abs(x - center_x) < INTERIOR_HALF_SIZE and abs(y - center_y) < INTERIOR_HALF_SIZE:
            return cell.row, cell.column

    raise AssertionError("Point outside of the walkable interior of every cell: {}".format(point))


def offset_from_cell_center(entity: ParsedEntity, grid: Grid) -> tuple[int, int, int]:
    x, y, z = entity.origin
    center_x, center_y = MazeLayout(grid.rows, grid.columns).cell_center(*cell_at(entity.origin, grid))

    return x - center_x, y - center_y, z


def door_cells(door: ParsedEntity, grid: Grid) -> tuple[Key, Key]:
    """
    The two cells that a func_door stands between. Fails if the door is not in the wall line of two linked cells
    """
    layout = MazeLayout(grid.rows, grid.columns)
    box = door.brushes[0].box

    for cell in grid.each_cell():
        for wall in DOOR_WALLS:
            neighbour = neighbour_at(cell, wall)
            doorway = layout.doorway_box(cell.row, cell.column, wall, thickness=16, bottom=0, top=box.z2)
            if neighbour is not None and cell.linked_to(neighbour) and doorway == box:
                return (cell.row, cell.column), (neighbour.row, neighbour.column)

    raise AssertionError("Door outside of the wall line of two linked cells: {}".format(box))


def lit_cells_of(entities: list[ParsedEntity], grid: Grid) -> list[Key]:
    lights = entities_of(entities, TORCH) + entities_of(entities, "light")

    return [cell_at(light.origin, grid) for light in lights]


def occupied_points(entity: ParsedEntity) -> list[tuple[int, int, int]]:
    x, y, z = entity.origin
    if entity.classname not in CORNER_ORIGIN_CLASSNAMES:
        return [(x, y, z)]

    return [(x + dx, y + dy, z) for dx in (0, ITEM_BOX_SIZE) for dy in (0, ITEM_BOX_SIZE)]


def is_inside(point: tuple[int, int, int], box: Box) -> bool:
    x, y, z = point

    return box.x1 <= x <= box.x2 and box.y1 <= y <= box.y2 and box.z1 <= z <= box.z2


def link_angle(grid: Grid, key: Key) -> str:
    direction, = linked_directions(cast(Cell, grid[key]))

    return str(direction.angle)


def test_worldspawn_is_the_first_entity_and_holds_the_exact_geometry_of_a_known_maze(tmp_path: Path) -> None:
    entities = export(build_spiral_grid(), tmp_path, seed=SEED)

    world = entities[0]

    assert world.properties == {
        "classname": "worldspawn",
        "wad": "quake.wad",
        "worldtype": "0",
        "message": "Maze 3x3",
    }
    assert len(entities_of(entities, "worldspawn")) == 1
    assert len(world.brushes) == 9 + 1 + 16 + 1
    assert {brush.box for brush in brushes_with(world, MEDIEVAL_FLOORS)} == SPIRAL_FLOOR_BOXES
    assert {brush.box for brush in brushes_with(world, MEDIEVAL_WALLS)} == SPIRAL_WALL_BOXES
    assert [brush.box for brush in brushes_with(world, {"ceiling5"})] == [SPIRAL_CEILING_BOX]
    assert [brush.box for brush in brushes_with(world, {"door03_2"})] == [SPIRAL_START_DOOR_BOX]


def test_teleport_is_a_brush_entity_so_that_its_liquid_texture_does_not_split_the_world(tmp_path: Path) -> None:
    entities = export(build_spiral_grid(), tmp_path, seed=SEED)

    teleport, = entities_of(entities, "func_wall")
    teleport_brush, = teleport.brushes

    assert teleport.properties == {"classname": "func_wall"}
    assert teleport_brush.box == SPIRAL_TELEPORT_BOX
    assert teleport_brush.textures == {"*teleport"}
    assert not any("*teleport" in brush.textures for brush in entities[0].brushes)


def test_start_door_texture_is_aligned_to_its_brush(tmp_path: Path) -> None:
    world = export(build_spiral_grid(), tmp_path)[0]

    x_offsets = {brush.box: brush.x_offsets for brush in world.brushes}

    assert x_offsets.pop(SPIRAL_START_DOOR_BOX) == {64}
    assert all(offsets == {0} for offsets in x_offsets.values())


def test_player_starts_at_the_start_cell_center_facing_its_only_exit(tmp_path: Path) -> None:
    entities = export(build_spiral_grid(), tmp_path)

    player_start, = entities_of(entities, "info_player_start")

    assert player_start.properties == {"classname": "info_player_start", "origin": "0 0 24", "angle": "180"}
    assert player_start.brushes == ()


def test_level_exit_trigger_stands_in_front_of_the_teleport_of_the_exit_cell(tmp_path: Path) -> None:
    entities = export(build_spiral_grid(), tmp_path)

    trigger, = entities_of(entities, "trigger_changelevel")
    trigger_brush, = trigger.brushes

    assert trigger.properties == {"classname": "trigger_changelevel", "map": "start"}
    assert trigger_brush.textures == {"trigger"}
    assert trigger_brush.box == SPIRAL_TRIGGER_BOX


def test_exit_cell_has_the_teleport_on_the_wall_opposite_to_its_link(tmp_path: Path) -> None:
    grid = build_serpentine_grid(2, 3)

    entities = export(grid, tmp_path, theme="base")
    teleport_box = entities_of(entities, "func_wall")[0].brushes[0].box
    start_door_box, = [brush.box for brush in brushes_with(entities[0], {"edoor01_1"})]
    trigger_box = entities_of(entities, "trigger_changelevel")[0].brushes[0].box

    assert LongestPath.calculate(grid) == ((1, 0), (0, 0))
    assert teleport_box == Box(-224, 16, 0, -216, 144, 128)
    assert trigger_box == Box(-216, 16, 0, -200, 144, 128)
    assert start_door_box == Box(-224, -144, 0, -216, -16, 128)


def test_start_door_lower_than_the_wall_gets_a_panel_with_a_wall_texture_above_it(tmp_path: Path) -> None:
    world = export(build_serpentine_grid(2, 3), tmp_path, theme="base")[0]

    filler, = [brush for brush in world.brushes if brush.box == Box(-224, -144, 128, -216, -16, 152)]

    assert filler.textures <= BASE_WALLS


@pytest.mark.parametrize("theme", ["medieval", "metal"])
def test_start_door_as_tall_as_the_wall_gets_no_panel_above_it(tmp_path: Path, theme: str) -> None:
    world = export(build_serpentine_grid(2, 3), tmp_path, theme=theme)[0]
    thin_brushes = [brush.box for brush in world.brushes if brush.box.x2 - brush.box.x1 == 8]

    assert thin_brushes == [Box(-224, -144, 0, -216, -16, 152)]


@pytest.mark.parametrize("theme, texture, sounds, door_box", [
    ("medieval", "door03_2", "3", CORRIDOR_DOOR_BOX),
    ("metal", "adoor02_2", "4", CORRIDOR_DOOR_BOX),
    ("base", "edoor01_1", "2", CORRIDOR_LOW_DOOR_BOX),
])
def test_door_between_two_cells_is_a_func_door_that_fills_the_opening(
    tmp_path: Path, theme: str, texture: str, sounds: str, door_box: Box
) -> None:
    entities = export(build_grid(2, 2, CORRIDOR_LINKS), tmp_path, theme=theme)

    door, = entities_of(entities, "func_door")
    door_brush, = door.brushes

    assert door.properties == {"classname": "func_door", "angle": "-1", "speed": "100", "wait": "3", "sounds": sounds}
    assert door_brush.box == door_box
    assert door_brush.textures == {texture}
    assert door_brush.x_offsets == {112}


@pytest.mark.parametrize("theme, y_scale, door_top", [
    ("medieval", DOOR_Y_SCALE, 152),
    ("metal", DOOR_Y_SCALE, 152),
    ("base", 1, 128),
])
def test_door_pictures_fit_the_wall_height_and_start_at_the_top_of_their_brush(
    tmp_path: Path, theme: str, y_scale: float, door_top: int
) -> None:
    entities = export(build_grid(2, 2, CORRIDOR_LINKS), tmp_path, theme=theme)
    door_texture = entities_of(entities, "func_door")[0].brushes[0].textures
    door_brushes = [*entities_of(entities, "func_door")[0].brushes, *brushes_with(entities[0], door_texture)]

    assert len(door_brushes) == 2

    for brush in door_brushes:
        assert all(abs(scale - y_scale) < 0.00001 for scale in brush.y_scales)
        assert brush.y_offsets == {0}
        assert brush.box.z2 == door_top


def test_door_lower_than_the_wall_gets_a_lintel_with_a_wall_texture(tmp_path: Path) -> None:
    world = export(build_grid(2, 2, CORRIDOR_LINKS), tmp_path, theme="base")[0]

    lintel, = [brush for brush in world.brushes if brush.box == CORRIDOR_LINTEL_BOX]

    assert lintel.textures <= BASE_WALLS


@pytest.mark.parametrize("theme", ["medieval", "metal"])
def test_door_as_tall_as_the_wall_gets_no_lintel(tmp_path: Path, theme: str) -> None:
    world = export(build_grid(2, 2, CORRIDOR_LINKS), tmp_path, theme=theme)[0]

    assert not any(brush.box.z1 > 0 and brush.box.z2 == 152 for brush in world.brushes)


@pytest.mark.parametrize("theme", ["medieval", "metal"])
@pytest.mark.parametrize("seed", SEEDS)
def test_both_cells_of_a_door_get_a_torch_on_a_free_wall(tmp_path: Path, theme: str, seed: int) -> None:
    grid = build_grid(2, 2, CORRIDOR_LINKS)

    entities = export(grid, tmp_path, theme=theme, seed=seed)
    torches = {cell_at(torch.origin, grid): torch for torch in entities_of(entities, TORCH)}

    assert len(entities_of(entities, TORCH)) == 2
    assert entities_of(entities, "light") == []
    assert set(torches) == set(CORRIDOR_TORCH_ORIGINS)
    assert all(torch.origin in CORRIDOR_TORCH_ORIGINS[key] for key, torch in torches.items())
    assert all(torch.properties["light"] == "300" for torch in torches.values())


def test_torch_wall_depends_on_the_seed(tmp_path: Path) -> None:
    grid = build_grid(2, 2, CORRIDOR_LINKS)

    origins = {
        torch.origin
        for seed in SEEDS
        for torch in entities_of(export(grid, tmp_path, seed=seed), TORCH)
    }

    assert origins == set().union(*CORRIDOR_TORCH_ORIGINS.values())


@pytest.mark.parametrize("seed", SEEDS)
def test_base_theme_lights_have_a_lamp_panel_on_their_wall(tmp_path: Path, seed: int) -> None:
    entities = export(build_grid(2, 2, CORRIDOR_LINKS), tmp_path, theme="base", seed=seed)

    lights = entities_of(entities, "light")
    decor_entity, = entities_of(entities, "func_detail_illusionary")
    lamps = brushes_with(decor_entity, {"tlight05"})

    assert entities_of(entities, TORCH) == []
    assert len(lights) == 2
    assert all(light.properties["light"] == "300" for light in lights)
    assert {lamp.box for lamp in lamps} == {CORRIDOR_LAMPS[light.origin] for light in lights}
    assert len(lamps) == 2
    assert decor_entity.properties == {"classname": "func_detail_illusionary"}
    assert all(lamp.textures == {"tlight05"} and lamp.y_offsets == {32} for lamp in lamps)
    assert brushes_with(entities[0], {"tlight05"}) == []


def test_lit_cell_without_free_wall_gets_a_light_at_its_center(tmp_path: Path) -> None:
    grid = build_grid(3, 3, CROSSING_LINKS)

    for seed in SEEDS:
        entities = export(grid, tmp_path, seed=seed)
        center_light, = entities_of(entities, "light")

        assert center_light.properties == {"classname": "light", "origin": "0 0 72", "light": "300"}


@pytest.mark.parametrize("theme, worldtype, walls, floors, others", [
    ("medieval", "0", MEDIEVAL_WALLS, MEDIEVAL_FLOORS, {"ceiling5", "door03_2"}),
    ("metal", "1", {"metal1_2", "metal1_1", "metal1_3", "metal1_7", "metal1_4", "metal2_2"}, {"mmetal1_2", "mmetal1_1"},
     {"metal4_4", "adoor02_2"}),
    ("base", "2", BASE_WALLS, {"sfloor4_1", "sfloor4_2", "sfloor4_6"}, {"ecop1_4", "edoor01_1"}),
])
def test_theme_sets_worldtype_and_a_variety_of_textures(
    tmp_path: Path, theme: str, worldtype: str, walls: set[str], floors: set[str], others: set[str]
) -> None:
    world = export(build_serpentine_grid(10, 10), tmp_path, theme=theme, seed=SEED)[0]
    usage = Counter(texture for brush in world.brushes for texture in brush.textures)

    assert world.properties["worldtype"] == worldtype
    assert set(usage) == walls | floors | others
    assert sum(usage[texture] for texture in floors) == 100

    primary_wall, primary_floor = PRIMARY_TEXTURES[theme]
    assert all(usage[primary_wall] > 2 * usage[texture] for texture in walls - {primary_wall})
    assert usage[primary_floor] * 2 > sum(usage[texture] for texture in floors)


def test_map_without_theme_gets_one_random_theme_that_the_seed_reproduces(tmp_path: Path) -> None:
    grid = build_spiral_grid()
    worldtypes = []

    for seed in range(30):
        first = export(grid, tmp_path, name="first", theme=None, seed=seed)
        export(grid, tmp_path, name="second", theme=None, seed=seed)
        worldtypes.append(first[0].properties["worldtype"])

        assert (tmp_path / "first.map").read_bytes() == (tmp_path / "second.map").read_bytes()

    assert set(worldtypes) == {"0", "1", "2"}


@pytest.mark.parametrize("theme, worldtype", [(None, None), ("medieval", "0"), ("metal", "1"), ("base", "2")])
def test_exporter_tells_the_theme_of_the_map(tmp_path: Path, theme: str | None, worldtype: str | None) -> None:
    exporter = QuakeExporter()
    kwargs = {} if theme is None else {"theme": theme}

    exporter.render(build_spiral_grid(), filename=str(tmp_path / "maze"), seed=SEED, **kwargs)
    world = parse_map((tmp_path / "maze.map").read_text(encoding="ascii"))[0]

    assert world.properties["worldtype"] == str(THEMES[cast(str, exporter.theme_name)].worldtype)
    assert theme is None or exporter.theme_name == theme
    assert worldtype is None or world.properties["worldtype"] == worldtype


def test_unknown_theme_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        export(build_spiral_grid(), tmp_path, theme="hell")


def test_random_maze_start_and_exit_are_at_the_longest_path_ends(tmp_path: Path, random_maze: ColoredGrid) -> None:
    start, end = LongestPath.calculate(random_maze)

    entities = export(random_maze, tmp_path)
    player_start, = entities_of(entities, "info_player_start")
    trigger, = entities_of(entities, "trigger_changelevel")
    trigger_box = trigger.brushes[0].box
    trigger_center = ((trigger_box.x1 + trigger_box.x2) // 2, (trigger_box.y1 + trigger_box.y2) // 2, POINT_ENTITY_Z)

    assert cell_at(player_start.origin, random_maze) == start
    assert player_start.properties["angle"] == link_angle(random_maze, start)
    assert player_start.origin[2] == POINT_ENTITY_Z
    assert cell_at(trigger_center, random_maze) == end


def test_random_maze_is_closed_by_outer_walls_floors_and_ceiling(tmp_path: Path, random_maze: ColoredGrid) -> None:
    world = export(random_maze, tmp_path)[0]
    boxes = [brush.box for brush in world.brushes]
    floors = [brush.box for brush in brushes_with(world, MEDIEVAL_FLOORS)]
    walls = [brush.box for brush in brushes_with(world, MEDIEVAL_WALLS)]

    assert Box(-816, -816, 152, 816, 816, 184) in boxes
    assert len(floors) == 100
    assert sum((box.x2 - box.x1) * (box.y2 - box.y1) for box in floors) == 1632 * 1632
    assert all((box.z1, box.z2) == (-32, 0) for box in floors)
    assert len([box for box in walls if box.y2 == 816 and box.y1 == 784]) == 10
    assert len([box for box in walls if box.y1 == -816 and box.y2 == -784]) == 10
    assert len([box for box in walls if box.x2 == 816 and box.x1 == 784]) == 10
    assert len([box for box in walls if box.x1 == -816 and box.x2 == -784]) == 10
    assert all(abs(value) <= 816 for box in boxes for value in (box.x1, box.y1, box.x2, box.y2))
    assert all(-32 <= value <= 184 for box in boxes for value in (box.z1, box.z2))


def test_random_maze_has_one_wall_segment_for_each_pair_of_unlinked_neighbours(
    tmp_path: Path, random_maze: ColoredGrid
) -> None:
    world = export(random_maze, tmp_path)[0]
    outer_walls = 4 * 10
    neighbour_pairs = 2 * 10 * 9
    links_of_a_perfect_maze = 10 * 10 - 1

    assert len(brushes_with(world, MEDIEVAL_WALLS)) == outer_walls + neighbour_pairs - links_of_a_perfect_maze


@pytest.mark.parametrize("theme", ["medieval", "base"])
def test_random_maze_point_entities_are_not_inside_solid_brushes(
    tmp_path: Path, random_maze: ColoredGrid, theme: str
) -> None:
    entities = export(random_maze, tmp_path, theme=theme, seed=SEED)
    solid_boxes = [brush.box for brush in entities[0].brushes]
    solid_boxes += [door.brushes[0].box for door in entities_of(entities, "func_door")]
    point_entities = [entity for entity in entities if "origin" in entity.properties]
    points = [point for entity in point_entities for point in occupied_points(entity)]

    brush_entities = [entity for entity in entities if entity.brushes]

    assert len(point_entities) == len(entities) - len(brush_entities)
    assert {entity.classname for entity in brush_entities} == BRUSH_CLASSNAMES[theme]
    assert not any(is_inside(point, box) for point in points for box in solid_boxes)


def test_random_maze_monsters_serve_all_skills_through_spawnflags(tmp_path: Path, random_maze: ColoredGrid) -> None:
    start, end = LongestPath.calculate(random_maze)
    start_distances = cast(Cell, random_maze[start]).distances
    exporter = QuakeExporter()

    exporter.render(random_maze, filename=str(tmp_path / "maze"), theme="medieval", seed=SEED)
    entities = parse_map((tmp_path / "maze.map").read_text(encoding="ascii"))
    monsters = entities_with_prefix(entities, MONSTER_PREFIX)
    cells = [cell_at(monster.origin, random_maze) for monster in monsters]

    assert Counter(monster.properties.get("spawnflags") for monster in monsters) == {None: 10, "256": 6, "768": 16}
    assert exporter.monsters_per_skill == (10, 16, 32)
    assert exporter.monsters_count == 32
    assert len(set(cells)) == len(cells)
    assert end not in cells
    assert all(cast(int, start_distances[cast(Cell, random_maze[cell])]) >= 3 for cell in cells)
    assert all(monster.origin[2] == POINT_ENTITY_Z for monster in monsters)

    for monster, cell in zip(monsters, cells):
        linked_angles = {str(direction.angle) for direction in linked_directions(cast(Cell, random_maze[cell]))}
        assert monster.properties["angle"] in linked_angles
        assert monster.classname in MONSTER_POOLS[monster.properties.get("spawnflags")]


def test_random_maze_weapons_come_with_their_ammo_in_the_same_cell(tmp_path: Path, random_maze: ColoredGrid) -> None:
    exporter = QuakeExporter()

    exporter.render(random_maze, filename=str(tmp_path / "maze"), theme="medieval", seed=SEED)
    entities = parse_map((tmp_path / "maze.map").read_text(encoding="ascii"))
    weapons = entities_with_prefix(entities, WEAPON_PREFIX)
    ammo_boxes = [entity for entity in entities if entity.classname in AMMO_CLASSNAMES]
    ammo_cells = {cell_at(ammo.origin, random_maze): ammo for ammo in ammo_boxes}

    assert len(weapons) == 10
    assert exporter.weapons_count == 10
    assert len(ammo_boxes) == 10
    assert len({weapon.classname for weapon in weapons}) == 6

    for weapon in weapons:
        ammo = ammo_cells[cell_at(weapon.origin, random_maze)]
        assert offset_from_cell_center(weapon, random_maze) == (-32, 0, 24)
        assert offset_from_cell_center(ammo, random_maze) == (16, -16, 8)
        assert (weapon.classname, ammo.classname) in {
            ("weapon_supershotgun", "item_shells"),
            ("weapon_nailgun", "item_spikes"),
            ("weapon_supernailgun", "item_spikes"),
            ("weapon_grenadelauncher", "item_rockets"),
            ("weapon_rocketlauncher", "item_rockets"),
            ("weapon_lightning", "item_cells"),
        }


def test_random_maze_health_boxes_are_centered_on_their_cells(tmp_path: Path, random_maze: ColoredGrid) -> None:
    exporter = QuakeExporter()

    exporter.render(random_maze, filename=str(tmp_path / "maze"), theme="medieval", seed=SEED)
    health = entities_of(parse_map((tmp_path / "maze.map").read_text(encoding="ascii")), "item_health")

    assert len(health) == 5
    assert exporter.health_count == 5
    assert all(box.properties == {"classname": "item_health", "origin": box.properties["origin"]} for box in health)
    assert all(offset_from_cell_center(box, random_maze) == (-16, -16, 8) for box in health)


@pytest.mark.parametrize("seed", SEEDS)
def test_random_maze_monsters_weapons_and_health_use_distinct_cells_away_from_start_and_exit(
    tmp_path: Path, random_maze: ColoredGrid, seed: int
) -> None:
    start, end = LongestPath.calculate(random_maze)

    entities = export(random_maze, tmp_path, seed=seed)
    occupants = (
        entities_with_prefix(entities, MONSTER_PREFIX)
        + entities_with_prefix(entities, WEAPON_PREFIX)
        + entities_of(entities, "item_health")
    )
    cells = [cell_at(entity.origin, random_maze) for entity in occupants]

    assert len(occupants) == 32 + 10 + 5
    assert len(set(cells)) == len(cells)
    assert start not in cells
    assert end not in cells


def test_small_maze_lowers_the_item_counts_when_the_cells_run_out(tmp_path: Path) -> None:
    grid = build_grid(2, 3, [((0, 0), (0, 1)), ((0, 1), (0, 2))])
    exporter = QuakeExporter()

    exporter.render(grid, filename=str(tmp_path / "maze"), seed=SEED)

    assert LongestPath.calculate(grid) == ((0, 2), (0, 0))
    assert (exporter.monsters_count, exporter.weapons_count, exporter.health_count) == (0, 1, 0)


@pytest.mark.parametrize("seed", range(12))
def test_small_maze_cuts_monsters_before_weapons_and_health_when_the_cells_run_out(tmp_path: Path, seed: int) -> None:
    grid = build_serpentine_grid(2, 3)
    cells_far_from_start = {(0, 2), (0, 1)}

    entities = export(grid, tmp_path, seed=seed)
    monsters = entities_with_prefix(entities, MONSTER_PREFIX)
    items = entities_with_prefix(entities, WEAPON_PREFIX) + entities_of(entities, "item_health")
    item_cells = {cell_at(item.origin, grid) for item in items}
    expected_spawnflags = [[], [None], [None, "768"]][len(cells_far_from_start - item_cells)]

    assert len(items) == 2
    assert len(item_cells) == 2
    assert [monster.properties.get("spawnflags") for monster in monsters] == expected_spawnflags


@pytest.mark.parametrize("seed", SEEDS)
def test_random_maze_doors_stand_between_linked_cells_and_light_both_of_them(
    tmp_path: Path, random_maze: ColoredGrid, seed: int
) -> None:
    start, end = LongestPath.calculate(random_maze)
    exporter = QuakeExporter()

    exporter.render(random_maze, filename=str(tmp_path / "maze"), theme="medieval", seed=seed)
    entities = parse_map((tmp_path / "maze.map").read_text(encoding="ascii"))
    doors = [door_cells(door, random_maze) for door in entities_of(entities, "func_door")]
    lit = lit_cells_of(entities, random_maze)

    assert len(doors) == 7
    assert exporter.doors_count == 7
    assert len(set(doors)) == 7
    assert all(start not in cells and end not in cells for cells in doors)
    assert all(key in lit for cells in doors for key in cells)


@pytest.mark.parametrize("theme", ["medieval", "base"])
@pytest.mark.parametrize("seed", SEEDS)
def test_random_maze_has_no_cell_without_a_light_in_it_or_in_a_linked_neighbour(
    tmp_path: Path, random_maze: ColoredGrid, theme: str, seed: int
) -> None:
    entities = export(random_maze, tmp_path, theme=theme, seed=seed)
    lit = lit_cells_of(entities, random_maze)

    assert len(set(lit)) == len(lit)
    assert len(lit) < random_maze.size * 2 // 3

    for cell in random_maze.each_cell():
        neighbourhood = {(cell.row, cell.column)} | {(linked.row, linked.column) for linked in cell.links}
        assert neighbourhood & set(lit)


def test_same_seed_writes_the_same_file_and_another_seed_does_not(tmp_path: Path) -> None:
    grid = build_serpentine_grid(6, 6)

    for theme in ("medieval", "base"):
        export(grid, tmp_path, name="first", theme=theme, seed=SEED)
        export(grid, tmp_path, name="second", theme=theme, seed=SEED)
        export(grid, tmp_path, name="other", theme=theme, seed=SEED + 1)

        first = (tmp_path / "first.map").read_bytes()

        assert first == (tmp_path / "second.map").read_bytes()
        assert first != (tmp_path / "other.map").read_bytes()


def test_biggest_maze_stays_inside_quake_coordinate_limits(tmp_path: Path) -> None:
    entities = export(build_serpentine_grid(50, 50), tmp_path, seed=SEED)

    brush_points = [
        point for entity in entities for brush in entity.brushes for face in brush.faces for point in face.points
    ]
    origins = [entity.origin for entity in entities if "origin" in entity.properties]

    assert len(entities_with_prefix(entities, MONSTER_PREFIX)) == 800
    assert all(abs(value) <= MAX_COORDINATE for point in brush_points + origins for value in point)


@pytest.mark.parametrize("rows, columns", [(51, 2), (2, 51)])
def test_maze_over_the_size_limit_is_rejected_and_writes_no_file(tmp_path: Path, rows: int, columns: int) -> None:
    with pytest.raises(ValueError):
        export(build_serpentine_grid(rows, columns), tmp_path)

    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("links", [
    (),
    (((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, 0)), ((1, 0), (0, 0))),
])
def test_maze_whose_start_or_exit_is_not_a_dead_end_is_rejected(
    tmp_path: Path, links: tuple[tuple[Key, Key], ...]
) -> None:
    with pytest.raises(ValueError):
        export(build_grid(2, 2, links), tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_grid_without_distances_support_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        export(Grid(3, 3), tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_render_prints_the_output_file_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    export(build_spiral_grid(), tmp_path, name="printed")

    assert "Filename: {}".format(tmp_path / "printed.map") in capsys.readouterr().out


@pytest.mark.parametrize("theme", ["medieval", "metal", "base"])
def test_map_has_a_point_entity_in_the_empty_space_of_the_collision_hulls(tmp_path: Path, theme: str) -> None:
    """
    qbsp removes the outside of the collision hulls only when an entity is in their empty space.
    The hulls grow the walls by 32 units, the floor by 24 units and the ceiling (at 152) by 64 units
    """
    grid = build_spiral_grid()

    entities = export(grid, tmp_path, theme=theme, seed=SEED)
    offsets = [offset_from_cell_center(entity, grid) for entity in entities if "origin" in entity.properties]
    anchor, = entities_of(entities, "info_null")

    assert any(abs(x) < 32 and abs(y) < 32 and 24 < z < 88 for x, y, z in offsets)
    assert anchor.properties == {"classname": "info_null", "origin": "0 0 56"}


def test_weapons_and_health_keep_their_cells_when_they_compete_with_monsters(tmp_path: Path) -> None:
    grid = build_serpentine_grid(2, 3)

    monster_counts = {
        len(entities_with_prefix(export(grid, tmp_path, seed=seed), MONSTER_PREFIX)) for seed in range(40)
    }

    assert monster_counts == {1, 2}


ARROW_TEXTURES = {"medieval": "arrow_m", "metal": "rune_a", "base": "rune_a"}
EXIT_SIGN_TEXTURE = "z_exit"
FIXTURE_CLASSNAMES = (TORCH, "light")
POSITIVE_U = {Direction.EAST, Direction.NORTH}


def decor_brushes(entities: list[ParsedEntity], texture: str) -> list[ParsedBrush]:
    decor_entity, = entities_of(entities, "func_detail_illusionary")

    return brushes_with(decor_entity, {texture})


def wall_of(point: tuple[int, int, int], grid: Grid) -> tuple[Key, Direction | None]:
    """
    Cell of a point, and the wall of that cell that the point is next to (None for a point near the cell center)
    """
    key = cell_at(point, grid)
    center_x, center_y = MazeLayout(grid.rows, grid.columns).cell_center(*key)
    dx, dy = point[0] - center_x, point[1] - center_y

    if max(abs(dx), abs(dy)) < INTERIOR_HALF_SIZE // 2:
        return key, None
    if abs(dx) > abs(dy):
        return key, Direction.EAST if dx > 0 else Direction.WEST

    return key, Direction.NORTH if dy > 0 else Direction.SOUTH


def panel_wall(brush: ParsedBrush, grid: Grid) -> tuple[Key, Direction]:
    box = brush.box
    key, wall = wall_of(((box.x1 + box.x2) // 2, (box.y1 + box.y2) // 2, box.z1), grid)
    assert wall is not None

    return key, wall


def fixture_walls(entities: list[ParsedEntity], grid: Grid) -> set[tuple[Key, Direction | None]]:
    fixtures = [entity for entity in entities if entity.classname in FIXTURE_CLASSNAMES]

    return {wall_of(fixture.origin, grid) for fixture in fixtures}


def steps_to(grid: Grid, end: Key) -> dict[Key, int]:
    distances = cast(Cell, grid[end]).distances

    return {(cell.row, cell.column): cast(int, distances[cell]) for cell in distances.cells}


def arrow_direction(brush: ParsedBrush, wall: Direction) -> Direction:
    """
    The arrow of the picture points to +u with a positive x scale. u is x on north and south walls, y on the others
    """
    x_scale, = brush.x_scales
    along_x = wall in (Direction.NORTH, Direction.SOUTH)

    if x_scale > 0:
        return Direction.EAST if along_x else Direction.NORTH

    return Direction.WEST if along_x else Direction.SOUTH


def assert_picture_fills_the_panel(brush: ParsedBrush, wall: Direction, z_bottom: int) -> None:
    box = brush.box
    u_min, u_max = (box.x1, box.x2) if wall in (Direction.NORTH, Direction.SOUTH) else (box.y1, box.y2)
    x_scale, = brush.x_scales
    expected_x_offset = -u_min % 32 if x_scale > 0 else u_max % 32

    assert u_max - u_min == 32
    assert (box.z1, box.z2) == (z_bottom, z_bottom + 32)
    assert min(box.x2 - box.x1, box.y2 - box.y1) == 4
    assert abs(x_scale) == 1
    assert brush.y_scales == {1}
    assert brush.x_offsets == {expected_x_offset}
    assert brush.y_offsets == {box.z2 % 32}


@pytest.mark.parametrize("theme", ["medieval", "metal", "base"])
@pytest.mark.parametrize("seed", SEEDS)
def test_random_maze_arrows_point_along_the_way_to_the_exit(
    tmp_path: Path, random_maze: ColoredGrid, theme: str, seed: int
) -> None:
    start, end = LongestPath.calculate(random_maze)
    steps = steps_to(random_maze, end)
    exporter = QuakeExporter()

    exporter.render(random_maze, filename=str(tmp_path / "maze"), theme=theme, seed=seed)
    entities = parse_map((tmp_path / "maze.map").read_text(encoding="ascii"))
    arrows = decor_brushes(entities, ARROW_TEXTURES[theme])
    walls = [panel_wall(arrow, random_maze) for arrow in arrows]
    start_door_wall = (start, Direction((int(link_angle(random_maze, start)) + 180) % 360))

    assert len(arrows) == 8
    assert exporter.arrows_count == 8
    assert len({key for key, _ in walls}) == 8
    assert not set(walls) & fixture_walls(entities, random_maze)
    assert start_door_wall not in walls
    assert end not in {key for key, _ in walls}

    for arrow, (key, wall) in zip(arrows, walls):
        cell = cast(Cell, random_maze[key])
        pointing = arrow_direction(arrow, wall)
        next_cell = neighbour_at(cell, pointing)

        assert next_cell is not None and cell.linked_to(next_cell)
        assert steps[(next_cell.row, next_cell.column)] == steps[key] - 1
        assert not cell.linked_to(neighbour_at(cell, wall))
        assert_picture_fills_the_panel(arrow, wall, z_bottom=72)


def test_arrows_of_a_known_maze_use_every_wall_and_direction_that_the_maze_allows(tmp_path: Path) -> None:
    grid = build_spiral_grid()
    seen = set()

    for seed in range(150):
        arrow, = decor_brushes(export(grid, tmp_path, seed=seed), "arrow_m")
        _, wall = panel_wall(arrow, grid)
        seen.add((arrow_direction(arrow, wall), wall))

    assert seen == {
        (Direction.WEST, Direction.NORTH),
        (Direction.WEST, Direction.SOUTH),
        (Direction.SOUTH, Direction.WEST),
        (Direction.EAST, Direction.NORTH),
        (Direction.EAST, Direction.SOUTH),
        (Direction.NORTH, Direction.EAST),
        (Direction.NORTH, Direction.WEST),
    }


@pytest.mark.parametrize("theme", ["medieval", "base"])
@pytest.mark.parametrize("seed", range(20))
def test_exit_cell_has_readable_exit_signs_on_its_side_walls_without_fixture(
    tmp_path: Path, theme: str, seed: int
) -> None:
    grid = build_spiral_grid()

    entities = export(grid, tmp_path, theme=theme, seed=seed)
    signs = {panel_wall(sign, grid)[1]: sign for sign in decor_brushes(entities, EXIT_SIGN_TEXTURE)}
    exit_fixture_walls = {wall for key, wall in fixture_walls(entities, grid) if key == (0, 0)}

    assert set(signs) == {Direction.NORTH, Direction.SOUTH} - exit_fixture_walls
    assert all(panel_wall(sign, grid)[0] == (0, 0) for sign in signs.values())

    for wall, sign in signs.items():
        assert sign.x_scales == {1 if wall == Direction.NORTH else -1}
        assert_picture_fills_the_panel(sign, wall, z_bottom=88)


def test_exit_signs_of_a_known_maze_have_the_expected_boxes(tmp_path: Path) -> None:
    boxes = {
        sign.box
        for seed in range(20)
        for sign in decor_brushes(export(build_spiral_grid(), tmp_path, seed=seed), EXIT_SIGN_TEXTURE)
    }

    assert boxes == {Box(-176, 220, 88, -144, 224, 120), Box(-176, 96, 88, -144, 100, 120)}


AMMO_OF_WEAPON = {
    "weapon_supershotgun": "item_shells",
    "weapon_nailgun": "item_spikes",
    "weapon_supernailgun": "item_spikes",
    "weapon_grenadelauncher": "item_rockets",
    "weapon_rocketlauncher": "item_rockets",
    "weapon_lightning": "item_cells",
}


@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize("seed", range(5))
def test_cell_in_front_of_the_player_start_always_has_one_weapon_with_its_ammo(
    tmp_path: Path, algorithm: type[Algorithm], seed: int
) -> None:
    state = random.getstate()
    random.seed(MAZE_SEED + seed)
    grid = ColoredGrid(9, 9)
    algorithm().on(grid)
    random.setstate(state)
    start, _ = LongestPath.calculate(grid)
    front_cell, = cast(Cell, grid[start]).links
    front = (front_cell.row, front_cell.column)
    exporter = QuakeExporter()

    exporter.render(grid, filename=str(tmp_path / "maze"), seed=seed)
    entities = parse_map((tmp_path / "maze.map").read_text(encoding="ascii"))
    occupants = [
        entity for entity in entities
        if entity.classname.startswith(("weapon_", "item_", MONSTER_PREFIX)) and cell_at(entity.origin, grid) == front
    ]
    weapon, = [entity for entity in occupants if entity.classname.startswith(WEAPON_PREFIX)]

    expected_classnames = sorted([weapon.classname, AMMO_OF_WEAPON[weapon.classname]])

    assert sorted(entity.classname for entity in occupants) == expected_classnames
    assert offset_from_cell_center(weapon, grid) == (-32, 0, 24)
    assert exporter.weapons_count == 8
    assert len(entities_with_prefix(entities, WEAPON_PREFIX)) == 8


def test_weapon_in_front_of_the_player_start_is_the_first_of_the_weapon_entities(tmp_path: Path) -> None:
    grid = build_spiral_grid()

    for seed in SEEDS:
        weapons = entities_with_prefix(export(grid, tmp_path, seed=seed), WEAPON_PREFIX)

        assert [cell_at(weapon.origin, grid) for weapon in weapons] == [(1, 0)]


def test_maze_whose_start_is_next_to_the_exit_gets_no_weapon_in_front_of_the_player(tmp_path: Path) -> None:
    grid = build_grid(2, 2, [((0, 0), (0, 1))])
    exporter = QuakeExporter()

    exporter.render(grid, filename=str(tmp_path / "maze"), seed=SEED)

    assert LongestPath.calculate(grid) == ((0, 1), (0, 0))
    assert exporter.weapons_count == 0

