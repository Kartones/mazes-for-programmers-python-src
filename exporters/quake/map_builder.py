from random import Random
from typing import NamedTuple

from base.distance_grid import DistanceGrid
from base.grid import Grid
from exporters.quake.brushes import Brush, Entity
from exporters.quake.directions import Direction, linked_directions
from exporters.quake.doors import Door, place_doors
from exporters.quake.entities import hull_fill_anchor, level_exit_trigger, player_start, wall_panel, worldspawn
from exporters.quake.fixtures import (
    door_entities, lamp_entities, light_entities, lintel_brushes, start_door_brushes, teleport_brush, trigger_brush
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
    monsters: tuple[Monster, ...]
    weapons: tuple[WeaponSpot, ...]
    health: tuple[Key, ...]


class MapCounts(NamedTuple):
    monsters: SkillCounts = SkillCounts()
    doors: int = 0
    weapons: int = 0
    health: int = 0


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

    # When the cells run out, monsters are cut first, then weapons, then health
    health_candidates = free_cells(grid, start.key, end.key, taken=())
    health = place_health(health_candidates, grid.size, rng)

    weapon_candidates = [key for key in health_candidates if key not in health]
    weapons = place_weapons(weapon_candidates, grid.size, rng)

    item_cells = {*health, *((weapon.row, weapon.column) for weapon in weapons)}
    monsters = place_monsters(grid, start.key, end.key, rng, taken=item_cells)

    return Placement(doors, lights, monsters, weapons, health)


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
        *lamp_entities(layout, placement.lights, theme.light_fixture),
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
    )
