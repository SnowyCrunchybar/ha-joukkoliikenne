"""Data update coordinator for Joukkoliikenne."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import JoukkoliikenneApi, JoukkoliikenneApiError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN


class JoukkoliikenneCoordinator(DataUpdateCoordinator[dict[str, dict]]):
    """Fetch GTFS-Realtime vehicle positions on a schedule."""

    def __init__(self, hass: HomeAssistant, api: JoukkoliikenneApi) -> None:
        self.api = api
        super().__init__(
            hass,
            logger=logging.getLogger(__name__),
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )

    async def _async_update_data(self) -> dict[str, dict]:
        try:
            return await self.api.async_get_vehicles()
        except JoukkoliikenneApiError as err:
            raise UpdateFailed(str(err)) from err
