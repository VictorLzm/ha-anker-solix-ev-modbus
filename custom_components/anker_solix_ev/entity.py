from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AnkerCoordinator


class AnkerEntity(CoordinatorEntity[AnkerCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coord: AnkerCoordinator, key: str) -> None:
        super().__init__(coord)
        d = coord.data
        self._attr_translation_key = key
        self._attr_unique_id = f"{d['serial']}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, d["serial"])},
            manufacturer="Anker",
            name="Anker SOLIX EV Charger",
            model=d["model"],
            serial_number=d["serial"],
            sw_version=d["sw_version"],
            hw_version=d["hw_version"],
        )
