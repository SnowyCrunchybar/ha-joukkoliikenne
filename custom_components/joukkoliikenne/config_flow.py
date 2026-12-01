"""Config flow for Joukkoliikenne."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import JoukkoliikenneApi, JoukkoliikenneApiError
from .const import CONF_API_KEY, CONF_FEED_URL, DOMAIN


class JoukkoliikenneConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Joukkoliikenne."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Configure a GTFS-Realtime vehicle positions feed."""
        errors = {}
        if user_input is not None:
            feed_url = user_input[CONF_FEED_URL].strip()
            if not feed_url.startswith(("http://", "https://")):
                errors["base"] = "invalid_url"
            else:
                try:
                    await self._async_validate_feed(self.hass, user_input, feed_url)
                except JoukkoliikenneApiError:
                    errors["base"] = "cannot_connect"
                else:
                    await self.async_set_unique_id(feed_url)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title="Joukkoliikenne",
                        data={
                            CONF_FEED_URL: feed_url,
                            CONF_API_KEY: user_input.get(CONF_API_KEY, ""),
                        },
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_FEED_URL): str,
                vol.Optional(CONF_API_KEY, default=""): str,
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    @staticmethod
    async def _async_validate_feed(
        hass: HomeAssistant, user_input: dict, feed_url: str
    ) -> None:
        """Verify the feed can be fetched before creating an entry."""
        api = JoukkoliikenneApi(
            async_get_clientsession(hass),
            feed_url,
            user_input.get(CONF_API_KEY, ""),
        )
        await api.async_get_vehicles()
