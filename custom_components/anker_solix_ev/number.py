"""Two views of the same charger setpoint (register 21001): amps, and the matching kW.

Changing either one writes the register; the next poll moves both.
"""
from __future__ import annotations

import math

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfElectricCurrent, UnitOfPower

from .const import CONF_MAX_CURRENT, MIN_CURRENT, NOMINAL_VOLTAGE, REG_MAX_CURRENT
from .entity import AnkerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coord = entry.runtime_data
    async_add_entities([MaxCurrent(coord), MaxPower(coord)])


class MaxCurrent(AnkerEntity, NumberEntity):
    """Charging current limit in A, the charger's own unit; never above the user's limit."""

    _attr_device_class = NumberDeviceClass.CURRENT
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
    _attr_native_min_value = MIN_CURRENT
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coord, key: str = "max_current") -> None:
        super().__init__(coord, key)
        self.limit = coord.opts[CONF_MAX_CURRENT]
        self._attr_native_max_value = self.limit

    @property
    def native_value(self) -> float:
        return self.coordinator.data["current_setpoint"]

    async def _write_amps(self, amps: float) -> None:
        amps = min(max(amps, MIN_CURRENT), self.limit)
        await self.coordinator.async_write(REG_MAX_CURRENT, round(amps * 10))
        data = self.coordinator.data  # move both fields now; the next poll confirms
        data["current_setpoint"] = amps
        data["max_power_configured"] = round(amps * NOMINAL_VOLTAGE * data["phases"])
        self.coordinator.async_update_listeners()
        await self.coordinator.async_request_refresh()

    async def async_set_native_value(self, value: float) -> None:
        await self._write_amps(value)


class MaxPower(MaxCurrent):
    """The same limit shown in kW (A x 230 V x phases); setting it rounds DOWN to whole amps."""

    _attr_device_class = NumberDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
    _attr_native_step = 0.01
    _attr_mode = NumberMode.BOX

    def __init__(self, coord) -> None:
        super().__init__(coord, "max_power")
        # Bounds on the 0.1 kW grid so round entries (3.7) are accepted; the amps clamp still applies.
        self._attr_native_min_value = math.floor(self._kw(MIN_CURRENT) * 10) / 10
        self._attr_native_max_value = math.ceil(self._kw(self.limit) * 10) / 10

    def _kw(self, amps: float) -> float:
        return round(amps * NOMINAL_VOLTAGE * self.coordinator.data["phases"] / 1000, 2)

    @property
    def native_value(self) -> float:
        return self._kw(self.coordinator.data["current_setpoint"])

    async def async_set_native_value(self, value: float) -> None:
        per_amp = NOMINAL_VOLTAGE * self.coordinator.data["phases"] / 1000
        await self._write_amps(math.floor(value / per_amp + 1e-9))  # never above the requested power, except the 6 A floor
