"""Automatic Lovelace dashboard generator for Joukkoliikenne."""

from __future__ import annotations

from typing import Any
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
    lovelace_data = hass.data.get(LOVELACE_DOMAIN)
    if not lovelace_data:
        LOGGER.debug("Lovelace data not yet initialized; skipping dashboard creation")
        return

    dashboards = lovelace_data.dashboards
    if DASHBOARD_URL_PATH not in dashboards:
        try:
            dashboards_collection = lovelace_dashboard.DashboardsCollection(hass)
            await dashboards_collection.async_load()
            await dashboards_collection.async_create_item(
                {
                    CONF_URL_PATH: DASHBOARD_URL_PATH,
                    CONF_TITLE: "Joukkoliikenne",
                    CONF_ICON: "mdi:bus-clock",
                    CONF_SHOW_IN_SIDEBAR: True,
                    CONF_REQUIRE_ADMIN: False,
                }
            )
        except Exception as err:
            LOGGER.warning("Kojelaudan rekisteröinti sivupalkkiin epäonnistui: %s", err)
            return

    config = _build_dashboard_config(hass)
    storage_dash = dashboards.get(DASHBOARD_URL_PATH)
    if storage_dash and getattr(storage_dash, "mode", None) == MODE_STORAGE:
        try:
            await storage_dash.async_save(config)
        except Exception as err:
            LOGGER.warning("Kojelaudan korttien tallennus epäonnistui: %s", err)


def _build_dashboard_config(hass: HomeAssistant) -> dict[str, Any]:
    """Build two-tab Lovelace configuration (Favorites + All Routes & Areas)."""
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
            "| Linja | Määränpää | Lähtee | Min |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "{% for d in s.attributes.departures %}\n"
            "| **{{ d.route }}** | {{ d.headsign }} | {{ d.realtime_departure }} | {{ d.minutes }} min |\n"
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

    if not stop_cards:
        stop_cards.append(
            {
                "type": "markdown",
                "title": "Pysäkit ja asemat",
                "content": (
                    "Lisää pysäkkejä tai juna-asemia kohdasta "
                    "**Asetukset → Laitteet ja palvelut → Joukkoliikenne → Lisää palvelu**."
                ),
            }
        )

    tab_favorites = {
        "title": "Suosikit & Pysäkit",
        "path": "suosikit",
        "icon": "mdi:star",
        "cards": [
            {
                "type": "entities",
                "title": "Suodata kartan busseja ja junia",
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

    tab_all_routes = {
        "title": "Kaikki linjat & Alueet",
        "path": "kaikki-linjat",
        "icon": "mdi:map-search",
        "cards": [
            {
                "type": "entities",
                "title": "Valitse kartalla näytettävät alueet ja kulkuneuvot",
                "entities": [
                    "switch.joukkoliikenne_kaikki_alueet_ja_kulkuneuvot",
                    "switch.joukkoliikenne_kaukojunat",
                    "switch.joukkoliikenne_lahijunat",
                    "switch.joukkoliikenne_matkustan_tavarajunalla_nayta_ne2",
                    "switch.joukkoliikenne_waltti_jyvaskyla",
                    "switch.joukkoliikenne_waltti_tampere",
                    "switch.joukkoliikenne_waltti_lahti",
                    "switch.joukkoliikenne_waltti_joensuu",
                    "switch.joukkoliikenne_waltti_oulu",
                ],
            },
            {
                "type": "markdown",
                "content": (
                    "² *Tavarajunalla matkustaminen on kiellettyä, mutta jos jostain syystä "
                    "tykkäät niitä kuvata tms., tämä täppä on sua varten.*"
                ),
            },
            {
                "type": "map",
                "title": "Valtakunnallinen ja alueellinen live-kartta",
                "hours_to_show": 0,
                "default_zoom": 7,
                "geo_location_sources": [DOMAIN],
            },
        ],
    }

    return {
        "views": [tab_favorites, tab_all_routes],
    }
