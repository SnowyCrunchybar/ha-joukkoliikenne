"""Sensors for Joukkoliikenne."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import JoukkoliikenneCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
) -> None:
    """Set up the vehicle count sensor."""
    coordinator: JoukkoliikenneCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([JoukkoliikenneVehicleCount(coordinator, entry.entry_id)])


class JoukkoliikenneVehicleCount(
    CoordinatorEntity[JoukkoliikenneCoordinator], SensorEntity
):
    """Report the number of vehicles in the feed."""

    _attr_has_entity_name = True
    _attr_name = "Vehicles"
    _attr_native_unit_of_measurement = "vehicles"
    _attr_icon = "mdi:bus"

    def __init__(
        self, coordinator: JoukkoliikenneCoordinator, entry_id: str
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry_id}_vehicle_count"

    @property
    def native_value(self) -> int:
        """Return the number of active vehicle positions."""
        return len(self.coordinator.data)
