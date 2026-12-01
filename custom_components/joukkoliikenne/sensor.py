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
        """Return upcoming departures, scheduled time, and delay status."""
        departures = (self.coordinator.data or {}).get("departures", [])
        first = departures[0] if departures else {}
        compact = ", ".join(
            f"{d['realtime_departure']} ({d['scheduled_departure']}) {d['route']} [{d['status_text']}]"
            for d in departures[:4]
        )
        return {
            "stop_name": (self.coordinator.data or {}).get("stop_name"),
            "next_route": first.get("route"),
            "next_headsign": first.get("headsign"),
            "next_time": first.get("realtime_departure"),
            "scheduled_time": first.get("scheduled_departure"),
            "delay_minutes": first.get("delay_minutes", 0),
            "delay_status": first.get("status_text", "Aikataulussa"),
            "compact_departures": compact,
            "departures": departures,
        }
