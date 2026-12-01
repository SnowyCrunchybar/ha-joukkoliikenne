"""Config flow and Options flow for Joukkoliikenne."""

from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import get_account_entry
from .api import (
    DigitransitApiError,
    DigitransitAuthError,
    JoukkoliikenneApiClient,
    clean_stop_name,
)
from .const import (
    CONF_API_KEY,
    CONF_CREATE_DASHBOARD,
    CONF_DEPARTURES_COUNT,
    CONF_ENTRY_TYPE,
    CONF_FAVORITE_ROUTES,
    CONF_LANG,
    CONF_REGION,
    CONF_ROUTE_FILTER,
    CONF_STOP_ID,
    CONF_STOP_LAT,
    CONF_STOP_LON,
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

    VERSION = 2

    def __init__(self) -> None:
        """Initialize flow state."""
        self._creds: dict[str, Any] = {}
        self._region: str = REGION_WALTTI
        self._stops: dict[str, dict[str, Any]] = {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return appropriate options flow for account vs. stop entry."""
        if config_entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_ACCOUNT:
            return AccountOptionsFlow()
        return StopOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Entry point: ask API keys once, otherwise jump straight to multi-region stop search."""
        account_entry = get_account_entry(self.hass)
        if account_entry is not None:
            self._creds = dict(account_entry.data)
            return await self.async_step_search_stop()

        return await self.async_step_account(user_input)

    async def async_step_account(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Phase 1: Ask and save API keys, favorites, and dashboard creation preference."""
        errors: dict[str, str] = {}

        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            w_id = (user_input.get(CONF_WALTTI_CLIENT_ID) or "").strip()
            w_sec = (user_input.get(CONF_WALTTI_CLIENT_SECRET) or "").strip()

            session = async_get_clientsession(self.hass)
            client = JoukkoliikenneApiClient(
                session=session,
                api_key=api_key,
                lang=user_input[CONF_LANG],
            )
            try:
                await client.validate_api_key("finland")
            except DigitransitAuthError:
                errors["base"] = "invalid_auth"
            except DigitransitApiError:
                errors["base"] = "cannot_connect"
            else:
                account_data = {
                    CONF_ENTRY_TYPE: ENTRY_TYPE_ACCOUNT,
                    CONF_API_KEY: api_key,
                    CONF_WALTTI_CITY: user_input.get(CONF_WALTTI_CITY, "jyvaskyla"),
                    CONF_WALTTI_CLIENT_ID: w_id,
                    CONF_WALTTI_CLIENT_SECRET: w_sec,
                    CONF_FAVORITE_ROUTES: user_input.get(CONF_FAVORITE_ROUTES, ""),
                    CONF_CREATE_DASHBOARD: user_input.get(CONF_CREATE_DASHBOARD, True),
                    CONF_LANG: user_input[CONF_LANG],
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
                    vol.Optional(
                        CONF_FAVORITE_ROUTES, default=""
                    ): selector.TextSelector(),
                    vol.Required(
                        CONF_CREATE_DASHBOARD, default=True
                    ): selector.BooleanSelector(),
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
        """Phase 2 (Step A): Choose region (Waltti, HSL, Finland/VR) and search stop."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._region = user_input[CONF_REGION]
            session = async_get_clientsession(self.hass)
            client = JoukkoliikenneApiClient(
                session=session,
                api_key=self._creds[CONF_API_KEY],
                lang=self._creds.get(CONF_LANG, "fi"),
            )
            try:
                self._stops = await client.search_stops(
                    user_input["search_term"], region=self._region
                )
            except DigitransitAuthError:
                return self.async_abort(reason="account_invalid_auth")
            except DigitransitApiError:
                errors["base"] = "cannot_connect"
            else:
                if not self._stops:
                    errors["base"] = "no_stops_found"
                else:
                    return await self.async_step_select_stop()

        return self.async_show_form(
            step_id="search_stop",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_REGION, default=REGION_WALTTI
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    label="Waltti (Jyväskylä, Tampere, Lahti, Joensuu, Oulu ym.)",
                                    value=REGION_WALTTI,
                                ),
                                selector.SelectOptionDict(
                                    label="HSL (Pääkaupunkiseutu)",
                                    value=REGION_HSL,
                                ),
                                selector.SelectOptionDict(
                                    label="Koko Suomi / Kaukoliikenne (VR-junat, Matkahuolto)",
                                    value=REGION_FINLAND,
                                ),
                            ]
                        )
                    ),
                    vol.Required("search_term"): selector.TextSelector(),
                }
            ),
            errors=errors,
        )

    async def async_step_select_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Phase 2 (Step B): Select stop and per-stop options."""
        if user_input is not None:
            stop_id = user_input[CONF_STOP_ID]
            stop_meta = self._stops.get(stop_id, {})
            clean_title = stop_meta.get("short_name") or clean_stop_name(
                stop_meta.get("label", stop_id)
            )
            return self.async_create_entry(
                title=clean_title,
                data={
                    CONF_ENTRY_TYPE: ENTRY_TYPE_STOP,
                    CONF_REGION: self._region,
                    CONF_STOP_ID: stop_id,
                    CONF_STOP_NAME: clean_title,
                    CONF_STOP_LAT: stop_meta.get("lat"),
                    CONF_STOP_LON: stop_meta.get("lon"),
                    CONF_DEPARTURES_COUNT: int(user_input[CONF_DEPARTURES_COUNT]),
                    CONF_ROUTE_FILTER: user_input.get(CONF_ROUTE_FILTER, ""),
                    CONF_WALK_TIME: int(user_input.get(CONF_WALK_TIME, 0)),
                    CONF_TRACK_VEHICLES: user_input.get(CONF_TRACK_VEHICLES, True),
                },
            )

        stop_options = [
            selector.SelectOptionDict(label=meta["label"], value=gtfs_id)
            for gtfs_id, meta in self._stops.items()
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
    """Edit shared API keys, favorite routes, and dashboard creation."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            w_id = (user_input.get(CONF_WALTTI_CLIENT_ID) or "").strip()
            w_sec = (user_input.get(CONF_WALTTI_CLIENT_SECRET) or "").strip()

            session = async_get_clientsession(self.hass)
            client = JoukkoliikenneApiClient(
                session=session,
                api_key=api_key,
                lang=user_input[CONF_LANG],
            )
            try:
                await client.validate_api_key("finland")
            except DigitransitAuthError:
                errors["base"] = "invalid_auth"
            except DigitransitApiError:
                errors["base"] = "cannot_connect"
            else:
                cleaned_input = {
                    **user_input,
                    CONF_API_KEY: api_key,
                    CONF_WALTTI_CLIENT_ID: w_id,
                    CONF_WALTTI_CLIENT_SECRET: w_sec,
                }
                updated_data = {**self.config_entry.data, **cleaned_input}
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data=updated_data
                )
                await self.hass.config_entries.async_reload(self.config_entry.entry_id)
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
                    vol.Optional(
                        CONF_FAVORITE_ROUTES,
                        default=data.get(CONF_FAVORITE_ROUTES, ""),
                    ): selector.TextSelector(),
                    vol.Required(
                        CONF_CREATE_DASHBOARD,
                        default=data.get(CONF_CREATE_DASHBOARD, True),
                    ): selector.BooleanSelector(),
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
    """Edit individual stop settings including custom display name."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        if user_input is not None:
            new_title = user_input.get(CONF_STOP_NAME) or clean_stop_name(
                self.config_entry.title
            )
            updated_data = {
                **self.config_entry.data,
                CONF_STOP_NAME: new_title,
                CONF_DEPARTURES_COUNT: int(user_input[CONF_DEPARTURES_COUNT]),
                CONF_ROUTE_FILTER: user_input.get(CONF_ROUTE_FILTER, ""),
                CONF_WALK_TIME: int(user_input.get(CONF_WALK_TIME, 0)),
                CONF_TRACK_VEHICLES: user_input.get(CONF_TRACK_VEHICLES, True),
            }
            self.hass.config_entries.async_update_entry(
                self.config_entry, title=new_title, data=updated_data
            )
            await self.hass.config_entries.async_reload(self.config_entry.entry_id)
            return self.async_create_entry(title="", data={})

        data = self.config_entry.data
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_STOP_NAME,
                        default=clean_stop_name(self.config_entry.title),
                    ): selector.TextSelector(),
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
