"""Device tracker platform for favorite & approaching vehicles on the map."""

from __future__ import annotations

from typing import Any
from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONF_ENTRY_TYPE, DOMAIN, ENTRY_TYPE_ACCOUNT, STATIC_URL_PATH
from .coordinator import GlobalHubCoordinator

MAX_FAVORITE_SLOTS = 12


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up favorite vehicle trackers from the account hub."""
    if entry.data.get(CONF_ENTRY_TYPE) != ENTRY_TYPE_ACCOUNT:
        return
    hub: GlobalHubCoordinator = hass.data[DOMAIN][entry.entry_id]["hub"]
    async_add_entities(
        [
            JoukkoliikenneFavoriteTracker(hub, entry, idx)
            for idx in range(MAX_FAVORITE_SLOTS)
        ]
    )


class JoukkoliikenneFavoriteTracker(
    CoordinatorEntity[GlobalHubCoordinator], TrackerEntity
):
    """Tracker entity displaying a favorite or approaching bus/train with custom SVG icon."""

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: GlobalHubCoordinator,
        entry: ConfigEntry,
        slot_index: int,
    ) -> None:
        """Initialize favorite tracker slot."""
        super().__init__(coordinator)
        self._slot = slot_index
        self._attr_unique_id = f"{entry.entry_id}_suosikki_{slot_index + 1}"
        self.entity_id = f"device_tracker.joukkoliikenne_suosikki_{slot_index + 1}"

    @property
    def _vehicle(self) -> dict[str, Any] | None:
        favs = (self.coordinator.data or {}).get("favorites", [])
        if self._slot < len(favs):
            return favs[self._slot]
        return None

    @property
    def name(self) -> str:
        """Show clear vehicle type, route, and destination on the map marker."""
        if self._vehicle:
            return self._vehicle.get("display_title") or f"Ajoneuvo {self._slot + 1}"
        return f"Vapaa vuoropaikka {self._slot + 1}"

    @property
    def icon(self) -> str:
        """Return MDI icon matching vehicle mode."""
        mode = (self._vehicle or {}).get("mode", "bus")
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
        """Return custom SVG map pin for vehicle mode."""
        if not self._vehicle:
            return None
        mode = self._vehicle.get("mode", "bus")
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
    def available(self) -> bool:
        """Available only when an active vehicle occupies this slot."""
        return super().available and self._vehicle is not None

    @property
    def source_type(self) -> SourceType:
        """Return GPS source type."""
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        return self._vehicle["latitude"] if self._vehicle else None

    @property
    def longitude(self) -> float | None:
        return self._vehicle["longitude"] if self._vehicle else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self._vehicle:
            return {}
        return {
            "area": self._vehicle.get("area"),
            "mode": self._vehicle.get("mode"),
            "mode_label": self._vehicle.get("mode_label"),
            "category": self._vehicle.get("category"),
            "route": self._vehicle.get("route"),
            "headsign": self._vehicle.get("headsign"),
            "stops": self._vehicle.get("stops"),
            "distance_km": self._vehicle.get("distance_km"),
            "speed_kmh": self._vehicle.get("speed_kmh"),
            "bearing": self._vehicle.get("bearing"),
            "entity_picture": self.entity_picture,
        }
