"""Config flow and Options flow for Joukkoliikenne."""

from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import get_account_entry
from .api import DigitransitApiError, DigitransitAuthError, JoukkoliikenneApiClient
from .const import (
    CONF_API_KEY,
    CONF_DEPARTURES_COUNT,
    CONF_ENTRY_TYPE,
    CONF_LANG,
    CONF_REGION,
    CONF_ROUTE_FILTER,
    CONF_STOP_ID,
    CONF_STOP_NAME,
    CONF_TRACK_VEHICLES,
    CONF_WALK_TIME,
    CONF_WALTTI_CITY,
    CONF_WALTTI_CLIENT_ID,
    CONF_WALTTI_CLIENT_SECRET,
    DOMAIN,
    ENTRY_TYPE_ACCOUNT,
    ENTRY_TYPE_STOP,
    REGION_FINLAND,
    REGION_HSL,
    REGION_WALTTI,
    WALTTI_CITIES,
)


class JoukkoliikenneConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle config flow for Joukkoliikenne."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow state."""
        self._creds: dict[str, Any] = {}
        self._feeds: dict[str, str] = {}
        self._stops: dict[str, str] = {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return appropriate options flow for account vs. stop entry."""
        if config_entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
            return AccountOptionsFlow(config_entry)
        return StopOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Entry point: ask API keys once, otherwise jump straight to stop search."""
        account_entry = get_account_entry(self.hass)
        if account_entry is not None:
            self._creds = dict(account_entry.data)
            session = async_get_clientsession(self.hass)
            client = JoukkoliikenneApiClient(
                session=session,
                api_key=self._creds[CONF_API_KEY],
                region=self._creds[CONF_REGION],
                lang=self._creds.get(CONF_LANG, "fi"),
            )
            try:
                self._feeds = await client.validate_api_key()
            except DigitransitAuthError:
                return self.async_abort(reason="account_invalid_auth")
            except DigitransitApiError:
                return self.async_abort(reason="cannot_connect")
            return await self.async_step_search_stop()

        return await self.async_step_account(user_input)

    async def async_step_account(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Phase 1: Ask and save API keys & region as a dedicated account entry."""
        errors: dict[str, str] = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = JoukkoliikenneApiClient(
                session=session,
                api_key=user_input[CONF_API_KEY],
                region=user_input[CONF_REGION],
                lang=user_input[CONF_LANG],
            )
            try:
                await client.validate_api_key()
            except DigitransitAuthError:
                errors["base"] = "invalid_auth"
            except DigitransitApiError:
                errors["base"] = "cannot_connect"
            else:
                account_data = {
                    CONF_ENTRY_TYPE: ENTRY_TYPE_ACCOUNT,
                    CONF_API_KEY: user_input[CONF_API_KEY],
                    CONF_REGION: user_input[CONF_REGION],
                    CONF_LANG: user_input[CONF_LANG],
                    CONF_WALTTI_CITY: user_input.get(CONF_WALTTI_CITY, "jyvaskyla"),
                    CONF_WALTTI_CLIENT_ID: user_input.get(CONF_WALTTI_CLIENT_ID, ""),
                    CONF_WALTTI_CLIENT_SECRET: user_input.get(
                        CONF_WALTTI_CLIENT_SECRET, ""
                    ),
                }
                return self.async_create_entry(
                    title="API-avaimet ja asetukset",
                    data=account_data,
                )

        city_options = [
            selector.SelectOptionDict(label=name, value=cid)
            for cid, name in WALTTI_CITIES.items()
        ]
        return self.async_show_form(
            step_id="account",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_KEY): selector.TextSelector(),
                    vol.Required(
                        CONF_REGION, default=REGION_WALTTI
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    label="Waltti (Linkki, Nysse, LSL, JOJO, OSL)",
                                    value=REGION_WALTTI,
                                ),
                                selector.SelectOptionDict(
                                    label="HSL (Pääkaupunkiseutu)",
                                    value=REGION_HSL,
                                ),
                                selector.SelectOptionDict(
                                    label="Koko Suomi (Digitransit Finland)",
                                    value=REGION_FINLAND,
                                ),
                            ]
                        )
                    ),
                    vol.Optional(
                        CONF_WALTTI_CITY, default="jyvaskyla"
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=city_options)
                    ),
                    vol.Optional(
                        CONF_WALTTI_CLIENT_ID, default=""
                    ): selector.TextSelector(),
                    vol.Optional(
                        CONF_WALTTI_CLIENT_SECRET, default=""
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        )
                    ),
                    vol.Required(CONF_LANG, default="fi"): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=["fi", "sv", "en"])
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_search_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Phase 2 (Step A): Search stop by name or code without re-entering API keys."""
        errors: dict[str, str] = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = JoukkoliikenneApiClient(
                session=session,
                api_key=self._creds[CONF_API_KEY],
                region=self._creds[CONF_REGION],
                lang=self._creds.get(CONF_LANG, "fi"),
            )
            self._stops = await client.search_stops(
                user_input["search_term"], user_input.get("feed_id")
            )
            if not self._stops:
                errors["base"] = "no_stops_found"
            else:
                return await self.async_step_select_stop()

        feed_options = [
            selector.SelectOptionDict(label=name, value=fid)
            for fid, name in self._feeds.items()
        ]
        schema_dict: dict[Any, Any] = {}
        if len(feed_options) > 1:
            schema_dict[vol.Optional("feed_id")] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=feed_options)
            )
        schema_dict[vol.Required("search_term")] = selector.TextSelector()

        return self.async_show_form(
            step_id="search_stop",
            data_schema=vol.Schema(schema_dict),
            errors=errors,
        )

    async def async_step_select_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Phase 2 (Step B): Select stop and per-stop options."""
        if user_input is not None:
            stop_id = user_input[CONF_STOP_ID]
            stop_name = self._stops.get(stop_id, stop_id)
            return self.async_create_entry(
                title=stop_name,
                data={
                    CONF_ENTRY_TYPE: ENTRY_TYPE_STOP,
                    CONF_STOP_ID: stop_id,
                    CONF_STOP_NAME: stop_name,
                    CONF_DEPARTURES_COUNT: int(user_input[CONF_DEPARTURES_COUNT]),
                    CONF_ROUTE_FILTER: user_input.get(CONF_ROUTE_FILTER, ""),
                    CONF_WALK_TIME: int(user_input.get(CONF_WALK_TIME, 0)),
                    CONF_TRACK_VEHICLES: user_input.get(CONF_TRACK_VEHICLES, True),
                },
            )

        stop_options = [
            selector.SelectOptionDict(label=label, value=gtfs_id)
            for gtfs_id, label in self._stops.items()
        ]
        return self.async_show_form(
            step_id="select_stop",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STOP_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=stop_options)
                    ),
                    vol.Required(
                        CONF_DEPARTURES_COUNT, default=6
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=1, max=20, mode=selector.NumberSelectorMode.BOX
                        )
                    ),
                    vol.Optional(
                        CONF_ROUTE_FILTER, default=""
                    ): selector.TextSelector(),
                    vol.Optional(CONF_WALK_TIME, default=0): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=0, max=60, mode=selector.NumberSelectorMode.BOX
                        )
                    ),
                    vol.Required(
                        CONF_TRACK_VEHICLES, default=True
                    ): selector.BooleanSelector(),
                }
            ),
        )


class AccountOptionsFlow(config_entries.OptionsFlow):
    """Edit shared API keys and reload all stops automatically."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = JoukkoliikenneApiClient(
                session=session,
                api_key=user_input[CONF_API_KEY],
                region=user_input[CONF_REGION],
                lang=user_input[CONF_LANG],
            )
            try:
                await client.validate_api_key()
            except DigitransitAuthError:
                errors["base"] = "invalid_auth"
            except DigitransitApiError:
                errors["base"] = "cannot_connect"
            else:
                updated_data = {**self.config_entry.data, **user_input}
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data=updated_data
                )
                # Ladataan kaikki pysäkit uudelleen uusilla avaimilla
                for entry in self.hass.config_entries.async_entries(DOMAIN):
                    if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_STOP:
                        await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_create_entry(title="", data={})

        data = self.config_entry.data
        city_options = [
            selector.SelectOptionDict(label=name, value=cid)
            for cid, name in WALTTI_CITIES.items()
        ]
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_API_KEY, default=data.get(CONF_API_KEY, "")
                    ): selector.TextSelector(),
                    vol.Required(
                        CONF_REGION, default=data.get(CONF_REGION, REGION_WALTTI)
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    label="Waltti (Linkki, Nysse, LSL, JOJO, OSL)",
                                    value=REGION_WALTTI,
                                ),
                                selector.SelectOptionDict(
                                    label="HSL (Pääkaupunkiseutu)",
                                    value=REGION_HSL,
                                ),
                                selector.SelectOptionDict(
                                    label="Koko Suomi (Digitransit Finland)",
                                    value=REGION_FINLAND,
                                ),
                            ]
                        )
                    ),
                    vol.Optional(
                        CONF_WALTTI_CITY,
                        default=data.get(CONF_WALTTI_CITY, "jyvaskyla"),
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=city_options)
                    ),
                    vol.Optional(
                        CONF_WALTTI_CLIENT_ID,
                        default=data.get(CONF_WALTTI_CLIENT_ID, ""),
                    ): selector.TextSelector(),
                    vol.Optional(
                        CONF_WALTTI_CLIENT_SECRET,
                        default=data.get(CONF_WALTTI_CLIENT_SECRET, ""),
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        )
                    ),
                    vol.Required(
                        CONF_LANG, default=data.get(CONF_LANG, "fi")
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=["fi", "sv", "en"])
                    ),
                }
            ),
            errors=errors,
        )


class StopOptionsFlow(config_entries.OptionsFlow):
    """Edit individual stop settings (departures, route filter, walk time, map tracking)."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        if user_input is not None:
            updated_data = {
                **self.config_entry.data,
                CONF_DEPARTURES_COUNT: int(user_input[CONF_DEPARTURES_COUNT]),
                CONF_ROUTE_FILTER: user_input.get(CONF_ROUTE_FILTER, ""),
                CONF_WALK_TIME: int(user_input.get(CONF_WALK_TIME, 0)),
                CONF_TRACK_VEHICLES: user_input.get(CONF_TRACK_VEHICLES, True),
            }
            self.hass.config_entries.async_update_entry(
                self.config_entry, data=updated_data
            )
            await self.hass.config_entries.async_reload(self.config_entry.entry_id)
            return self.async_create_entry(title="", data={})

        data = self.config_entry.data
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DEPARTURES_COUNT,
                        default=data.get(CONF_DEPARTURES_COUNT, 6),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=1, max=20, mode=selector.NumberSelectorMode.BOX
                        )
                    ),
                    vol.Optional(
                        CONF_ROUTE_FILTER,
                        default=data.get(CONF_ROUTE_FILTER, ""),
                    ): selector.TextSelector(),
                    vol.Optional(
                        CONF_WALK_TIME,
                        default=data.get(CONF_WALK_TIME, 0),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=0, max=60, mode=selector.NumberSelectorMode.BOX
                        )
                    ),
                    vol.Required(
                        CONF_TRACK_VEHICLES,
                        default=data.get(CONF_TRACK_VEHICLES, True),
                    ): selector.BooleanSelector(),
                }
            ),
        )
