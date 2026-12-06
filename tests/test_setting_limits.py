"""Setting limits of the WPE-I 07.1 user settings while the write guard is on (pythermiagenesis17).

Write paths run only against the emulator or the mock unit, never the real device.
"""

from __future__ import annotations

import asyncio
import math

import pytest
from modbus_connection import ModbusConnectionError

from genesis_wp import GenesisInvalidWriteError, GenesisWriteRangeError, ThermiaConnectionError, ThermiaGenesis
from genesis_wp import write_guard
from genesis_wp.const import (
    ATTR_HOLDING_COMFORT_WHEEL_SETTING,
    ATTR_HOLDING_START_TEMPERATURE_TAP_WATER,
    ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER,
    ATTR_HOLDING_SET_POINT_HEAT_CURVE_Y_1,
    KEY_ADDRESS,
    REGISTERS,
)
from genesis_wp.emulator.profile import HOLDING_REGISTERS
from genesis_wp.setting_limits import setting_bounds
from genesis_wp.write_guard import RECOMMENDED_WRITABLE_REGISTERS

from .harness import PROFILE_615, WPE_I_KIND, emulator_client

pytestmark = pytest.mark.writes

ROOM = ATTR_HOLDING_COMFORT_WHEEL_SETTING
START = ATTR_HOLDING_START_TEMPERATURE_TAP_WATER
STOP = ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(write_guard, "_monotonic", lambda: now[0])
    return now


def _client(unit, data=None, **options):
    client = ThermiaGenesis(unit=unit, kind=WPE_I_KIND, delay=0, read_only=False,
                            writable_registers=RECOMMENDED_WRITABLE_REGISTERS[WPE_I_KIND], **options)
    client.data = dict(data or {})
    return client


def _sent(unit):
    writes = []
    unit.on_write(writes.append)
    return writes


@pytest.mark.parametrize(("register", "value", "data"), [
    (ROOM, 9.5, {}), (ROOM, 30.5, {}), (ROOM, 21.25, {}),
    (ROOM, math.inf, {}), (ROOM, -math.inf, {}), (ROOM, math.nan, {}),
    (START, 24.5, {STOP: 55.0}), (START, 50.5, {STOP: 55.0}),  # below 25, or less than 5 K below stop
    (STOP, 65.5, {START: 40.0}), (STOP, 44.5, {START: 40.0}), (STOP, 29.5, {START: 20.0}),
    (START, 40.0, {}), (STOP, 50.0, {}),  # partner never read
])
async def test_value_outside_the_limits_is_refused_before_any_request(mock_modbus_unit, clock, register, value, data):
    writes = _sent(mock_modbus_unit)
    client = _client(mock_modbus_unit, data)
    with pytest.raises(GenesisInvalidWriteError) as info:
        await client.async_set(register, value)
    assert isinstance(info.value, GenesisWriteRangeError) or not math.isfinite(value)
    assert writes == [] and client.writes_remaining == 24


@pytest.mark.parametrize(("register", "value", "data"), [
    (ROOM, 10.0, {}), (ROOM, 30.0, {}), (ROOM, 21.5, {}),
    (START, 25.0, {STOP: 55.0}), (START, 50.0, {STOP: 55.0}),
    (STOP, 65.0, {START: 40.0}), (STOP, 45.0, {START: 40.0}),
])
async def test_value_inside_the_limits_is_written(mock_modbus_unit, clock, register, value, data):
    writes = _sent(mock_modbus_unit)
    await _client(mock_modbus_unit, data).async_set(register, value)
    assert [(w.address, list(w.values)) for w in writes] == [(REGISTERS[register][KEY_ADDRESS], [round(value * 100)])]


async def test_confirmed_partner_write_since_the_read_sets_the_limit(mock_modbus_unit, clock):
    client = _client(mock_modbus_unit, {START: 40.0, STOP: 50.0})
    await client.async_set(STOP, 60.0)
    await client.async_set(START, 55.0)  # 5 K below the written stop, not the stale 50 °C read


@pytest.mark.parametrize("boundary", ["connection", "delay"])
async def test_partner_limit_rechecks_after_suspension(mock_modbus_unit, clock, monkeypatch, boundary):
    client = _client(mock_modbus_unit, {START: 40.0, STOP: 55.0})
    mock_modbus_unit.load_raw({"holding": {
        REGISTERS[START][KEY_ADDRESS]: 4000,
        REGISTERS[STOP][KEY_ADDRESS]: 5500,
    }})
    await client.async_update(only_registers=[START, STOP])
    writes = _sent(mock_modbus_unit)
    paused, resume = asyncio.Event(), asyncio.Event()
    original = client._ensure_unit if boundary == "connection" else asyncio.sleep

    async def suspend_write(*args):
        if asyncio.current_task() is write_task:
            paused.set()
            await resume.wait()
        return await original(*args)

    if boundary == "connection":
        monkeypatch.setattr(client, "_ensure_unit", suspend_write)
    else:
        monkeypatch.setattr("genesis_wp.asyncio.sleep", suspend_write)
    write_task = asyncio.create_task(client.async_set(START, 45.0))
    try:
        await asyncio.wait_for(paused.wait(), timeout=2)
        mock_modbus_unit.load_raw({"holding": {
            REGISTERS[START][KEY_ADDRESS]: 4000,
            REGISTERS[STOP][KEY_ADDRESS]: 4900,
        }})
        await client.async_update(only_registers=[START, STOP])
    finally:
        resume.set()
    with pytest.raises(GenesisWriteRangeError):
        await write_task
    assert writes == []


async def test_failed_partner_write_makes_the_partner_unknown(mock_modbus_unit, clock):
    client = _client(mock_modbus_unit, {START: 40.0, STOP: 50.0})
    mock_modbus_unit.fail_write(REGISTERS[STOP][KEY_ADDRESS], ModbusConnectionError("acknowledgment lost"))
    with pytest.raises(ThermiaConnectionError):
        await client.async_set(STOP, 60.0)
    with pytest.raises(GenesisWriteRangeError, match="unknown"):
        await client.async_set(START, 44.0)


async def test_limits_need_the_write_guard(mock_modbus_unit):
    """Without the guard the client keeps the upstream behavior."""
    writes = _sent(mock_modbus_unit)
    client = ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, delay=0, read_only=False)
    await client.async_set(ROOM, 35.0)
    assert len(writes) == 1


async def test_register_without_limits_is_unaffected(mock_modbus_unit, clock):
    client = ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, delay=0, read_only=False,
                            writable_registers=[ATTR_HOLDING_SET_POINT_HEAT_CURVE_Y_1])
    await client.async_set(ATTR_HOLDING_SET_POINT_HEAT_CURVE_Y_1, 70.0)


def test_bounds_for_consumers():
    assert setting_bounds(WPE_I_KIND, ROOM) == (10.0, 30.0)
    assert setting_bounds(WPE_I_KIND, START) == (25.0, 60.0)
    assert setting_bounds(WPE_I_KIND, START, 50.0) == (25.0, 45.0)
    assert setting_bounds(WPE_I_KIND, STOP, 40.0) == (45.0, 65.0)
    assert setting_bounds(WPE_I_KIND, ATTR_HOLDING_SET_POINT_HEAT_CURVE_Y_1) is None


async def test_emulator_refuses_a_hot_water_gap_below_five_kelvin(start_emulator, clock):
    emu = await start_emulator(PROFILE_615)
    client = emulator_client(emu.host, port=emu.port, kind=WPE_I_KIND, delay=0, read_only=False,
                             writable_registers=RECOMMENDED_WRITABLE_REGISTERS[WPE_I_KIND])
    try:
        await client.async_update(only_registers=[START, STOP])  # 40.0 / 57.0 °C
        with pytest.raises(GenesisWriteRangeError):
            await client.async_set(START, 53.0)
        await client.async_set(START, 52.0)
    finally:
        await client.close()
    assert [(w.block, w.address, tuple(w.values)) for w in emu.writes] == [
        (HOLDING_REGISTERS, REGISTERS[START][KEY_ADDRESS], (5200,)),
    ]
