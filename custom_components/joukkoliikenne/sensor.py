"""Sensor platform for Joukkoliikenne."""

from __future__ import annotations

from typing import Any
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import clean_stop_name
from .const import ATTRIBUTION, CONF_ENTRY_TYPE, DOMAIN, ENTRY_TYPE_ACCOUNT
from .coordinator import StopUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Joukkoliikenne stop sensor."""
    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
        return
    coordinator: StopUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]["stop"]
    async_add_entities([JoukkoliikenneStopSensor(coordinator, entry)])


class JoukkoliikenneStopSensor(CoordinatorEntity[StopUpdateCoordinator], SensorEntity):
    """Sensor showing minutes until next departure and full departure list."""

    _attr_attribution = ATTRIBUTION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _unrecorded_attributes = frozenset({"departures"})

    def __init__(self, coordinator: StopUpdateCoordinator, entry: ConfigEntry) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_next_departure"
        self._attr_name = f"{clean_stop_name(entry.title)} seuraava lähtö"

    @property
    def native_value(self) -> int | None:
        """Return minutes until next departure."""
        departures = (self.coordinator.data or {}).get("departures", [])
        if not departures:
            return None
        return departures[0]["minutes"]

    @property
    def icon(self) -> str:
        """Return icon based on stop vehicle mode."""
        mode = (self.coordinator.data or {}).get("vehicle_mode", "bus")
        return {
            "bus": "mdi:bus",
            "tram": "mdi:tram",
            "rail": "mdi:train-variant",
            "subway": "mdi:subway",
            "ferry": "mdi:ferry",
        }.get(mode, "mdi:bus")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return upcoming departures and compact summary."""
        departures = (self.coordinator.data or {}).get("departures", [])
        compact = ", ".join(
            f"{d['realtime_departure']} {d['route']} ({d['headsign']})"
            for d in departures[:4]
        )
        return {
            "stop_name": (self.coordinator.data or {}).get("stop_name"),
            "next_route": departures[0]["route"] if departures else None,
            "next_headsign": departures[0]["headsign"] if departures else None,
            "next_time": departures[0]["realtime_departure"] if departures else None,
            "compact_departures": compact,
            "departures": departures,
        }
