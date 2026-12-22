import struct
import sys
from collections.abc import Iterator, Sequence
from itertools import accumulate
from pathlib import Path
from typing import BinaryIO, NamedTuple


ID1_FOLDER_NAME = "id1"
PAK_PREFIX = "pak"
PAK_SUFFIX = ".pak"
BSP_SUFFIX = ".bsp"
NAME_ENCODING = "latin-1"
NUL = b"\0"

PAK_MAGIC = b"PACK"
PAK_HEADER = struct.Struct("<4sii")
PAK_ENTRY = struct.Struct("<56sii")

BSP_VERSION = struct.Struct("<i")
BSP_LUMP = struct.Struct("<ii")
BSP_LUMP_COUNT = 15
BSP_MIPTEX_LUMP_INDEX = 2
BSP_HEADER_SIZE = BSP_VERSION.size + BSP_LUMP_COUNT * BSP_LUMP.size
BSP_SUPPORTED_VERSIONS = frozenset({BSP_VERSION.pack(29), b"BSP2", b"2PSB"})

MIPTEX_COUNT = struct.Struct("<i")
MIPTEX_OFFSET_SIZE = 4
MIPTEX_HEADER = struct.Struct("<16sII4I")
MIP_LEVELS = 4

WAD_MAGIC = b"WAD2"
WAD_HEADER = struct.Struct("<4sii")
WAD_ENTRY = struct.Struct("<iiiBB2x16s")
WAD_TYPE_MIPTEX = 0x44
WAD_NO_COMPRESSION = 0

EXPECTED_ARGUMENTS = 2
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
USAGE = "Usage: python3 tools/quake/texture_extractor.py <quake_path> <output_wad_path>"


class PakEntry(NamedTuple):
    name: str
    offset: int
    size: int


class Texture(NamedTuple):
    name: str
    width: int
    height: int
    mips: tuple[bytes, ...]


class Extraction(NamedTuple):
    textures: tuple[Texture, ...]
    bsp_count: int


def find_pak_paths(quake_path: Path) -> tuple[Path, ...]:
    """Returns the pak files of the id1 folder, sorted by name. Folder and file names match in any letter case."""
    id1_path = _find_id1_path(quake_path)
    pak_paths = sorted(
        (path for path in id1_path.iterdir() if _is_pak_name(path.name) and path.is_file()),
        key=lambda path: path.name.lower(),
    )

    if not pak_paths:
        raise FileNotFoundError("No {}*{} file found in '{}'".format(PAK_PREFIX, PAK_SUFFIX, id1_path))

    return tuple(pak_paths)


def _find_id1_path(quake_path: Path) -> Path:
    if not quake_path.is_dir():
        raise FileNotFoundError("Quake folder '{}' not found".format(quake_path))

    id1_paths = sorted(
        path for path in quake_path.iterdir() if path.name.lower() == ID1_FOLDER_NAME and path.is_dir()
    )

    if not id1_paths:
        raise FileNotFoundError("No '{}' folder found in '{}'".format(ID1_FOLDER_NAME, quake_path))

    return id1_paths[0]


def _is_pak_name(name: str) -> bool:
    lowercase_name = name.lower()

    return lowercase_name.startswith(PAK_PREFIX) and lowercase_name.endswith(PAK_SUFFIX)


def read_pak_directory(pak_file: BinaryIO) -> tuple[PakEntry, ...]:
    header = pak_file.read(PAK_HEADER.size)

    if len(header) < PAK_HEADER.size or not header.startswith(PAK_MAGIC):
        raise ValueError("'{}' is not a PAK archive".format(pak_file.name))

    _, directory_offset, directory_length = PAK_HEADER.unpack(header)
    pak_file.seek(directory_offset)
    directory = pak_file.read(directory_length)
    complete_length = len(directory) - len(directory) % PAK_ENTRY.size

    return tuple(
        PakEntry(_decode_name(raw_name), offset, size)
        for raw_name, offset, size in PAK_ENTRY.iter_unpack(directory[:complete_length])
    )


def _decode_name(raw_name: bytes) -> str:
    return raw_name.split(NUL, maxsplit=1)[0].decode(NAME_ENCODING)


def read_pak_entry(pak_file: BinaryIO, entry: PakEntry) -> bytes:
    pak_file.seek(entry.offset)

    return pak_file.read(entry.size)


def iterate_pak_bsp_textures(pak_path: Path) -> Iterator[tuple[Texture, ...]]:
    """Yields the textures of each supported bsp file of the pak, one bsp file in memory at a time."""
    with pak_path.open("rb") as pak_file:
        bsp_entries = [entry for entry in read_pak_directory(pak_file) if entry.name.lower().endswith(BSP_SUFFIX)]

        for entry in bsp_entries:
            textures = parse_bsp_textures(read_pak_entry(pak_file, entry))

            if textures is not None:
                yield textures


def parse_bsp_textures(bsp_data: bytes) -> tuple[Texture, ...] | None:
    """Returns the embedded textures, or None when the data is not a supported BSP file."""
    if len(bsp_data) < BSP_HEADER_SIZE or bsp_data[:BSP_VERSION.size] not in BSP_SUPPORTED_VERSIONS:
        return None

    lump = _read_miptex_lump(bsp_data)
    textures = (_parse_miptex(lump, offset) for offset in _read_miptex_offsets(lump))

    return tuple(texture for texture in textures if texture is not None)


def _read_miptex_lump(bsp_data: bytes) -> bytes:
    lump_position = BSP_VERSION.size + BSP_MIPTEX_LUMP_INDEX * BSP_LUMP.size
    offset, length = BSP_LUMP.unpack_from(bsp_data, lump_position)

    if offset < 0 or length < 0:
        return b""

    return bsp_data[offset:offset + length]


def _read_miptex_offsets(lump: bytes) -> tuple[int, ...]:
    if len(lump) < MIPTEX_COUNT.size:
        return ()

    count = MIPTEX_COUNT.unpack_from(lump)[0]

    if count < 0 or MIPTEX_COUNT.size + count * MIPTEX_OFFSET_SIZE > len(lump):
        return ()

    return struct.unpack_from("<{}i".format(count), lump, MIPTEX_COUNT.size)


def _parse_miptex(lump: bytes, offset: int) -> Texture | None:
    if offset < 0 or offset + MIPTEX_HEADER.size > len(lump):
        return None

    raw_name, width, height, *mip_offsets = MIPTEX_HEADER.unpack_from(lump, offset)

    if width == 0 or height == 0 or 0 in mip_offsets:
        return None

    sizes = _mip_sizes(width, height)
    mips = tuple(lump[offset + mip_offset:offset + mip_offset + size] for mip_offset, size in zip(mip_offsets, sizes))

    if any(len(mip) != size for mip, size in zip(mips, sizes)):
        return None

    return Texture(_decode_name(raw_name), width, height, mips)


def _mip_sizes(width: int, height: int) -> tuple[int, ...]:
    return tuple((width >> level) * (height >> level) for level in range(MIP_LEVELS))


def extract_textures(pak_paths: Sequence[Path]) -> Extraction:
    """Collects the textures of all the paks. Names are unique in lowercase, the first texture found wins."""
    unique_textures: dict[str, Texture] = {}
    bsp_count = 0

    for pak_path in pak_paths:
        for textures in iterate_pak_bsp_textures(pak_path):
            bsp_count += 1

            for texture in textures:
                unique_textures.setdefault(texture.name.lower(), texture)

    return Extraction(tuple(unique_textures.values()), bsp_count)


def build_wad(textures: Sequence[Texture]) -> bytes:
    lumps = [_build_miptex(texture) for texture in textures]
    positions = list(accumulate((len(lump) for lump in lumps), initial=WAD_HEADER.size))
    header = WAD_HEADER.pack(WAD_MAGIC, len(lumps), positions[-1])
    directory = [
        _build_wad_entry(texture, position, len(lump))
        for texture, position, lump in zip(textures, positions, lumps)
    ]

    return b"".join([header, *lumps, *directory])


def _build_miptex(texture: Texture) -> bytes:
    mip_offsets = accumulate((len(mip) for mip in texture.mips[:-1]), initial=MIPTEX_HEADER.size)
    header = MIPTEX_HEADER.pack(texture.name.encode(NAME_ENCODING), texture.width, texture.height, *mip_offsets)

    return header + b"".join(texture.mips)


def _build_wad_entry(texture: Texture, position: int, size: int) -> bytes:
    return WAD_ENTRY.pack(
        position, size, size, WAD_TYPE_MIPTEX, WAD_NO_COMPRESSION, texture.name.encode(NAME_ENCODING)
    )


def write_wad(quake_path: Path, wad_path: Path) -> str:
    """Writes the WAD file and returns the summary of the work done."""
    pak_paths = find_pak_paths(quake_path)
    extraction = extract_textures(pak_paths)

    wad_path.parent.mkdir(parents=True, exist_ok=True)
    wad_path.write_bytes(build_wad(extraction.textures))

    return "\n".join([
        "Paks read: {}".format(len(pak_paths)),
        "BSP files read: {}".format(extraction.bsp_count),
        "Textures written: {}".format(len(extraction.textures)),
        "Output: {}".format(wad_path),
    ])


def main(arguments: Sequence[str]) -> int:
    if len(arguments) != EXPECTED_ARGUMENTS:
        print(USAGE, file=sys.stderr)
        return EXIT_USAGE

    try:
        summary = write_wad(Path(arguments[0]), Path(arguments[1]))
    except (FileNotFoundError, ValueError) as error:
        print("Error: {}".format(error), file=sys.stderr)
        return EXIT_ERROR

    print(summary)

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
