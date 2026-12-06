"""Value limits of the user settings a consumer may write (pythermiagenesis17).

Added in the ulrichwi/pythermiagenesis17 fork. The register map only bounds a value by its
16-bit word; these limits are the ranges the heat pump's own user interface offers. They
apply only while the write guard is on. The limits of the Stiebel Eltron WPE-I 07.1 Plus
are those of the manufacturer's app, as recorded by the plant owner (ulrichwi/thermiagenesis,
branch write-settings-opt-in). A dependent limit needs its partner's current value; when it
is unknown, the write is refused.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .const import (
    ATTR_HOLDING_COMFORT_WHEEL_SETTING,
    ATTR_HOLDING_START_TEMPERATURE_TAP_WATER,
    ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER,
    MODEL_STIEBEL_WPE_I_071,
)

# Largest distance of value / step from an integer still treated as on the step.
_STEP_TOLERANCE = 1e-6


@dataclass(frozen=True)
class SettingLimit:
    """Range and step of one setting; ``below``/``above`` keep it ``gap`` from a partner register."""

    minimum: float
    maximum: float
    step: float
    below: str | None = None  # this setting stays at least ``gap`` below that register
    above: str | None = None  # this setting stays at least ``gap`` above that register
    gap: float = 0.0

    @property
    def partner(self) -> str | None:
        return self.below or self.above

    def bounds(self, partner_value: float | None) -> tuple[float, float]:
        """Lowest and highest allowed value, narrowed by the partner's value when known."""
        lowest, highest = self.minimum, self.maximum
        if partner_value is not None and self.below is not None:
            highest = min(highest, partner_value - self.gap)
        if partner_value is not None and self.above is not None:
            lowest = max(lowest, partner_value + self.gap)
        return lowest, highest


HOT_WATER_GAP = 5.0  # [K]

#: Per model: register -> limits. Only these values pass the write guard for these registers.
SETTING_LIMITS: dict[str, dict[str, SettingLimit]] = {
    MODEL_STIEBEL_WPE_I_071: {
        ATTR_HOLDING_COMFORT_WHEEL_SETTING: SettingLimit(10.0, 30.0, 0.5),
        ATTR_HOLDING_START_TEMPERATURE_TAP_WATER: SettingLimit(
            25.0, 65.0 - HOT_WATER_GAP, 0.5, below=ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER, gap=HOT_WATER_GAP
        ),
        ATTR_HOLDING_STOP_TEMPERATURE_TAP_WATER: SettingLimit(
            30.0, 65.0, 0.5, above=ATTR_HOLDING_START_TEMPERATURE_TAP_WATER, gap=HOT_WATER_GAP
        ),
    },
}


def setting_limit(model, register) -> SettingLimit | None:
    """The limits of ``register`` on ``model``, or ``None`` when the fork defines none."""
    return SETTING_LIMITS.get(model, {}).get(register)


def setting_bounds(model, register, partner_value: float | None = None) -> tuple[float, float] | None:
    """Lowest and highest value a consumer may offer, e.g. as a Home Assistant number's min/max."""
    limit = setting_limit(model, register)
    return None if limit is None else limit.bounds(partner_value)


def check_value(limit: SettingLimit, register, value, partner_value: float | None) -> str | None:
    """A refusal message when ``value`` breaks ``limit``; ``partner_value`` None means unknown."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return f"refusing to write {register}: {value!r} is not a finite number"
    if limit.partner is not None and partner_value is None:
        return f"refusing to write {register}: the current value of {limit.partner} is unknown"
    steps = value / limit.step
    if abs(steps - round(steps)) > _STEP_TOLERANCE:
        return f"refusing to write {register}: {value!r} is not a multiple of {limit.step}"
    lowest, highest = limit.bounds(partner_value)
    if not lowest <= value <= highest:
        return f"refusing to write {register}: {value!r} is outside {lowest}..{highest}"
    return None
