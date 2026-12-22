import subprocess
import sys


SOURCE_FOLDER = "."


def test_ruff_compliance() -> None:
    ruff_binary = subprocess.check_output("which ruff",
                                          shell=True,
                                          stderr=sys.stderr).decode("ascii").replace("\n", "")

    result = subprocess.call("{} check --no-cache {}".format(ruff_binary, SOURCE_FOLDER),
                             shell=True,
                             stdout=sys.stdout,
                             stderr=sys.stderr)
    assert result == 0


def test_ty_compliance() -> None:
    ty_binary = subprocess.check_output("which ty",
                                        shell=True,
                                        stderr=sys.stderr).decode("ascii").replace("\n", "")

    result = subprocess.call("{} check {}".format(ty_binary, SOURCE_FOLDER),
                             shell=True,
                             stdout=sys.stdout,
                             stderr=sys.stderr)
    assert result == 0
