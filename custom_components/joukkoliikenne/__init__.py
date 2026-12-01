"""The Joukkoliikenne integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import JoukkoliikenneApi
from .const import CONF_FEED_URL, DOMAIN, PLATFORMS
from .coordinator import JoukkoliikenneCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Joukkoliikenne from a config entry."""
    api = JoukkoliikenneApi(
        async_get_clientsession(hass),
        entry.data[CONF_FEED_URL],
        entry.data.get(CONF_API_KEY),
    )
    coordinator = JoukkoliikenneCoordinator(hass, api)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Joukkoliikenne config entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    hass.data["joukkoliikenne"].pop(entry.entry_id)
    return True
