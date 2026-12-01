"""Device tracker platform for live bus/tram positions on the map."""

from __future__ import annotations

from typing import Any
from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONF_ENTRY_TYPE, DOMAIN, ENTRY_TYPE_ACCOUNT
from .coordinator import VehicleUpdateCoordinator

MAX_TRACKED_VEHICLES = 5


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up live vehicle device trackers."""
    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
        return
    coordinator: VehicleUpdateCoordinator | None = hass.data[DOMAIN][entry.entry_id][
        "vehicles"
    ]
    if coordinator is None:
        return

    async_add_entities(
        [
            JoukkoliikenneVehicleTracker(coordinator, entry, idx)
            for idx in range(MAX_TRACKED_VEHICLES)
        ]
    )


class JoukkoliikenneVehicleTracker(
    CoordinatorEntity[VehicleUpdateCoordinator], TrackerEntity
):
    """Tracker entity displaying a live vehicle on the Home Assistant map."""

    _attr_attribution = ATTRIBUTION
    _attr_icon = "mdi:bus-marker"

    def __init__(
        self,
        coordinator: VehicleUpdateCoordinator,
        entry: ConfigEntry,
        slot_index: int,
    ) -> None:
        """Initialize vehicle slot tracker."""
        super().__init__(coordinator)
        self._slot = slot_index
        self._entry_title = entry.title
        self._attr_unique_id = f"{entry.entry_id}_vehicle_{slot_index + 1}"

    @property
    def _vehicle(self) -> dict[str, Any] | None:
        vehicles = self.coordinator.data or []
        if self._slot < len(vehicles):
            return vehicles[self._slot]
        return None

    @property
    def name(self) -> str:
        """Dynamic entity name showing route and destination when active."""
        if self._vehicle:
            route = self._vehicle.get("route") or ""
            headsign = self._vehicle.get("headsign") or ""
            label = f"{route} {headsign}".strip()
            if label:
                return f"{label} ({self._entry_title} #{self._slot + 1})"
        return f"{self._entry_title} auto {self._slot + 1}"

    @property
    def available(self) -> bool:
        """Entity is available only when an active vehicle occupies this slot."""
        return super().available and self._vehicle is not None

    @property
    def source_type(self) -> SourceType:
        """Return GPS source type."""
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        """Return latitude of the vehicle."""
        return self._vehicle["latitude"] if self._vehicle else None

    @property
    def longitude(self) -> float | None:
        """Return longitude of the vehicle."""
        return self._vehicle["longitude"] if self._vehicle else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return route, destination, speed, heading, and vehicle ID."""
        if not self._vehicle:
            return {}
        return {
            "route": self._vehicle.get("route"),
            "headsign": self._vehicle.get("headsign"),
            "route_id": self._vehicle.get("route_id"),
            "trip_id": self._vehicle.get("trip_id"),
            "license_plate": self._vehicle.get("license_plate"),
            "speed_kmh": self._vehicle.get("speed_kmh"),
            "bearing": self._vehicle.get("bearing"),
        }
