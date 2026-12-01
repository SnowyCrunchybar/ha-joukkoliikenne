"""Select platforms for filtering stops and routes in the dashboard."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_ENTRY_TYPE, DOMAIN, ENTRY_TYPE_ACCOUNT
from .coordinator import GlobalHubCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up stop and route selectors."""
    if entry.data.get(CONF_ENTRY_TYPE) != ENTRY_TYPE_ACCOUNT:
        return
    hub: GlobalHubCoordinator = hass.data[DOMAIN][entry.entry_id]["hub"]
    async_add_entities(
        [
            JoukkoliikenneStopSelect(hub, entry),
            JoukkoliikenneRouteSelect(hub, entry),
        ]
    )


class JoukkoliikenneStopSelect(
    CoordinatorEntity[GlobalHubCoordinator], SelectEntity
):
    """Dropdown selector to filter map vehicles by stop."""

    _attr_name = "Valitse pysäkki"
    _attr_icon = "mdi:bus-stop"

    def __init__(self, coordinator: GlobalHubCoordinator, entry: ConfigEntry) -> None:
        """Initialize stop selector."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_stop_select"
        self.entity_id = "select.joukkoliikenne_valitse_pysakki"

    @property
    def options(self) -> list[str]:
        """Return list of configured stops."""
        return ["Kaikki pysäkit", *self.coordinator.get_available_stops()]

    @property
    def current_option(self) -> str:
        """Return currently selected stop."""
        if self.coordinator.selected_stop_filter in self.options:
            return self.coordinator.selected_stop_filter
        return "Kaikki pysäkit"

    async def async_select_option(self, option: str) -> None:
        """Select a stop filter and refresh map."""
        self.coordinator.selected_stop_filter = option
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()


class JoukkoliikenneRouteSelect(
    CoordinatorEntity[GlobalHubCoordinator], SelectEntity
):
    """Dropdown selector to filter map vehicles by route number."""

    _attr_name = "Valitse linja"
    _attr_icon = "mdi:routes"

    def __init__(self, coordinator: GlobalHubCoordinator, entry: ConfigEntry) -> None:
        """Initialize route selector."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_route_select"
        self.entity_id = "select.joukkoliikenne_valitse_linja"

    @property
    def options(self) -> list[str]:
        """Return list of favorite and stop-discovered routes."""
        return ["Kaikki linjat", *self.coordinator.get_available_routes()]

    @property
    def current_option(self) -> str:
        """Return currently selected route."""
        if self.coordinator.selected_route_filter in self.options:
            return self.coordinator.selected_route_filter
        return "Kaikki linjat"

    async def async_select_option(self, option: str) -> None:
        """Select a route filter and refresh map."""
        self.coordinator.selected_route_filter = option
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
