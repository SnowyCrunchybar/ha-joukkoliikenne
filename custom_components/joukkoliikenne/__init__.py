"""The Joukkoliikenne integration."""

from __future__ import annotations

from pathlib import Path
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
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
    LOGGER,
    STATIC_URL_PATH,
    VERSION,
)
from .coordinator import GlobalHubCoordinator, StopUpdateCoordinator
from .dashboard import async_create_or_update_dashboard

ACCOUNT_PLATFORMS: list[Platform] = [
    Platform.DEVICE_TRACKER,
    Platform.SELECT,
    Platform.SWITCH,
]
STOP_PLATFORMS: list[Platform] = [Platform.SENSOR]


def get_account_entry(hass: HomeAssistant) -> ConfigEntry | None:
    """Return the single account config entry if configured."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
            return entry
    return None


@websocket_api.websocket_command(
    {
        vol.Required("type"): "joukkoliikenne/vehicles",
    }
)
@callback
def ws_get_vehicles(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict,
) -> None:
    """Return live map vehicles directly via WebSocket without bloating HA entity registry."""
    vehicles: list[dict] = []
    domain_data = hass.data.get(DOMAIN, {})
    for bundle in domain_data.values():
        if isinstance(bundle, dict) and "hub" in bundle:
            hub: GlobalHubCoordinator = bundle["hub"]
            global_map = (hub.data or {}).get("global") or {}
            vehicles.extend(global_map.values())
            break
    connection.send_result(msg["id"], {"vehicles": vehicles})


async def _async_cleanup_legacy_geo_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove legacy geo_location entities created by older versions (<0.4.0)."""
    ent_reg = er.async_get(hass)
    entries = er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    removed = 0
    for ent in entries:
        if ent.domain == "geo_location":
            ent_reg.async_remove(ent.entity_id)
            removed += 1
    if removed:
        LOGGER.info("Siivottiin %d vanhaa joukkoliikenne geo_location -entiteettiä rekisteristä", removed)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up static paths, WebSocket API, and custom Lovelace map card JS."""
    hass.data.setdefault(DOMAIN, {})
    websocket_api.async_register_command(hass, ws_get_vehicles)
    www_path = Path(__file__).parent / "www"
    if www_path.is_dir():
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL_PATH, str(www_path), cache_headers=False)]
        )
        add_extra_js_url(hass, f"{STATIC_URL_PATH}/joukkoliikenne-map-card.js?v={VERSION}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Joukkoliikenne from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    session = async_get_clientsession(hass)

    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
        await _async_cleanup_legacy_geo_entities(hass, entry)
        client = JoukkoliikenneApiClient(
            session=session,
            api_key=entry.data[CONF_API_KEY],
            lang=entry.data.get(CONF_LANG, "fi"),
            waltti_client_id=entry.data.get(CONF_WALTTI_CLIENT_ID),
            waltti_client_secret=entry.data.get(CONF_WALTTI_CLIENT_SECRET),
        )
        hub = GlobalHubCoordinator(hass, client, entry)
        await hub.async_config_entry_first_refresh()
        hass.data[DOMAIN][entry.entry_id] = {"client": client, "hub": hub}
        await hass.config_entries.async_forward_entry_setups(entry, ACCOUNT_PLATFORMS)
        if entry.data.get(CONF_CREATE_DASHBOARD, True):
            await async_create_or_update_dashboard(hass)
        return True

    account_entry = get_account_entry(hass)
    if account_entry is None:
        return False

    client = JoukkoliikenneApiClient(
        session=session,
        api_key=account_entry.data[CONF_API_KEY],
        lang=account_entry.data.get(CONF_LANG, "fi"),
        waltti_client_id=account_entry.data.get(CONF_WALTTI_CLIENT_ID),
        waltti_client_secret=account_entry.data.get(CONF_WALTTI_CLIENT_SECRET),
    )
    stop_coord = StopUpdateCoordinator(hass, client, entry)
    await stop_coord.async_config_entry_first_refresh()
    hass.data[DOMAIN][entry.entry_id] = {"client": client, "stop": stop_coord}
    await hass.config_entries.async_forward_entry_setups(entry, STOP_PLATFORMS)

    if account_entry.data.get(CONF_CREATE_DASHBOARD, True):
        await async_create_or_update_dashboard(hass)

    hub_bundle = hass.data[DOMAIN].get(account_entry.entry_id)
    if hub_bundle and "hub" in hub_bundle:
        await hub_bundle["hub"].async_request_refresh()

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    platforms = (
        ACCOUNT_PLATFORMS
        if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT
        else STOP_PLATFORMS
    )
    unload_ok = await hass.config_entries.async_unload_platforms(entry, platforms)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
