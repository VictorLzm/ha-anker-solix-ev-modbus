from __future__ import annotations

from homeassistant.components.sensor import (
    RestoreSensor, SensorDeviceClass as Dc, SensorEntity, SensorEntityDescription as D, SensorStateClass as Sc,
)
from homeassistant.const import (
    EntityCategory, UnitOfElectricCurrent as A, UnitOfElectricPotential as V, UnitOfEnergy,
    UnitOfInformation, UnitOfPower as W, UnitOfTemperature, UnitOfTime,
)

from .const import CP_SIGNAL, SESSION_CODES, STATUS
from .entity import AnkerEntity

DIAG = EntityCategory.DIAGNOSTIC
M = Sc.MEASUREMENT


def _power(key: str, on: bool = True) -> D:
    return D(key=key, device_class=Dc.POWER, native_unit_of_measurement=W.WATT, state_class=M,
             entity_registry_enabled_default=on)


SENSORS = (
    D(key="status", device_class=Dc.ENUM, options=list(STATUS.values())),
    _power("power"),
    _power("power_l1", False), _power("power_l2", False), _power("power_l3", False),
    *(D(key=f"current_l{i}", device_class=Dc.CURRENT, native_unit_of_measurement=A.AMPERE,
        state_class=M, entity_registry_enabled_default=i == 1) for i in (1, 2, 3)),
    *(D(key=f"voltage_l{i}", device_class=Dc.VOLTAGE, native_unit_of_measurement=V.VOLT,
        state_class=M, entity_registry_enabled_default=i == 1) for i in (1, 2, 3)),
    _power("max_power_configured"),
    _power("peak_power"),
    D(key="session_energy", device_class=Dc.ENERGY, native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
      suggested_display_precision=2),  # resets each session: the Energy dashboard uses energy_total
    D(key="session_duration", device_class=Dc.DURATION, native_unit_of_measurement=UnitOfTime.SECONDS,
      suggested_unit_of_measurement=UnitOfTime.MINUTES),
    D(key="temperature", device_class=Dc.TEMPERATURE, native_unit_of_measurement=UnitOfTemperature.CELSIUS,
      state_class=M, entity_category=DIAG),
    D(key="cp_signal", device_class=Dc.ENUM, options=list(CP_SIGNAL.values()), entity_category=DIAG),
    D(key="rated_power", device_class=Dc.POWER, native_unit_of_measurement=W.WATT, entity_category=DIAG),
    D(key="modbus_timeout", device_class=Dc.DURATION, native_unit_of_measurement=UnitOfTime.SECONDS,
      entity_category=DIAG),
    D(key="log_size_kb", device_class=Dc.DATA_SIZE, native_unit_of_measurement=UnitOfInformation.KIBIBYTES,
      entity_category=DIAG),
)


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([*(AnkerSensor(entry.runtime_data, d) for d in SENSORS), EnergyTotalSensor(entry.runtime_data)])


class AnkerSensor(AnkerEntity, SensorEntity):
    def __init__(self, coord, description: D) -> None:
        super().__init__(coord, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.coordinator.data.get(self.entity_description.key)


class EnergyTotalSensor(AnkerEntity, RestoreSensor):
    """Energy charged since install, for the Energy dashboard: the charger only counts per session."""

    _attr_device_class = Dc.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = Sc.TOTAL_INCREASING
    _attr_suggested_display_precision = 2

    def __init__(self, coord) -> None:
        super().__init__(coord, "energy_total")
        self._total, self._last, self._was_active = 0.0, None, False

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (old := await self.async_get_last_sensor_data()) and old.native_value is not None:
            self._total = float(old.native_value)
        self._count()

    def _handle_coordinator_update(self) -> None:
        self._count()
        super()._handle_coordinator_update()

    def _count(self) -> None:
        # shortcut: energy charged while HA is down is not counted (never double-counted); fine for a home charger.
        d = self.coordinator.data
        energy, active = d["session_energy"], d["status_code"] in SESSION_CODES
        if active or self._was_active or self._last is None:  # idle readings are ignored: they may jump back
            if self._last is None:
                self._last = energy
            elif energy >= self._last:
                self._total, self._last = self._total + energy - self._last, energy
            elif not self._was_active or energy > 0:  # a new session from 0, or the counter restarted mid-session
                self._total, self._last = self._total + energy, energy
            # 0 mid-session (incl. pauses): a bad reading, ignored so it is never counted twice
        self._was_active = active

    @property
    def native_value(self) -> float:
        return round(self._total, 3)
