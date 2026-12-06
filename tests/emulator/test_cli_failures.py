"""User-visible failures during emulator startup."""

import errno
import json
import os
import socket
from datetime import date

import pytest

from genesis_wp.emulator import climate
from genesis_wp.emulator.cli import main

pytestmark = pytest.mark.emulator


def test_emulator_reports_occupied_control_port(capsys):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]

        assert main(["--host", "127.0.0.1", "--port", "0", "--control-port", str(port)]) == 1

    captured = capsys.readouterr()
    assert "error:" in captured.err
    assert os.strerror(errno.EADDRINUSE).lower() in captured.err.lower()
    assert "control channel on" not in captured.out


@pytest.mark.parametrize(
    ("values", "error"),
    [
        ([[0.0] * 24] * 11, "needs 12 x 24 values"),
        ([["invalid"] * 24] + [[0.0] * 24] * 11, "malformed climate profile"),
    ],
)
def test_emulator_refuses_invalid_climate_profile(tmp_path, capsys, values, error):
    path = tmp_path / "climate.json"
    profile = climate.ClimateProfile(
        "month", date(2025, 1, 1), date(2025, 12, 31), 0.0, 0.0, "UTC",
        climate.SOURCE, climate.LICENSE, ((0.0,) * 24,) * 12,
    ).to_dict()
    profile["values"] = values
    path.write_text(json.dumps(profile), encoding="utf-8")

    assert main(["--climate", str(path), "--dynamics", "--port", "0"]) == 2
    captured = capsys.readouterr()
    assert error in captured.err
    assert not captured.out
