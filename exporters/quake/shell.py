from random import Random

from base.grid import Grid
from exporters.quake.brushes import Brush
from exporters.quake.layout import MazeLayout
from exporters.quake.themes import pick_floor_texture, pick_wall_texture, Theme


def shell_brushes(layout: MazeLayout, grid: Grid, theme: Theme, rng: Random) -> tuple[Brush, ...]:
    """
    Floors, ceiling and walls of the maze. Together they seal the level
    """
    floor_boxes = [layout.floor_box(cell.row, cell.column) for cell in grid.each_cell()]
    wall_boxes = (*layout.outer_wall_boxes(), *layout.inner_wall_boxes(grid))

    return (
        *(Brush(box, pick_floor_texture(theme, rng)) for box in floor_boxes),
        Brush(layout.ceiling_box(), theme.ceiling),
        *(Brush(box, pick_wall_texture(theme, rng)) for box in wall_boxes),
    )
