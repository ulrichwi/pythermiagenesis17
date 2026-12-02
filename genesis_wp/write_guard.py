"""Opt-in write guard: per-register enablement and flash-wear limits.

Added in the ulrichwi/pythermiagenesis17 fork on top of genesis-wp's read-only client.
The controller stores settings in non-volatile memory, which survives only a limited
number of write cycles. The guard therefore never lets a caller write a register it did
not enable, skips a write whose value the heat pump already holds, and caps how often a
register, and the client in total, may be written. It does no Modbus I/O itself; the
client asks it before each write and raises the matching library exception.
"""

from __future__ import annotations

import logging
import math
import time
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass

from .const import (
    ATTR_HOLDING_COMFORT_WHEEL_SETTING,
    ATTR_HOLDING_START_TEMPERATURE_TAP_WATER,
    ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER,
    KEY_DATATYPE,
    KEY_REG_TYPE,
    KEY_SCALE,
    MODEL_STIEBEL_WPE_I_071,
    REG_COIL,
    REG_HOLDING,
    REGISTERS,
    TYPE_INT,
)
from .setting_limits import check_value, setting_limit

_LOGGER = logging.getLogger(__name__)

# Indirection so tests can drive the clock.
_monotonic = time.monotonic

DAY_S = 24 * 60 * 60

#: Settings a user typically changes by hand, per model: room set point (holding 5) and
#: hot water start/stop temperature (holding 22, 23), all listed in Stiebel's WPE-I Modbus
#: document. A consumer may offer these for writing; nothing is writable until enabled.
RECOMMENDED_WRITABLE_REGISTERS = {
    MODEL_STIEBEL_WPE_I_071: frozenset({
        ATTR_HOLDING_COMFORT_WHEEL_SETTING,
        ATTR_HOLDING_START_TEMPERATURE_TAP_WATER,
        ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER,
    }),
}


@dataclass(frozen=True)
class WritePolicy:
    """Limits for writes that reach the heat pump.

    ``min_interval_s`` is the shortest time between two writes of the same register,
    ``max_writes_per_day`` caps all writes of the client in any rolling 24 hours, and
    ``skip_unchanged`` drops a write whose value the heat pump already holds.
    """

    min_interval_s: float = 60.0
    max_writes_per_day: int = 24
    skip_unchanged: bool = True

    def __post_init__(self):
        interval = self.min_interval_s
        if isinstance(interval, bool) or not isinstance(interval, (int, float)) or not math.isfinite(interval) or interval < 0:
            raise ValueError(f"min_interval_s must be a finite number >= 0, not {interval!r}")
        budget = self.max_writes_per_day
        if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
            raise ValueError(f"max_writes_per_day must be an integer >= 1, not {budget!r}")
        if not isinstance(self.skip_unchanged, bool):
            raise ValueError(f"skip_unchanged must be a bool, not {self.skip_unchanged!r}")


@dataclass(frozen=True)
class _AppliedWrite:
    payload: int | None  # None until the device acknowledges the write
    raw_cache: dict  # the client's raw-word cache when written; a new read replaces it


class WriteHistory:
    """Write counters of a guard, in memory only.

    Pass the same history to the next client of the same heat pump (``write_history``), for
    example after a Home Assistant config-entry reload, so the limits keep counting. It uses
    the monotonic clock, so it is valid within one process only and is not persisted.
    """

    def __init__(self):
        self.sent: deque[float] = deque()  # times of every attempt sent, for the daily budget
        self.attempted: dict[str, float] = {}  # register -> time of its last attempt, for the interval
        self.applied: dict[str, _AppliedWrite] = {}  # register -> confirmed value or invalidated read


def validate_writable(registers, model) -> frozenset[str] | None:
    """Return the enabled register names, refusing names this model cannot write."""
    if registers is None:
        return None
    if isinstance(registers, str) or not isinstance(registers, Iterable):
        raise ValueError("writable_registers must be a collection of register names")
    names = set()
    for name in registers:
        meta = REGISTERS.get(name) if isinstance(name, str) else None
        if meta is None or not meta[model]:
            raise ValueError(f"{name!r} is not a register of model {model}")
        if meta[KEY_REG_TYPE] not in (REG_COIL, REG_HOLDING):
            raise ValueError(f"{name!r} is a {meta[KEY_REG_TYPE]} register and cannot be written")
        names.add(name)
    return frozenset(names)


class WriteGuard:
    """Decides, without I/O, whether one write may be sent."""

    def __init__(self, registers: frozenset[str] | None, policy: WritePolicy, history: WriteHistory | None = None):
        self.registers = registers
        self.policy = policy
        self.history = history if history is not None else WriteHistory()
        self._sent = self.history.sent

    def not_enabled(self, register) -> str | None:
        """A refusal message when the register was not enabled for writing."""
        if self.registers is None or register in self.registers:
            return None
        return f"refusing to write {register}: not enabled in writable_registers"

    def unchanged(self, register, payload, raw_cache) -> bool:
        """True when the heat pump already holds ``payload``.

        A write attempt invalidates the older read, even if its acknowledgment is lost.
        Only a confirmed value or a fresh read can prove that a write is unnecessary.
        """
        if not self.policy.skip_unchanged:
            return False
        applied = self.history.applied.get(register)
        if applied is not None and applied.raw_cache is raw_cache:
            return applied.payload == int(payload)
        raw = raw_cache.get(register)
        return raw is not None and int(raw) == int(payload)

    def limit(self, register) -> str | None:
        """A refusal message when a write now would exceed the policy."""
        now = _monotonic()
        while self._sent and now - self._sent[0] >= DAY_S:
            self._sent.popleft()
        if len(self._sent) >= self.policy.max_writes_per_day:
            return f"refusing to write {register}: {self.policy.max_writes_per_day} writes in the last 24 h"
        last = self.history.attempted.get(register)
        if last is not None and now - last < self.policy.min_interval_s:
            return f"refusing to write {register}: written {now - last:.0f} s ago, minimum is {self.policy.min_interval_s:.0f} s"
        return None

    def record(self, register, raw_cache) -> None:
        """Count an attempt that is about to be sent; counted even if it is then refused or fails."""
        now = _monotonic()
        self._sent.append(now)
        self.history.attempted[register] = now
        self.history.applied[register] = _AppliedWrite(None, raw_cache)
        _LOGGER.info(
            "Write of %s accepted (%s of %s in 24 h)", register, len(self._sent), self.policy.max_writes_per_day
        )

    def confirm(self, register, payload, raw_cache) -> None:
        """Remember a value the device acknowledged, until the next read replaces ``raw_cache``."""
        self.history.applied[register] = _AppliedWrite(int(payload), raw_cache)

    def out_of_limits(self, model, register, value, data, raw_cache) -> str | None:
        """A refusal message when ``value`` breaks the model's setting limits (setting_limits.py)."""
        limit = setting_limit(model, register)
        if limit is None:
            return None
        partner_value = None if limit.partner is None else self._current(limit.partner, data, raw_cache)
        return check_value(limit, register, value, partner_value)

    def _current(self, register, data, raw_cache) -> float | None:
        """The register's value by a confirmed write since the last read, else by that read; None if unknown."""
        applied = self.history.applied.get(register)
        if applied is not None and applied.raw_cache is raw_cache:
            return None if applied.payload is None else _word_value(register, applied.payload)
        value = data.get(register)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return float(value)

    @property
    def writes_remaining(self) -> int:
        """Writes still allowed in the current rolling 24 hours."""
        now = _monotonic()
        used = sum(1 for at in self._sent if now - at < DAY_S)
        return max(0, self.policy.max_writes_per_day - used)


def _word_value(register, payload) -> float:
    """The value of a holding word the client sent for ``register``."""
    meta = REGISTERS[register]
    word = int(payload)
    if meta[KEY_DATATYPE] == TYPE_INT and word > 0x7FFF:
        word -= 0x10000
    return word / meta[KEY_SCALE]
