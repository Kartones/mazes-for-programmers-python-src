from random import Random
from typing import NamedTuple

from base.distance_grid import DistanceGrid
from base.grid import Grid
from exporters.quake.arrows import ArrowSign, place_arrows
from exporters.quake.brushes import Brush, Entity
from exporters.quake.directions import Direction, linked_directions, neighbour_at
from exporters.quake.doors import Door, place_doors
from exporters.quake.entities import (
    hull_fill_anchor, illusionary_detail, level_exit_trigger, player_start, wall_panel, worldspawn
)
from exporters.quake.fixtures import (
    arrow_brushes, door_entities, exit_sign_brushes, lamp_brushes, light_entities, lintel_brushes, start_door_brushes,
    teleport_brush, trigger_brush
)
from exporters.quake.items import free_cells, place_health, place_weapons, WeaponSpot
from exporters.quake.layout import MazeLayout
from exporters.quake.lights import LightSpot, place_lights
from exporters.quake.monsters import Monster, monsters_per_skill, place_monsters, SkillCounts
from exporters.quake.population import (
    health_entities, mid_air_origin, monster_entities, point_entity_origin, weapon_entities
)
from exporters.quake.shell import shell_brushes
from exporters.quake.themes import Theme
import pathfinders.longest_path as LongestPath


Key = tuple[int, int]

DEAD_END_LINKS = 1
MESSAGE_FORMAT = "Maze {}x{}"


class DeadEnd(NamedTuple):
    row: int
    column: int
    link: Direction

    @property
    def key(self) -> Key:
        return self.row, self.column

    @property
    def closed_wall(self) -> Direction:
        return self.link.opposite


class Placement(NamedTuple):
    doors: tuple[Door, ...]
    lights: tuple[LightSpot, ...]
    arrows: tuple[ArrowSign, ...]
    monsters: tuple[Monster, ...]
    weapons: tuple[WeaponSpot, ...]
    health: tuple[Key, ...]


class MapCounts(NamedTuple):
    monsters: SkillCounts = SkillCounts()
    doors: int = 0
    weapons: int = 0
    health: int = 0
    arrows: int = 0


class QuakeMap(NamedTuple):
    entities: tuple[Entity, ...]
    counts: MapCounts


def build_map(grid: DistanceGrid, theme: Theme, rng: Random) -> QuakeMap:
    layout = MazeLayout(grid.rows, grid.columns)
    start_key, end_key = LongestPath.calculate(grid)
    start = _dead_end(grid, start_key)
    end = _dead_end(grid, end_key)
    placement = _place(grid, start, end, rng)

    world_brushes = (
        *shell_brushes(layout, grid, theme, rng),
        *_fixture_brushes(layout, start, placement, theme, rng),
    )
    entities = (
        worldspawn(theme, MESSAGE_FORMAT.format(grid.rows, grid.columns), world_brushes),
        player_start(point_entity_origin(layout, start.row, start.column), start.link),
        hull_fill_anchor(mid_air_origin(layout, start.row, start.column)),
        wall_panel(teleport_brush(layout, end.row, end.column, end.closed_wall)),
        level_exit_trigger(trigger_brush(layout, end.row, end.column, end.closed_wall)),
        illusionary_detail(_decor_brushes(layout, end, placement, theme)),
        *_placed_entities(layout, placement, theme),
    )

    return QuakeMap(entities, _counts(placement))


def _dead_end(grid: Grid, key: Key) -> DeadEnd:
    cell = grid[key]
    if cell is None:
        raise ValueError("Cell not found at row {} column {}".format(*key))

    links = linked_directions(cell)
    if len(links) != DEAD_END_LINKS:
        raise ValueError("Cell at row {} column {} must be a dead end to hold the start or the exit".format(*key))

    return DeadEnd(cell.row, cell.column, links[0])


def _place(grid: Grid, start: DeadEnd, end: DeadEnd, rng: Random) -> Placement:
    doors = place_doors(grid, start.key, end.key, rng)
    door_cells = [key for door in doors for key in door.cells]
    closed_walls = {start.key: start.closed_wall, end.key: end.closed_wall}
    lights = place_lights(grid, start.key, door_cells, closed_walls, rng)
    arrows = place_arrows(grid, end.key, _used_walls(closed_walls, lights), rng)

    # When the cells run out, monsters are cut first, then weapons, then health.
    # The cell in front of the player start is kept for a weapon
    front_cell = _cell_in_front(grid, start)
    item_candidates = free_cells(grid, start.key, end.key, taken=())
    health = place_health([key for key in item_candidates if key != front_cell], grid.size, rng)

    weapon_candidates = [key for key in item_candidates if key not in health]
    weapons = place_weapons(weapon_candidates, grid.size, rng, guaranteed=front_cell)

    item_cells = {*health, *((weapon.row, weapon.column) for weapon in weapons)}
    monsters = place_monsters(grid, start.key, end.key, rng, taken=item_cells)

    return Placement(doors, lights, arrows, monsters, weapons, health)


def _cell_in_front(grid: Grid, start: DeadEnd) -> Key | None:
    start_cell = grid[start.key]
    linked = neighbour_at(start_cell, start.link) if start_cell is not None else None

    return (linked.row, linked.column) if linked is not None else None


def _used_walls(closed_walls: dict[Key, Direction], lights: tuple[LightSpot, ...]) -> dict[Key, set[Direction]]:
    """
    Walls that hold the start door, the teleport or a light fixture
    """
    used_walls = {key: {wall} for key, wall in closed_walls.items()}

    for spot in lights:
        if spot.wall is not None:
            used_walls.setdefault((spot.row, spot.column), set()).add(spot.wall)

    return used_walls


def _decor_brushes(layout: MazeLayout, end: DeadEnd, placement: Placement, theme: Theme) -> tuple[Brush, ...]:
    """
    Brushes that the player sees but that have no collision: lamp panels, arrows to the exit and exit signs
    """
    exit_fixture_walls = [
        spot.wall for spot in placement.lights if (spot.row, spot.column) == end.key and spot.wall is not None
    ]

    return (
        *lamp_brushes(layout, placement.lights, theme.light_fixture),
        *arrow_brushes(layout, placement.arrows, theme),
        *exit_sign_brushes(layout, end.row, end.column, end.link, exit_fixture_walls),
    )


def _fixture_brushes(
    layout: MazeLayout, start: DeadEnd, placement: Placement, theme: Theme, rng: Random
) -> tuple[Brush, ...]:
    return (
        *start_door_brushes(layout, start.row, start.column, start.closed_wall, theme, rng),
        *lintel_brushes(layout, placement.doors, theme, rng),
    )


def _placed_entities(layout: MazeLayout, placement: Placement, theme: Theme) -> tuple[Entity, ...]:
    return (
        *door_entities(layout, placement.doors, theme),
        *light_entities(layout, placement.lights, theme.light_fixture),
        *monster_entities(layout, placement.monsters),
        *weapon_entities(layout, placement.weapons),
        *health_entities(layout, placement.health),
    )


def _counts(placement: Placement) -> MapCounts:
    return MapCounts(
        monsters=monsters_per_skill(placement.monsters),
        doors=len(placement.doors),
        weapons=len(placement.weapons),
        health=len(placement.health),
        arrows=len(placement.arrows),
    )
