from __future__ import annotations

from homeassistant.components.switch import SwitchEntity

from .const import REG_COMMAND
from .entity import AnkerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([Charging(entry.runtime_data)])


class Charging(AnkerEntity, SwitchEntity):
    """Start/stop. 21000 always reads 0, so the state comes from the charging status."""

    def __init__(self, coord) -> None:
        super().__init__(coord, "charging")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data["status"] == "charging"

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_write(REG_COMMAND, 1)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_write(REG_COMMAND, 2)
        await self.coordinator.async_request_refresh()
