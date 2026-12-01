"""Vehicle trackers for Joukkoliikenne."""

from __future__ import annotations

from homeassistant.components.device_tracker import SourceType
from homeassistant.components.device_tracker import TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import JoukkoliikenneCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
) -> None:
    """Set up trackers for each vehicle in the feed."""
    coordinator: JoukkoliikenneCoordinator = hass.data[DOMAIN][entry.entry_id]
    known_vehicles = set()

    def add_new_vehicles() -> None:
        entities = []
        for vehicle_id in coordinator.data:
            if vehicle_id in known_vehicles:
                continue
            known_vehicles.add(vehicle_id)
            entities.append(
                JoukkoliikenneVehicleTracker(coordinator, entry.entry_id, vehicle_id)
            )
        if entities:
            async_add_entities(entities)

    entry.async_on_unload(coordinator.async_add_listener(add_new_vehicles))
    add_new_vehicles()


class JoukkoliikenneVehicleTracker(
    CoordinatorEntity[JoukkoliikenneCoordinator], TrackerEntity
):
    """Track one vehicle reported by the GTFS-Realtime feed."""

    _attr_has_entity_name = True
    _attr_source_type = SourceType.GPS

    def __init__(
        self, coordinator: JoukkoliikenneCoordinator, entry_id: str, vehicle_id: str
    ) -> None:
        super().__init__(coordinator)
        self._vehicle_id = vehicle_id
        self._attr_unique_id = f"{entry_id}_{vehicle_id}"
        self._attr_name = vehicle_id

    @property
    def latitude(self) -> float | None:
        """Return the latest vehicle latitude."""
        vehicle = self.coordinator.data.get(self._vehicle_id)
        return vehicle["latitude"] if vehicle else None

    @property
    def longitude(self) -> float | None:
        """Return the latest vehicle longitude."""
        vehicle = self.coordinator.data.get(self._vehicle_id)
        return vehicle["longitude"] if vehicle else None

    @property
    def extra_state_attributes(self) -> dict[str, str | float | None]:
        """Expose route and movement details."""
        vehicle = self.coordinator.data.get(self._vehicle_id, {})
        return {
            "route_id": vehicle.get("route_id"),
            "bearing": vehicle.get("bearing"),
            "speed": vehicle.get("speed"),
        }
