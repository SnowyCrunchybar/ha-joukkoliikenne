"""Switch platform for toggling regional transit and train layers on the map."""

from __future__ import annotations

from typing import Any
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_ENTRY_TYPE, DOMAIN, ENTRY_TYPE_ACCOUNT
from .coordinator import GlobalHubCoordinator

LAYER_SWITCHES = [
    ("all_areas", "Kaikki alueet ja kulkuneuvot", "mdi:earth", "joukkoliikenne_kaikki_alueet_ja_kulkuneuvot"),
    ("long_distance_trains", "Kaukojunat", "mdi:train", "joukkoliikenne_kaukojunat"),
    ("commuter_trains", "Lähijunat", "mdi:train-variant", "joukkoliikenne_lahijunat"),
    (
        "cargo_trains",
        "Matkustan tavarajunalla – näytä ne²",
        "mdi:train-car-box",
        "joukkoliikenne_matkustan_tavarajunalla_nayta_ne2",
    ),
    ("waltti_jyvaskyla", "Waltti: Jyväskylä (Linkki)", "mdi:bus", "joukkoliikenne_waltti_jyvaskyla"),
    ("waltti_tampere", "Waltti: Tampere (Nysse)", "mdi:bus", "joukkoliikenne_waltti_tampere"),
    ("waltti_lahti", "Waltti: Lahti (LSL)", "mdi:bus", "joukkoliikenne_waltti_lahti"),
    ("waltti_joensuu", "Waltti: Joensuu (JOJO)", "mdi:bus", "joukkoliikenne_waltti_joensuu"),
    ("waltti_oulu", "Waltti: Oulu (OSL)", "mdi:bus", "joukkoliikenne_waltti_oulu"),
    ("foli_turku", "Föli (Turku)", "mdi:bus", "joukkoliikenne_foli_turku"),
    ("hsl_helsinki", "HSL (Helsinki)", "mdi:bus-articulated-end", "joukkoliikenne_hsl_helsinki"),
]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up map layer switches."""
    if entry.data.get(CONF_ENTRY_TYPE) != ENTRY_TYPE_ACCOUNT:
        return
    hub: GlobalHubCoordinator = hass.data[DOMAIN][entry.entry_id]["hub"]
    async_add_entities(
        [
            JoukkoliikenneLayerSwitch(hub, entry, key, label, icon, slug)
            for key, label, icon, slug in LAYER_SWITCHES
        ]
    )


class JoukkoliikenneLayerSwitch(
    CoordinatorEntity[GlobalHubCoordinator], SwitchEntity
):
    """Toggle switch for a map transit layer."""

    def __init__(
        self,
        coordinator: GlobalHubCoordinator,
        entry: ConfigEntry,
        layer_key: str,
        label: str,
        icon: str,
        slug: str,
    ) -> None:
        """Initialize layer toggle switch."""
        super().__init__(coordinator)
        self._layer_key = layer_key
        self._attr_name = label
        self._attr_icon = icon
        self._attr_unique_id = f"{entry.entry_id}_switch_{layer_key}"
        self.entity_id = f"switch.{slug}"

    @property
    def is_on(self) -> bool:
        """Return true if layer is active."""
        return self.coordinator.layer_toggles.get(self._layer_key, False)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Add footnote explanation on the cargo train toggle."""
        if self._layer_key == "cargo_trains":
            return {
                "huomautus": "² Tavarajunalla matkustaminen on kiellettyä, mutta jos jostain syystä tykkäät niitä kuvata tms., tämä täppä on sua varten."
            }
        return {}

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable map layer and refresh."""
        self.coordinator.layer_toggles[self._layer_key] = True
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable map layer and refresh."""
        self.coordinator.layer_toggles[self._layer_key] = False
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
