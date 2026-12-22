import subprocess
import sys


SOURCE_FOLDER = "."


def test_flake8_compliance() -> None:
    flake8_binary = subprocess.check_output("which flake8",
                                            shell=True,
                                            stderr=sys.stderr).decode("ascii").replace("\n", "")

    result = subprocess.call("{} {}".format(flake8_binary, SOURCE_FOLDER),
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
