from pathlib import Path
from random import Random
from time import gmtime, strftime
from typing import Any, NamedTuple

from base.distance_grid import DistanceGrid
from base.grid import Grid
from exporters.base_exporter import Exporter
from exporters.quake.brushes import serialize_map
from exporters.quake.map_builder import build_map, MapCounts
from exporters.quake.monsters import SkillCounts
from exporters.quake.themes import get_theme, pick_theme_name


MAP_FILENAME_FORMAT = "{}.map"
MAP_ENCODING = "ascii"


class RenderOptions(NamedTuple):
    filename: str
    theme_name: str | None
    seed: int | None


class QuakeExporter(Exporter):
    """
    Writes a Quake .map text file, to compile into a playable .bsp with tools like ericw-tools.
    Player starts at one end of the longest path of the maze, and the level exit is at the other end.
    """

    @property
    def monsters_count(self) -> int:
        return self._counts.monsters.hard

    @property
    def monsters_per_skill(self) -> SkillCounts:
        return self._counts.monsters

    @property
    def doors_count(self) -> int:
        return self._counts.doors

    @property
    def weapons_count(self) -> int:
        return self._counts.weapons

    @property
    def health_count(self) -> int:
        return self._counts.health

    @property
    def arrows_count(self) -> int:
        return self._counts.arrows

    @property
    def theme_name(self) -> str | None:
        return self._theme_name

    def __init__(self) -> None:
        self._counts: MapCounts = MapCounts()
        self._theme_name: str | None = None

    def render(self, grid: Grid, **kwargs: Any) -> None:
        if not isinstance(grid, DistanceGrid):
            raise ValueError("Quake maps need a grid with distances, to find the start and the exit of the maze")

        options = self._process_kwargs(**kwargs)
        rng = Random(options.seed)
        theme_name = options.theme_name or pick_theme_name(rng)
        quake_map = build_map(grid, get_theme(theme_name), rng)
        self._counts = quake_map.counts
        self._theme_name = theme_name

        self._write_data(MAP_FILENAME_FORMAT.format(options.filename), serialize_map(quake_map.entities))

    @staticmethod
    def _process_kwargs(**kwargs: Any) -> RenderOptions:
        filename = kwargs.get("filename", strftime("%Y%m%d%H%M%S", gmtime()))
        theme_name = kwargs.get("theme")

        if theme_name is not None:
            get_theme(theme_name)

        return RenderOptions(filename, theme_name, kwargs.get("seed"))

    @staticmethod
    def _write_data(output_filename: str, contents: str) -> None:
        Path(output_filename).write_text(contents, encoding=MAP_ENCODING)

        print("Filename: {}".format(output_filename))
