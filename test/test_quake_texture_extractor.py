import struct
from pathlib import Path
from typing import NamedTuple

import pytest

from tools.quake.texture_extractor import main


BSP_VERSION_29 = struct.pack("<i", 29)
BSP_LUMP_COUNT = 15
BSP_MIPTEX_LUMP_INDEX = 2
MIPTEX_HEADER_SIZE = 40
MIP_LEVELS = 4
WAD_HEADER_SIZE = 12
WAD_ENTRY_SIZE = 32
WAD_TYPE_MIPTEX = 0x44
ABSENT_MIPTEX = None
EXIT_OK = 0


class WadTexture(NamedTuple):
    raw_name: bytes
    width: int
    height: int
    mip_offsets: tuple[int, ...]
    mips: tuple[bytes, ...]
    entry_type: int
    compression: int
    disk_size: int
    size: int


def mip_pixels(seed: int, width: int, height: int) -> tuple[bytes, ...]:
    return tuple(
        bytes((seed + level + index) % 256 for index in range((width >> level) * (height >> level)))
        for level in range(MIP_LEVELS)
    )


def build_miptex(raw_name: bytes, width: int, height: int, seed: int = 0, mip_gap: int = 0) -> bytes:
    mips = mip_pixels(seed, width, height)
    offsets = []
    body = b""

    for mip in mips:
        body += b"\xee" * mip_gap
        offsets.append(MIPTEX_HEADER_SIZE + len(body))
        body += mip

    return struct.pack("<16sII4I", raw_name, width, height, *offsets) + body


def build_miptex_lump(miptexes: list[bytes | None]) -> bytes:
    table_size = 4 + 4 * len(miptexes)
    offsets = []
    body = b""

    for miptex in miptexes:
        if miptex is ABSENT_MIPTEX:
            offsets.append(-1)
            continue

        offsets.append(table_size + len(body))
        body += miptex

    return struct.pack("<i{}i".format(len(miptexes)), len(miptexes), *offsets) + body


def build_bsp(miptexes: list[bytes | None], version: bytes = BSP_VERSION_29) -> bytes:
    lump = build_miptex_lump(miptexes)
    header_size = 4 + 8 * BSP_LUMP_COUNT
    padding = b"\xaa" * 7
    lumps = [(0, 0)] * BSP_LUMP_COUNT
    lumps[BSP_MIPTEX_LUMP_INDEX] = (header_size + len(padding), len(lump))

    header = version + b"".join(struct.pack("<ii", offset, length) for offset, length in lumps)

    return header + padding + lump + b"\xbb" * 5


def build_pak(files: dict[str, bytes]) -> bytes:
    header_size = 12
    body = b""
    directory = b""

    for name, data in files.items():
        directory += struct.pack("<56sii", name.encode("ascii"), header_size + len(body), len(data))
        body += data

    return struct.pack("<4sii", b"PACK", header_size + len(body), len(directory)) + body + directory


def parse_wad_texture(wad: bytes, entry_offset: int) -> WadTexture:
    position, disk_size, size, entry_type, compression, _ = struct.unpack_from("<iiiBB2x16s", wad, entry_offset)
    payload = wad[position:position + disk_size]
    raw_name, width, height, *mip_offsets = struct.unpack_from("<16sII4I", payload, 0)
    mips = tuple(
        payload[offset:offset + (width >> level) * (height >> level)]
        for level, offset in enumerate(mip_offsets)
    )

    return WadTexture(raw_name, width, height, tuple(mip_offsets), mips, entry_type, compression, disk_size, size)


def parse_wad(wad: bytes) -> dict[bytes, WadTexture]:
    magic, count, directory_offset = struct.unpack_from("<4sii", wad, 0)

    assert magic == b"WAD2"
    assert len(wad) == directory_offset + count * WAD_ENTRY_SIZE

    textures = {}

    for index in range(count):
        entry_offset = directory_offset + index * WAD_ENTRY_SIZE
        entry_name = wad[entry_offset + 16:entry_offset + WAD_ENTRY_SIZE]
        textures[entry_name.rstrip(b"\0")] = parse_wad_texture(wad, entry_offset)

        assert textures[entry_name.rstrip(b"\0")].raw_name == entry_name

    return textures


def write_quake_folder(quake_path: Path, paks: dict[str, dict[str, bytes]], id1_name: str = "id1") -> Path:
    id1_path = quake_path / id1_name
    id1_path.mkdir(parents=True)

    for pak_name, files in paks.items():
        (id1_path / pak_name).write_bytes(build_pak(files))

    return quake_path


def extract(tmp_path: Path, paks: dict[str, dict[str, bytes]], id1_name: str = "id1") -> dict[bytes, WadTexture]:
    quake_path = write_quake_folder(tmp_path / "quake", paks, id1_name)
    wad_path = tmp_path / "out.wad"

    assert main([str(quake_path), str(wad_path)]) == EXIT_OK

    return parse_wad(wad_path.read_bytes())


def test_round_trip_keeps_names_sizes_and_pixels(tmp_path: Path) -> None:
    bsp = build_bsp([build_miptex(b"*teleport", 64, 32, seed=10), build_miptex(b"+0button", 16, 16, seed=200)])

    textures = extract(tmp_path, {"pak0.pak": {"maps/e1m1.bsp": bsp}})

    assert list(textures.keys()) == [b"*teleport", b"+0button"]
    assert (textures[b"*teleport"].width, textures[b"*teleport"].height) == (64, 32)
    assert textures[b"*teleport"].mips == mip_pixels(10, 64, 32)
    assert [len(mip) for mip in textures[b"*teleport"].mips] == [2048, 512, 128, 32]
    assert (textures[b"+0button"].width, textures[b"+0button"].height) == (16, 16)
    assert textures[b"+0button"].mips == mip_pixels(200, 16, 16)


def test_wad_entries_are_uncompressed_miptex_lumps_stored_back_to_back(tmp_path: Path) -> None:
    bsp = build_bsp([build_miptex(b"first", 16, 16), build_miptex(b"second", 32, 16)])
    quake_path = write_quake_folder(tmp_path / "quake", {"pak0.pak": {"maps/start.bsp": bsp}})
    wad_path = tmp_path / "out.wad"

    main([str(quake_path), str(wad_path)])

    wad = wad_path.read_bytes()
    textures = parse_wad(wad)
    first_size = MIPTEX_HEADER_SIZE + 256 + 64 + 16 + 4
    second_size = MIPTEX_HEADER_SIZE + 512 + 128 + 32 + 8
    _, _, directory_offset = struct.unpack_from("<4sii", wad, 0)

    assert directory_offset == WAD_HEADER_SIZE + first_size + second_size
    assert struct.unpack_from("<i", wad, directory_offset)[0] == WAD_HEADER_SIZE
    assert struct.unpack_from("<i", wad, directory_offset + WAD_ENTRY_SIZE)[0] == WAD_HEADER_SIZE + first_size
    assert [(texture.disk_size, texture.size) for texture in textures.values()] == [
        (first_size, first_size),
        (second_size, second_size),
    ]
    assert all(texture.entry_type == WAD_TYPE_MIPTEX for texture in textures.values())
    assert all(texture.compression == 0 for texture in textures.values())


def test_miptex_is_normalized(tmp_path: Path) -> None:
    miptex = build_miptex(b"wall\0garbage!", 32, 16, seed=7, mip_gap=3)

    textures = extract(tmp_path, {"pak0.pak": {"maps/e1m1.bsp": build_bsp([miptex])}})

    assert list(textures.keys()) == [b"wall"]
    assert textures[b"wall"].raw_name == b"wall" + b"\0" * 12
    assert textures[b"wall"].mip_offsets == (40, 40 + 512, 40 + 512 + 128, 40 + 512 + 128 + 32)
    assert textures[b"wall"].mips == mip_pixels(7, 32, 16)


def test_duplicated_names_are_case_insensitive_and_first_one_wins(tmp_path: Path) -> None:
    first_bsp = build_bsp([build_miptex(b"Brick", 16, 16, seed=1), build_miptex(b"brick", 32, 32, seed=2)])
    second_bsp = build_bsp([build_miptex(b"BRICK", 64, 64, seed=3), build_miptex(b"metal", 16, 16, seed=4)])
    paks = {
        "pak1.pak": {"maps/e2m1.bsp": build_bsp([build_miptex(b"metal", 32, 32, seed=5)])},
        "pak0.pak": {"maps/e1m1.bsp": first_bsp, "maps/e1m2.bsp": second_bsp},
    }

    textures = extract(tmp_path, paks)

    assert list(textures.keys()) == [b"Brick", b"metal"]
    assert textures[b"Brick"].mips == mip_pixels(1, 16, 16)
    assert textures[b"metal"].mips == mip_pixels(4, 16, 16)


def test_absent_and_corrupt_miptexes_are_skipped(tmp_path: Path) -> None:
    zero_mip_offset = bytearray(build_miptex(b"zeromip", 16, 16))
    struct.pack_into("<I", zero_mip_offset, 24 + 4 * 2, 0)
    overrun = bytearray(build_miptex(b"overrun", 16, 16))
    struct.pack_into("<II", overrun, 16, 1024, 1024)
    truncated_header = build_miptex(b"truncated", 16, 16)[:MIPTEX_HEADER_SIZE - 1]
    miptexes = [
        build_miptex(b"good1", 16, 16, seed=1),
        ABSENT_MIPTEX,
        bytes(zero_mip_offset),
        build_miptex(b"good2", 16, 16, seed=2),
        bytes(overrun),
        truncated_header,
    ]

    textures = extract(tmp_path, {"pak0.pak": {"maps/e1m1.bsp": build_bsp(miptexes)}})

    assert list(textures.keys()) == [b"good1", b"good2"]
    assert textures[b"good2"].mips == mip_pixels(2, 16, 16)


def test_miptex_offset_outside_the_lump_is_skipped(tmp_path: Path) -> None:
    bsp = bytearray(build_bsp([build_miptex(b"lost", 16, 16), build_miptex(b"good", 16, 16)]))
    lump_offset = struct.unpack_from("<i", bsp, 4 + 8 * BSP_MIPTEX_LUMP_INDEX)[0]
    struct.pack_into("<i", bsp, lump_offset + 4, 999999)

    textures = extract(tmp_path, {"pak0.pak": {"maps/e1m1.bsp": bytes(bsp)}})

    assert list(textures.keys()) == [b"good"]


def test_only_supported_bsp_entries_are_read(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = {
        "maps/v29.bsp": build_bsp([build_miptex(b"v29", 16, 16)]),
        "maps/bsp2.bsp": build_bsp([build_miptex(b"bsp2", 16, 16)], version=b"BSP2"),
        "maps/2psb.BSP": build_bsp([build_miptex(b"2psb", 16, 16)], version=b"2PSB"),
        "maps/v30.bsp": build_bsp([build_miptex(b"v30", 16, 16)], version=struct.pack("<i", 30)),
        "maps/tiny.bsp": BSP_VERSION_29 + b"\x01\x02",
        "maps/empty.bsp": b"",
        "sound/not_a_map.wav": build_bsp([build_miptex(b"wav", 16, 16)]),
    }

    textures = extract(tmp_path, {"pak0.pak": files})

    assert list(textures.keys()) == [b"v29", b"bsp2", b"2psb"]
    assert "bsp files read: 3" in capsys.readouterr().out.lower()


def test_id1_folder_and_pak_files_are_found_case_insensitively(tmp_path: Path) -> None:
    paks = {
        "PAK1.PAK": {"maps/b.bsp": build_bsp([build_miptex(b"shared", 32, 32), build_miptex(b"second", 16, 16)])},
        "pak0.pak": {"maps/a.bsp": build_bsp([build_miptex(b"shared", 16, 16)])},
    }
    quake_path = write_quake_folder(tmp_path / "quake", paks, id1_name="ID1")
    (quake_path / "ID1" / "pak2.pak.bak").write_bytes(b"not a pak")
    (quake_path / "ID1" / "config.cfg").write_text("bind w +forward", encoding="ascii")
    wad_path = tmp_path / "out.wad"

    assert main([str(quake_path), str(wad_path)]) == EXIT_OK

    textures = parse_wad(wad_path.read_bytes())

    assert list(textures.keys()) == [b"shared", b"second"]
    assert textures[b"shared"].width == 16


def test_summary_reports_counts_and_output_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    paks = {
        "pak0.pak": {
            "maps/a.bsp": build_bsp([build_miptex(b"one", 16, 16), build_miptex(b"two", 16, 16)]),
            "maps/b.bsp": build_bsp([build_miptex(b"two", 16, 16), build_miptex(b"three", 16, 16)]),
        },
        "pak1.pak": {"progs.dat": b"no maps here"},
    }
    quake_path = write_quake_folder(tmp_path / "quake", paks)
    wad_path = tmp_path / "new_folder" / "out.wad"

    assert main([str(quake_path), str(wad_path)]) == EXIT_OK

    output = capsys.readouterr().out.lower()

    assert "paks read: 2" in output
    assert "bsp files read: 2" in output
    assert "textures written: 3" in output
    assert str(wad_path).lower() in output
    assert len(parse_wad(wad_path.read_bytes())) == 3


def test_missing_id1_folder_fails_naming_the_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    quake_path = tmp_path / "quake"
    quake_path.mkdir()
    wad_path = tmp_path / "out.wad"

    assert main([str(quake_path), str(wad_path)]) != EXIT_OK

    assert str(quake_path) in capsys.readouterr().err
    assert not wad_path.exists()


def test_id1_folder_without_pak_files_fails_naming_the_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    quake_path = write_quake_folder(tmp_path / "quake", {})
    (quake_path / "id1" / "config.cfg").write_text("bind w +forward", encoding="ascii")
    wad_path = tmp_path / "out.wad"

    assert main([str(quake_path), str(wad_path)]) != EXIT_OK

    assert str(quake_path / "id1") in capsys.readouterr().err
    assert not wad_path.exists()


def test_invalid_pak_archive_fails_naming_the_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    quake_path = write_quake_folder(tmp_path / "quake", {})
    pak_path = quake_path / "id1" / "pak0.pak"
    pak_path.write_bytes(b"ZIP!" + b"\0" * 20)
    wad_path = tmp_path / "out.wad"

    assert main([str(quake_path), str(wad_path)]) != EXIT_OK

    assert str(pak_path) in capsys.readouterr().err
    assert not wad_path.exists()


def test_wrong_argument_count_fails_with_usage(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["only_one_argument"]) != EXIT_OK

    assert "usage" in capsys.readouterr().err.lower()
