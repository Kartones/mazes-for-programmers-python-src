import random
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from demos.demo_utils import get_exporter
from demos.quake_map_demo import main
from exporters.quake.themes import THEMES
from exporters.quake_exporter import QuakeExporter

from test.quake_map_parser import parse_map


THEME_LINE = re.compile(r"^Theme: (\w+)$", re.MULTILINE)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(autouse=True)
def restored_global_random() -> Iterator[None]:
    state = random.getstate()
    yield
    random.setstate(state)


def run_demo(tmp_path: Path, *options: str, name: str = "demo") -> Path:
    filename = tmp_path / name
    main(["6", "8", "RecursiveBacktracker", "--filename={}".format(filename), *options])

    return filename


def test_demo_writes_the_map_and_the_solution_image(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    filename = run_demo(tmp_path, "--theme=metal", "--seed=7")

    entities = parse_map(filename.with_suffix(".map").read_text(encoding="ascii"))
    monsters = [entity for entity in entities if entity.classname.startswith("monster_")]

    assert entities[0].properties["worldtype"] == "1"
    assert entities[0].properties["message"] == "Maze 6x8"
    assert len(monsters) == 16
    assert len([entity for entity in entities if entity.classname == "func_door"]) == 3
    assert len([entity for entity in entities if entity.classname.startswith("weapon_")]) == 5
    assert len([entity for entity in entities if entity.classname == "item_health"]) == 2
    output = capsys.readouterr().out

    assert "Monsters per skill: easy 5, normal 8, hard/nightmare 16" in output
    assert "Generated maze map has 3 doors, 5 weapons, 2 health packs and 4 arrows" in output
    assert THEME_LINE.findall(output) == ["metal"]
    assert filename.with_suffix(".png").read_bytes().startswith(PNG_SIGNATURE)


def test_demo_prints_the_random_theme_of_the_map(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    filename = run_demo(tmp_path)

    entities = parse_map(filename.with_suffix(".map").read_text(encoding="ascii"))
    monsters = [entity for entity in entities if entity.classname.startswith("monster_")]

    theme_name, = THEME_LINE.findall(capsys.readouterr().out)

    assert entities[0].properties["worldtype"] == str(THEMES[theme_name].worldtype)
    assert len(monsters) == 16


@pytest.mark.parametrize("option", ["--theme=hell", "--difficulty=hard"])
def test_demo_rejects_unknown_options(tmp_path: Path, option: str) -> None:
    with pytest.raises(SystemExit):
        run_demo(tmp_path, option)

    assert list(tmp_path.iterdir()) == []


def test_quake_exporter_is_available_for_the_demos() -> None:
    assert isinstance(get_exporter("QuakeExporter", ["QuakeExporter"]), QuakeExporter)


def test_seed_reproduces_the_maze_shape_and_the_map_contents(tmp_path: Path) -> None:
    first = run_demo(tmp_path, "--seed=11", name="first").with_suffix(".map").read_bytes()
    second = run_demo(tmp_path, "--seed=11", name="second").with_suffix(".map").read_bytes()
    other = run_demo(tmp_path, "--seed=12", name="other").with_suffix(".map").read_bytes()

    assert first == second
    assert first != other
