"""'Log download link' button: posts a notification with a download link valid for one hour."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.components import persistent_notification
from homeassistant.components.button import ButtonEntity
from homeassistant.components.http.auth import async_sign_path

from .const import DOMAIN
from .entity import AnkerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([OpenLog(entry.runtime_data, entry.entry_id)])


class OpenLog(AnkerEntity, ButtonEntity):
    _attr_icon = "mdi:file-table-outline"
    available = True  # the file is on the HA server: no need for the charger to be online

    def __init__(self, coord, entry_id: str) -> None:
        super().__init__(coord, "open_log")
        self._entry_id = entry_id

    async def async_press(self) -> None:
        path = self.coordinator.log_path
        exists = path is not None and await self.hass.async_add_executor_job(path.exists)
        if exists:
            # Signed for the user who pressed the button (their websocket session), 1 h.
            url = async_sign_path(self.hass, f"/api/{DOMAIN}/log/{self._entry_id}", timedelta(hours=1))
            msg = (f'<a href="{url}" target="_blank">⬇️ Télécharger le journal / Download the log (CSV)</a>\n\n'  # target: else HA opens it in-app
                   f"Lien valable 1 heure / Link valid for 1 hour. Fichier / File : `{path}`")
        else:
            msg = ("Le journal est encore vide : il se remplira selon la périodicité choisie dans les options.\n\n"
                   "The log is still empty: it fills up according to the schedule set in the options.")
        persistent_notification.async_create(
            self.hass, msg, title="Anker SOLIX : journal / log", notification_id=f"{DOMAIN}_{self._entry_id}_log")
