"""GeoLocation platform for regional and national live transit map layers."""

from __future__ import annotations

from typing import Any
from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTRIBUTION, CONF_ENTRY_TYPE, DOMAIN, ENTRY_TYPE_ACCOUNT, STATIC_URL_PATH
from .coordinator import GlobalHubCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up dynamic geolocation entities for the All Routes map view."""
    if entry.data.get(CONF_ENTRY_TYPE) != ENTRY_TYPE_ACCOUNT:
        return

    hub: GlobalHubCoordinator = hass.data[DOMAIN][entry.entry_id]["hub"]
    tracked_entities: dict[str, JoukkoliikenneGeoEvent] = {}

    @callback
    def _sync_geo_entities() -> None:
        global_map: dict[str, dict[str, Any]] = (hub.data or {}).get("global", {})
        current_uids = set(global_map.keys())
        existing_uids = set(tracked_entities.keys())

        for removed_uid in existing_uids - current_uids:
            entity = tracked_entities.pop(removed_uid)
            hass.async_create_task(entity.async_remove())

        new_entities: list[JoukkoliikenneGeoEvent] = []
        for uid, veh in global_map.items():
            if uid in tracked_entities:
                tracked_entities[uid].update_from_vehicle(veh)
            else:
                ent = JoukkoliikenneGeoEvent(veh)
                tracked_entities[uid] = ent
                new_entities.append(ent)

        if new_entities:
            async_add_entities(new_entities)

    entry.async_on_unload(hub.async_add_listener(_sync_geo_entities))
    _sync_geo_entities()


class JoukkoliikenneGeoEvent(GeolocationEvent):
    """Lightweight map marker for transit vehicles."""

    _attr_attribution = ATTRIBUTION
    _attr_should_poll = False

    def __init__(self, vehicle: dict[str, Any]) -> None:
        """Initialize geolocation event."""
        self._veh = vehicle
        self._attr_unique_id = f"geo_{vehicle['uid']}"

    @callback
    def update_from_vehicle(self, vehicle: dict[str, Any]) -> None:
        """Update coordinates and attributes in-place."""
        self._veh = vehicle
        if self.hass:
            self.async_write_ha_state()

    @property
    def source(self) -> str:
        """Return integration domain as geo_location source."""
        return DOMAIN

    @property
    def name(self) -> str:
        """Return clear vehicle title."""
        return self._veh.get("display_title") or self._veh.get("id", "Ajoneuvo")

    @property
    def latitude(self) -> float | None:
        return self._veh.get("latitude")

    @property
    def longitude(self) -> float | None:
        return self._veh.get("longitude")

    @property
    def distance(self) -> float | None:
        return self._veh.get("distance_km")

    @property
    def icon(self) -> str:
        mode = self._veh.get("mode", "bus")
        return {
            "bus": "mdi:bus",
            "train": "mdi:train",
            "cargo": "mdi:train-car-box",
            "other": "mdi:train-car-box",
            "tram": "mdi:tram",
            "subway": "mdi:subway",
            "ferry": "mdi:ferry",
        }.get(mode, "mdi:bus")

    @property
    def entity_picture(self) -> str | None:
        mode = self._veh.get("mode", "bus")
        svg_file = {
            "bus": "bus.svg",
            "train": "train.svg",
            "cargo": "cargo.svg",
            "other": "cargo.svg",
            "tram": "tram.svg",
            "subway": "subway.svg",
            "ferry": "ferry.svg",
        }.get(mode, "bus.svg")
        return f"{STATIC_URL_PATH}/{svg_file}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "area": self._veh.get("area"),
            "mode": self._veh.get("mode"),
            "mode_label": self._veh.get("mode_label"),
            "category": self._veh.get("category"),
            "route": self._veh.get("route"),
            "headsign": self._veh.get("headsign"),
            "speed_kmh": self._veh.get("speed_kmh"),
            "bearing": self._veh.get("bearing"),
            "entity_picture": self.entity_picture,
        }
