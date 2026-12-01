"""The Joukkoliikenne integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import JoukkoliikenneApiClient
from .const import (
    CONF_API_KEY,
    CONF_ENTRY_TYPE,
    CONF_LANG,
    CONF_REGION,
    CONF_TRACK_VEHICLES,
    CONF_WALTTI_CITY,
    CONF_WALTTI_CLIENT_ID,
    CONF_WALTTI_CLIENT_SECRET,
    DOMAIN,
    ENTRY_TYPE_ACCOUNT,
)
from .coordinator import StopUpdateCoordinator, VehicleUpdateCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.DEVICE_TRACKER]


def get_account_entry(hass: HomeAssistant) -> ConfigEntry | None:
    """Find the primary account config entry storing shared API keys."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
            return entry
    return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Joukkoliikenne from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    # Vaihe 1: Tili-merkintä säilöö API-avaimet eikä luo sensoreita
    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
        hass.data[DOMAIN][entry.entry_id] = {"type": ENTRY_TYPE_ACCOUNT}
        return True

    # Vaihe 2: Pysäkkimerkintä lukee ajantasaiset avaimet aina tilimerkinnästä
    account_entry = get_account_entry(hass)
    creds = account_entry.data if account_entry else entry.data

    session = async_get_clientsession(hass)
    client = JoukkoliikenneApiClient(
        session=session,
        api_key=creds[CONF_API_KEY],
        region=creds[CONF_REGION],
        lang=creds.get(CONF_LANG, "fi"),
        waltti_city=creds.get(CONF_WALTTI_CITY),
        waltti_client_id=creds.get(CONF_WALTTI_CLIENT_ID),
        waltti_client_secret=creds.get(CONF_WALTTI_CLIENT_SECRET),
    )

    stop_coordinator = StopUpdateCoordinator(hass, client, entry)
    await stop_coordinator.async_config_entry_first_refresh()

    vehicle_coordinator: VehicleUpdateCoordinator | None = None
    if entry.data.get(CONF_TRACK_VEHICLES, True) and creds.get(CONF_WALTTI_CLIENT_ID):
        vehicle_coordinator = VehicleUpdateCoordinator(
            hass, client, stop_coordinator, entry
        )
        await vehicle_coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = {
        "type": "stop",
        "stop": stop_coordinator,
        "vehicles": vehicle_coordinator,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
