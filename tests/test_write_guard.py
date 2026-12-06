"""The opt-in write guard: per-register enablement and flash-wear limits (pythermiagenesis17).

Write paths run only against the emulator or the mock unit, never the real device.
"""

from __future__ import annotations

import pytest
from modbus_connection import ModbusConnectionError

from genesis_wp import (
    GenesisReadOnlyError, GenesisWriteLimitError, GenesisWriteNotEnabledError, ThermiaConnectionError, ThermiaGenesis,
    WriteHistory, WritePolicy,
)
from genesis_wp import write_guard
from genesis_wp.const import (
    ATTR_COIL_ENABLE_TAP_WATER,
    ATTR_HOLDING_COMFORT_WHEEL_SETTING,
    ATTR_HOLDING_START_TEMPERATURE_TAP_WATER,
    ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER,
    ATTR_HOLDING_TWC_MIX_VALVE_SET_POINT,
    ATTR_INPUT_OUTDOOR_TEMPERATURE,
    KEY_ADDRESS,
    KEY_REG_TYPE,
    KEY_SOURCE,
    REG_HOLDING,
    REGISTERS,
    SOURCE_MODEL_DOC,
)
from genesis_wp.emulator.profile import HOLDING_REGISTERS
from genesis_wp.write_guard import RECOMMENDED_WRITABLE_REGISTERS

from .harness import PROFILE_615, WPE_I_KIND, emulator_client

pytestmark = pytest.mark.writes

ROOM = ATTR_HOLDING_COMFORT_WHEEL_SETTING
HOT_WATER_START = ATTR_HOLDING_START_TEMPERATURE_TAP_WATER
HOT_WATER_STOP = ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(write_guard, "_monotonic", lambda: now[0])
    return now


def _guarded(unit, registers=(ROOM, HOT_WATER_START), **policy):
    client = ThermiaGenesis(
        unit=unit, kind=WPE_I_KIND, delay=0, read_only=False,
        writable_registers=registers, write_policy=WritePolicy(**policy) if policy else None,
    )
    client.data = {HOT_WATER_STOP: 55.0}  # the hot water start limit needs a known stop temperature
    return client


def _sent(unit):
    writes = []
    unit.on_write(writes.append)
    return writes


async def test_enabled_register_is_written(mock_modbus_unit, clock):
    writes = _sent(mock_modbus_unit)
    client = _guarded(mock_modbus_unit)
    assert await client.async_set(ROOM, 21.5) == 21.5
    assert [(w.function_code, w.address, list(w.values)) for w in writes] == [(6, REGISTERS[ROOM][KEY_ADDRESS], [2150])]
    assert client.writable_registers == {ROOM, HOT_WATER_START}
    assert client.writes_remaining == WritePolicy().max_writes_per_day - 1


async def test_register_not_enabled_is_refused_before_any_request(mock_modbus_unit, clock):
    writes = _sent(mock_modbus_unit)
    with pytest.raises(GenesisWriteNotEnabledError) as info:
        await _guarded(mock_modbus_unit).async_set(ATTR_COIL_ENABLE_TAP_WATER, 1)
    assert isinstance(info.value, GenesisReadOnlyError)
    assert writes == [] and mock_modbus_unit.read_events == []


async def test_not_enabled_wins_over_an_invalid_value(mock_modbus_unit, clock):
    with pytest.raises(GenesisWriteNotEnabledError):
        await _guarded(mock_modbus_unit, registers=[HOT_WATER_START]).async_set(ROOM, 1.153)


async def test_value_the_heat_pump_already_holds_is_not_written(mock_modbus_unit, clock):
    mock_modbus_unit.load_raw({"holding": {REGISTERS[ROOM][KEY_ADDRESS]: 2100}})
    client = _guarded(mock_modbus_unit)
    await client.async_update(only_registers=[ROOM])
    writes = _sent(mock_modbus_unit)
    assert await client.async_set(ROOM, 21.0) == 21.0
    assert writes == []
    assert client.writes_remaining == WritePolicy().max_writes_per_day


async def test_repeated_value_without_a_read_in_between_is_written_once(mock_modbus_unit, clock):
    writes = _sent(mock_modbus_unit)
    client = _guarded(mock_modbus_unit)
    await client.async_set(ROOM, 22.0)
    clock[0] += 1
    await client.async_set(ROOM, 22.0)
    assert len(writes) == 1


async def test_a_read_after_the_write_decides_again(mock_modbus_unit, clock):
    """The display may have changed the value since our write; the fresh read wins."""
    writes = _sent(mock_modbus_unit)
    client = _guarded(mock_modbus_unit, min_interval_s=0)
    await client.async_set(ROOM, 22.0)
    mock_modbus_unit.load_raw({"holding": {REGISTERS[ROOM][KEY_ADDRESS]: 2000}})
    await client.async_update(only_registers=[ROOM])
    await client.async_set(ROOM, 22.0)
    assert len(writes) == 2


async def test_restoring_the_read_value_after_a_write_is_sent(mock_modbus_unit, clock):
    """The confirmed write is newer than the cached read, so the older read value is not 'already held'."""
    mock_modbus_unit.load_raw({"holding": {REGISTERS[ROOM][KEY_ADDRESS]: 2100}})
    client = _guarded(mock_modbus_unit, min_interval_s=0)
    await client.async_update(only_registers=[ROOM])
    writes = _sent(mock_modbus_unit)
    await client.async_set(ROOM, 22.0)
    await client.async_set(ROOM, 21.0)
    assert [list(w.values) for w in writes] == [[2200], [2100]]


async def test_failed_write_counts_but_is_not_treated_as_applied(mock_modbus_unit, clock):
    address = REGISTERS[ROOM][KEY_ADDRESS]
    mock_modbus_unit.fail_write(address, ModbusConnectionError("lost link"))
    client = _guarded(mock_modbus_unit, min_interval_s=60)
    with pytest.raises(ThermiaConnectionError):
        await client.async_set(ROOM, 22.0)
    assert client.writes_remaining == WritePolicy().max_writes_per_day - 1
    with pytest.raises(GenesisWriteLimitError):  # the failed attempt still holds the interval
        await client.async_set(ROOM, 22.0)
    mock_modbus_unit.fail_write(address, None)
    clock[0] += 60
    writes = _sent(mock_modbus_unit)
    await client.async_set(ROOM, 22.0)
    assert [list(w.values) for w in writes] == [[2200]]
    assert client.writes_remaining == WritePolicy().max_writes_per_day - 2


async def test_failed_write_invalidates_the_older_read(mock_modbus_unit, clock):
    address = REGISTERS[ROOM][KEY_ADDRESS]
    mock_modbus_unit.load_raw({"holding": {address: 2100}})
    client = _guarded(mock_modbus_unit, min_interval_s=0)
    await client.async_update(only_registers=[ROOM])
    mock_modbus_unit.fail_write(address, ModbusConnectionError("acknowledgment lost"))
    with pytest.raises(ThermiaConnectionError):
        await client.async_set(ROOM, 22.0)
    mock_modbus_unit.fail_write(address, None)
    writes = _sent(mock_modbus_unit)
    await client.async_set(ROOM, 21.0)
    assert [list(w.values) for w in writes] == [[2100]]
    await client.async_set(ROOM, 21.0)
    assert len(writes) == 1
    assert client.writes_remaining == WritePolicy().max_writes_per_day - 2


async def test_fresh_read_after_failed_write_can_skip_again(mock_modbus_unit, clock):
    address = REGISTERS[ROOM][KEY_ADDRESS]
    mock_modbus_unit.load_raw({"holding": {address: 2100}})
    client = _guarded(mock_modbus_unit, min_interval_s=0)
    mock_modbus_unit.fail_write(address, ModbusConnectionError("acknowledgment lost"))
    with pytest.raises(ThermiaConnectionError):
        await client.async_set(ROOM, 22.0)
    mock_modbus_unit.fail_write(address, None)
    await client.async_update(only_registers=[ROOM])
    writes = _sent(mock_modbus_unit)
    await client.async_set(ROOM, 21.0)
    assert writes == []
    assert client.writes_remaining == WritePolicy().max_writes_per_day - 1


async def test_same_register_within_the_interval_is_refused(mock_modbus_unit, clock):
    writes = _sent(mock_modbus_unit)
    client = _guarded(mock_modbus_unit, min_interval_s=60)
    await client.async_set(ROOM, 21.0)
    clock[0] += 59
    with pytest.raises(GenesisWriteLimitError):
        await client.async_set(ROOM, 21.5)
    await client.async_set(HOT_WATER_START, 45.0)  # the interval is per register
    clock[0] += 1
    await client.async_set(ROOM, 21.5)
    assert len(writes) == 3


async def test_daily_budget_counts_all_registers_over_a_rolling_day(mock_modbus_unit, clock):
    writes = _sent(mock_modbus_unit)
    client = _guarded(mock_modbus_unit, min_interval_s=0, max_writes_per_day=2)
    await client.async_set(ROOM, 21.0)
    await client.async_set(HOT_WATER_START, 45.0)
    assert client.writes_remaining == 0
    with pytest.raises(GenesisWriteLimitError):
        await client.async_set(ROOM, 21.5)
    clock[0] += write_guard.DAY_S
    assert client.writes_remaining == 2
    await client.async_set(ROOM, 21.5)
    assert len(writes) == 3


async def test_skip_unchanged_can_be_switched_off(mock_modbus_unit, clock):
    writes = _sent(mock_modbus_unit)
    client = _guarded(mock_modbus_unit, min_interval_s=0, skip_unchanged=False)
    await client.async_set(ROOM, 22.0)
    await client.async_set(ROOM, 22.0)
    assert len(writes) == 2


def test_policy_requires_an_explicit_writable_register_allowlist(mock_modbus_unit):
    with pytest.raises(ValueError, match="writable_registers"):
        ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, delay=0, read_only=False,
                       write_policy=WritePolicy(max_writes_per_day=1))


async def test_empty_allowlist_refuses_every_register(mock_modbus_unit, clock):
    client = _guarded(mock_modbus_unit, registers=())
    with pytest.raises(GenesisWriteNotEnabledError):
        await client.async_set(ROOM, 21.0)


async def test_shared_history_keeps_counting_in_the_next_client(mock_modbus_unit, clock):
    """A consumer reload builds a new client; handing over the history keeps the limits."""
    writes = _sent(mock_modbus_unit)
    first = _guarded(mock_modbus_unit, max_writes_per_day=2)
    await first.async_set(ROOM, 21.0)
    history = first.write_history
    second = ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, delay=0, read_only=False,
                            writable_registers=[ROOM, HOT_WATER_START],
                            write_policy=WritePolicy(max_writes_per_day=2), write_history=history)
    second.data = {HOT_WATER_STOP: 55.0}
    assert second.write_history is history and second.writes_remaining == 1
    with pytest.raises(GenesisWriteLimitError):
        await second.async_set(ROOM, 21.5)  # interval of the first client's write
    await second.async_set(HOT_WATER_START, 45.0)
    with pytest.raises(GenesisWriteLimitError):
        await second.async_set(HOT_WATER_START, 46.0)
    assert len(writes) == 2


async def test_stricter_policy_on_shared_history_has_no_negative_budget(mock_modbus_unit, clock):
    first = _guarded(mock_modbus_unit)
    await first.async_set(ROOM, 21.0)
    await first.async_set(HOT_WATER_START, 45.0)
    second = ThermiaGenesis(
        unit=mock_modbus_unit, kind=WPE_I_KIND, delay=0, read_only=False,
        writable_registers=[ROOM], write_policy=WritePolicy(max_writes_per_day=1),
        write_history=first.write_history,
    )
    assert second.writes_remaining == 0
    with pytest.raises(GenesisWriteLimitError):
        await second.async_set(ROOM, 22.0)


def test_client_without_guard_keeps_the_upstream_behavior(mock_modbus_unit):
    client = ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, read_only=False)
    assert (client.writable_registers, client.write_policy, client.writes_remaining) == (None, None, None)
    assert client.write_history is None


@pytest.mark.parametrize("options", [
    {"read_only": False, "write_history": WriteHistory()},  # no guard to attach it to
    {"read_only": True, "writable_registers": [ROOM], "write_history": WriteHistory()},
    {"read_only": False, "writable_registers": [ROOM], "write_history": {"sent": []}},
])
def test_invalid_write_history_is_refused(mock_modbus_unit, options):
    with pytest.raises(ValueError):
        ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, **options)


@pytest.mark.parametrize("options", [
    {"writable_registers": [ROOM]},
    {"write_policy": WritePolicy()},
])
def test_guard_needs_the_global_opt_in(mock_modbus_unit, options):
    with pytest.raises(ValueError):
        ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, **options)


@pytest.mark.parametrize("registers", [
    ROOM,  # a string, not a collection
    42,
    [ROOM, 42],
    [[ROOM]],
    ["no_such_register"],
    [ATTR_HOLDING_TWC_MIX_VALVE_SET_POINT],  # not defined for the WPE-I
    [ATTR_INPUT_OUTDOOR_TEMPERATURE],  # input registers cannot be written
])
def test_invalid_writable_registers_are_refused(mock_modbus_unit, registers):
    with pytest.raises(ValueError):
        ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, read_only=False, writable_registers=registers)


@pytest.mark.parametrize("policy", [
    {"min_interval_s": -1}, {"min_interval_s": float("nan")}, {"min_interval_s": True},
    {"max_writes_per_day": 0}, {"max_writes_per_day": 1.5}, {"max_writes_per_day": True},
    {"skip_unchanged": "false"}, {"skip_unchanged": 0}, {"skip_unchanged": None},
])
def test_invalid_policy_is_refused(policy):
    with pytest.raises(ValueError):
        WritePolicy(**policy)


def test_write_policy_must_be_a_write_policy(mock_modbus_unit):
    with pytest.raises(ValueError):
        ThermiaGenesis(unit=mock_modbus_unit, kind=WPE_I_KIND, read_only=False, write_policy={"max_writes_per_day": 1})


def test_recommended_registers_are_documented_wpe_i_holdings():
    assert RECOMMENDED_WRITABLE_REGISTERS[WPE_I_KIND] == {ROOM, HOT_WATER_START, ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER}
    for name in RECOMMENDED_WRITABLE_REGISTERS[WPE_I_KIND]:
        meta = REGISTERS[name]
        assert meta[WPE_I_KIND] and meta[KEY_REG_TYPE] == REG_HOLDING
        assert meta[KEY_SOURCE][WPE_I_KIND] == SOURCE_MODEL_DOC


async def test_emulator_receives_each_recommended_setting_once(start_emulator, clock):
    emu = await start_emulator(PROFILE_615)
    client = emulator_client(emu.host, port=emu.port, kind=WPE_I_KIND, delay=0, read_only=False,
                             writable_registers=RECOMMENDED_WRITABLE_REGISTERS[WPE_I_KIND])
    try:
        await client.async_update(only_registers=[HOT_WATER_START, HOT_WATER_STOP])  # 40.0 / 57.0 °C
        for name, value in ((ROOM, 21.5), (HOT_WATER_START, 44.0), (ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER, 50.0)):
            await client.async_set(name, value)
            await client.async_set(name, value)  # a repeated call is dropped, not sent
    finally:
        await client.close()
    assert [(w.block, w.address, tuple(w.values)) for w in emu.writes] == [
        (HOLDING_REGISTERS, REGISTERS[ROOM][KEY_ADDRESS], (2150,)),
        (HOLDING_REGISTERS, REGISTERS[HOT_WATER_START][KEY_ADDRESS], (4400,)),
        (HOLDING_REGISTERS, REGISTERS[ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER][KEY_ADDRESS], (5000,)),
    ]
