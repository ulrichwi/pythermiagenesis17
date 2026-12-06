"""Failure cases for climate profile generation and source archive versioning."""

import pytest

from genesis_wp import _version
from genesis_wp.emulator import climate

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("hourly", "error"),
    [
        ({"time": ["2025-01-01T00:00"]}, "unexpected archive response: missing 'temperature_2m'"),
        ({"time": ["2025-01-01T00:00"], "temperature_2m": []}, "time and temperature_2m differ in length"),
    ],
)
def test_climate_cli_refuses_incomplete_archive_response(tmp_path, monkeypatch, capsys, hourly, error):
    def fetch(latitude, longitude, start, end):
        return {"hourly": hourly}

    monkeypatch.setattr(climate, "fetch_open_meteo", fetch)
    output = tmp_path / "climate.json"

    assert climate.main(["build", "--latitude", "0", "--longitude", "0", "-o", str(output)]) == 1
    assert error in capsys.readouterr().err
    assert not output.exists()


def test_source_archive_without_stamp_uses_zero_build_number(tmp_path):
    (tmp_path / "VERSION").write_text("1.2.3\n", encoding="utf-8")

    assert _version.derive(tmp_path) == "1.2.3.0"


@pytest.mark.parametrize("stamp", ['VERSION = "1.2.3"\n', "# missing version assignment\n"])
def test_source_archive_rejects_malformed_stamp_instead_of_falling_back(tmp_path, stamp):
    (tmp_path / "VERSION").write_text("1.2.3\n", encoding="utf-8")
    package = tmp_path / "genesis_wp"
    package.mkdir()
    (package / "_build_version.py").write_text(stamp, encoding="utf-8")

    with pytest.raises(ValueError, match=r"carries no MAJOR\.MINOR\.PATCH\.BUILD stamp"):
        _version.derive(tmp_path)
