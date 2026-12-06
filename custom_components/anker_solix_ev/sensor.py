from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass as Dc, SensorEntity, SensorEntityDescription as D, SensorStateClass as Sc,
)
from homeassistant.const import (
    EntityCategory, UnitOfElectricCurrent as A, UnitOfElectricPotential as V, UnitOfEnergy,
    UnitOfInformation, UnitOfPower as W, UnitOfTemperature, UnitOfTime,
)

from .const import CP_SIGNAL, STATUS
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
      state_class=Sc.TOTAL, suggested_display_precision=2),  # resets each session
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
    async_add_entities(AnkerSensor(entry.runtime_data, d) for d in SENSORS)


class AnkerSensor(AnkerEntity, SensorEntity):
    def __init__(self, coord, description: D) -> None:
        super().__init__(coord, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.coordinator.data.get(self.entity_description.key)
