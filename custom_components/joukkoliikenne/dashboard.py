"""Automatic Lovelace dashboard generator for Joukkoliikenne."""

from __future__ import annotations

from typing import Any
from homeassistant.components import frontend
from homeassistant.components.lovelace import dashboard as lovelace_dashboard
from homeassistant.components.lovelace.const import (
    CONF_ICON,
    CONF_REQUIRE_ADMIN,
    CONF_SHOW_IN_SIDEBAR,
    CONF_TITLE,
    CONF_URL_PATH,
    DOMAIN as LOVELACE_DOMAIN,
    MODE_STORAGE,
)
from homeassistant.core import HomeAssistant

from .api import clean_stop_name
from .const import (
    CONF_ENTRY_TYPE,
    DASHBOARD_URL_PATH,
    DOMAIN,
    ENTRY_TYPE_STOP,
    LOGGER,
)


async def async_create_or_update_dashboard(hass: HomeAssistant) -> None:
    """Register the Joukkoliikenne sidebar dashboard and populate its cards."""
    lovelace_data = hass.data.get(LOVELACE_DOMAIN) or hass.data.get("lovelace")
    if not lovelace_data:
        LOGGER.warning("Lovelace ei ole vielä alustettu; ohitetaan kojelaudan luonti")
        return

    dashboards = lovelace_data.dashboards
    item_config = {
        CONF_URL_PATH: DASHBOARD_URL_PATH,
        CONF_TITLE: "Joukkoliikenne",
        CONF_ICON: "mdi:bus-clock",
        CONF_SHOW_IN_SIDEBAR: True,
        CONF_REQUIRE_ADMIN: False,
    }

    if DASHBOARD_URL_PATH not in dashboards:
        try:
            collection = lovelace_dashboard.DashboardsCollection(hass)
            await collection.async_load()
            created = await collection.async_create_item(item_config)
            url_path = created.get(CONF_URL_PATH, DASHBOARD_URL_PATH)
            if url_path not in dashboards:
                dashboards[url_path] = lovelace_dashboard.LovelaceStorage(
                    hass, created
                )
        except Exception as err:
            LOGGER.warning("DashboardsCollection.async_create_item epäonnistui: %r", err)
            try:
                storage = lovelace_dashboard.LovelaceStorage(hass, item_config)
                dashboards[DASHBOARD_URL_PATH] = storage
                frontend.async_register_built_in_panel(
                    hass,
                    component_name="lovelace",
                    sidebar_title="Joukkoliikenne",
                    sidebar_icon="mdi:bus-clock",
                    frontend_url_path=DASHBOARD_URL_PATH,
                    config={"mode": MODE_STORAGE},
                    require_admin=False,
                )
            except Exception as fallback_err:
                LOGGER.warning("Vararekisteröinti epäonnistui: %r", fallback_err)
                return

    storage_dash = dashboards.get(DASHBOARD_URL_PATH)
    if storage_dash is None:
        return

    if getattr(storage_dash, "mode", None) == MODE_STORAGE:
        try:
            await storage_dash.async_load(False)
            config = _build_dashboard_config(hass)
            await storage_dash.async_save(config)
        except Exception as err:
            LOGGER.warning("Kojelaudan korttien tallennus epäonnistui: %r", err)


def _build_dashboard_config(hass: HomeAssistant) -> dict[str, Any]:
    """Build two-tab Lovelace configuration: 1) Suosikit, 2) Alueet & Kartta (fullscreen)."""
    stop_entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_STOP
    ]

    fav_trackers = [f"device_tracker.joukkoliikenne_suosikki_{i}" for i in range(1, 13)]

    stop_cards: list[dict[str, Any]] = []
    for entry in stop_entries:
        short_title = clean_stop_name(entry.title)
        safe_title = short_title.replace("'", "\\'")
        content_tpl = (
            "{% set s = states.sensor | selectattr('attributes.departures', 'defined') "
            f"| selectattr('name', 'search', '{safe_title}') | list | first | default(none) %}}\n"
            "{% if s and s.attributes.departures %}\n"
            "| Linja | Määränpää | Aikataulu | Toteuma / Tilanne | Min |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "{% for d in s.attributes.departures %}\n"
            "{% set sched = d.get('scheduled_departure') or '-' %}\n"
            "{% set rt = d.get('realtime_departure') or sched %}\n"
            "{% set mins = d.get('minutes') if d.get('minutes') is not none else '-' %}\n"
            "{% set delay_m = d.get('delay_minutes', 0) %}\n"
            "{% set st_txt = d.get('status_text') or ('+' ~ delay_m ~ ' min myöhässä' if delay_m > 0 else 'Aikataulussa') %}\n"
            "{% set time_col = rt ~ ' (' ~ sched ~ ')' if rt != sched else sched %}\n"
            "| **{{ d.get('route', '?') }}** | {{ d.get('headsign', '') }} | {{ time_col }} | {{ st_txt }} | {{ mins }} min |\n"
            "{% endfor %}\n"
            "{% else %}\n"
            "Ei tulevia lähtöjä seuraavan 12 tunnin aikana.\n"
            "{% endif %}"
        )
        stop_cards.append(
            {
                "type": "markdown",
                "title": f"🚏 {short_title}",
                "content": content_tpl,
            }
        )

    tab_favorites = {
        "title": "Suosikit",
        "path": "suosikit",
        "icon": "mdi:star",
        "cards": [
            {
                "type": "entities",
                "title": "Suodata pysäkkiä tai linjaa",
                "entities": [
                    "select.joukkoliikenne_valitse_pysakki",
                    "select.joukkoliikenne_valitse_linja",
                ],
            },
            {
                "type": "map",
                "title": "Valitut bussit ja junat kartalla",
                "hours_to_show": 0,
                "default_zoom": 13,
                "entities": fav_trackers,
            },
            *stop_cards,
        ],
    }

    tab_fullscreen_map = {
        "title": "Alueet & Kartta",
        "path": "alueet-kartta",
        "icon": "mdi:map",
        "panel": True,
        "cards": [
            {
                "type": "custom:joukkoliikenne-map-card",
                "lat": 62.2426,
                "lon": 25.7473,
                "zoom": 7,
            }
        ],
    }

    return {
        "views": [tab_favorites, tab_fullscreen_map],
    }
