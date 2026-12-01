"""The Joukkoliikenne integration."""

from __future__ import annotations

import os
import uuid
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import CoreState, Event, HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import JoukkoliikenneApiClient
from .const import (
    CONF_API_KEY,
    CONF_CREATE_DASHBOARD,
    CONF_ENTRY_TYPE,
    CONF_LANG,
    CONF_WALTTI_CLIENT_ID,
    CONF_WALTTI_CLIENT_SECRET,
    DOMAIN,
    ENTRY_TYPE_ACCOUNT,
    STATIC_URL_PATH,
)
from .coordinator import GlobalHubCoordinator, StopUpdateCoordinator
from .dashboard import async_create_or_update_dashboard

ACCOUNT_PLATFORMS: list[Platform] = [
    Platform.DEVICE_TRACKER,
    Platform.GEO_LOCATION,
    Platform.SELECT,
    Platform.SWITCH,
]
STOP_PLATFORMS: list[Platform] = [Platform.SENSOR]


def get_account_entry(hass: HomeAssistant) -> ConfigEntry | None:
    """Find the primary account config entry storing shared API keys."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
            return entry
    return None


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate v1 config entries to v2 seamlessly."""
    if config_entry.version == 1:
        hass.config_entries.async_update_entry(config_entry, version=2)
    return True


async def _async_register_lovelace_resource(hass: HomeAssistant) -> None:
    """Register joukkoliikenne-map-card.js as a Lovelace module resource."""
    url = f"{STATIC_URL_PATH}/joukkoliikenne-map-card.js?v=0.2.4"
    lovelace_data = hass.data.get("lovelace")
    resources = getattr(lovelace_data, "resources", None) if lovelace_data else None
    if resources is not None:
        if not getattr(resources, "loaded", True):
            await resources.async_load()
        existing = [
            item
            for item in resources.async_items()
            if "joukkoliikenne-map-card.js" in item.get("url", "")
        ]
        if existing:
            for item in existing:
                if item.get("url") != url:
                    await resources.async_update_item(
                        item["id"], {"res_type": "module", "url": url}
                    )
        else:
            await resources.async_create_item(
                {"res_type": "module", "url": url}
            )


async def _async_sync_frontend_and_dashboard(hass: HomeAssistant) -> None:
    """Register Lovelace resource and create/update dashboard."""
    try:
        await _async_register_lovelace_resource(hass)
    except Exception:
        pass
    await async_create_or_update_dashboard(hass)


def _schedule_dashboard_sync(hass: HomeAssistant) -> None:
    """Create or update the Lovelace dashboard once HA & Lovelace are fully running."""
    if hass.state is CoreState.running:
        hass.async_create_task(_async_sync_frontend_and_dashboard(hass))
    else:

        async def _on_ha_started(_event: Event) -> None:
            await _async_sync_frontend_and_dashboard(hass)

        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _on_ha_started)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Joukkoliikenne from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    if not hass.data[DOMAIN].get("_static_registered"):
        static_dir = os.path.join(os.path.dirname(__file__), "static")
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL_PATH, static_dir, cache_headers=True)]
        )
        hass.data[DOMAIN]["_static_registered"] = True

    session = async_get_clientsession(hass)

    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
        client = JoukkoliikenneApiClient(
            session=session,
            api_key=entry.data[CONF_API_KEY],
            lang=entry.data.get(CONF_LANG, "fi"),
            waltti_client_id=entry.data.get(CONF_WALTTI_CLIENT_ID),
            waltti_client_secret=entry.data.get(CONF_WALTTI_CLIENT_SECRET),
        )
        hub_coordinator = GlobalHubCoordinator(hass, client, entry)
        await hub_coordinator.async_config_entry_first_refresh()

        hass.data[DOMAIN][entry.entry_id] = {
            "type": ENTRY_TYPE_ACCOUNT,
            "hub": hub_coordinator,
        }
        await hass.config_entries.async_forward_entry_setups(entry, ACCOUNT_PLATFORMS)

        if entry.data.get(CONF_CREATE_DASHBOARD, True):
            _schedule_dashboard_sync(hass)
        return True

    account_entry = get_account_entry(hass)
    creds = account_entry.data if account_entry else entry.data

    client = JoukkoliikenneApiClient(
        session=session,
        api_key=creds[CONF_API_KEY],
        lang=creds.get(CONF_LANG, "fi"),
        waltti_client_id=creds.get(CONF_WALTTI_CLIENT_ID),
        waltti_client_secret=creds.get(CONF_WALTTI_CLIENT_SECRET),
    )

    stop_coordinator = StopUpdateCoordinator(hass, client, entry)
    await stop_coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = {
        "type": "stop",
        "stop": stop_coordinator,
    }
    await hass.config_entries.async_forward_entry_setups(entry, STOP_PLATFORMS)

    if account_entry and account_entry.data.get(CONF_CREATE_DASHBOARD, True):
        _schedule_dashboard_sync(hass)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
        unload_ok = await hass.config_entries.async_unload_platforms(
            entry, ACCOUNT_PLATFORMS
        )
    else:
        unload_ok = await hass.config_entries.async_unload_platforms(
            entry, STOP_PLATFORMS
        )

    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
