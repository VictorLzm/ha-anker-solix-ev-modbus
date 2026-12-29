"""'Car connected', read from the control pilot signal."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .entity import AnkerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([CarConnected(entry.runtime_data)])


class CarConnected(AnkerEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PLUG

    def __init__(self, coord) -> None:
        super().__init__(coord, "car_connected")

    @property
    def is_on(self) -> bool | None:
        signal = self.coordinator.data["cp_signal"] or ""
        if signal.startswith("a_"):
            return False
        return True if signal.startswith(("b", "c", "d")) else None  # faults (E, F): the car may or may not be there
