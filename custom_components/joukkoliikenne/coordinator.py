"""DataUpdateCoordinators for Joukkoliikenne."""

from __future__ import annotations

import asyncio
from datetime import datetime
import math
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    DigitransitApiError,
    DigitransitAuthError,
    JoukkoliikenneApiClient,
    clean_stop_name,
    haversine_km,
)
from .const import (
    CONF_DEPARTURES_COUNT,
    CONF_ENTRY_TYPE,
    CONF_FAVORITE_ROUTES,
    CONF_REGION,
    CONF_ROUTE_FILTER,
    CONF_STOP_ID,
    CONF_STOP_LAT,
    CONF_STOP_LON,
    CONF_TRACK_VEHICLES,
    CONF_WALK_TIME,
    CONF_WALTTI_CITY,
    DOMAIN,
    ENTRY_TYPE_STOP,
    GLOBAL_MAP_INTERVAL,
    LOGGER,
    STOP_UPDATE_INTERVAL,
    WALTTI_CITIES,
)


def _format_delay_status(delay_seconds: int | None, is_realtime: bool) -> tuple[int, str]:
    """Return delay in minutes and human-readable status label."""
    sec = int(delay_seconds or 0)
    mins = round(sec / 60)
    if not is_realtime:
        return mins, "Aikataulu"
    if mins > 0:
        return mins, f"+{mins} min myöhässä"
    if mins < 0:
        return mins, f"{mins} min etuajassa"
    return 0, "Aikataulussa"


class StopUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator fetching stop schedules and filtering departures."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: JoukkoliikenneApiClient,
        entry: ConfigEntry,
    ) -> None:
        """Initialize stop coordinator."""
        super().__init__(
            hass,
            LOGGER,
            name=f"{DOMAIN}_stop_{entry.entry_id}",
            update_interval=STOP_UPDATE_INTERVAL,
            config_entry=entry,
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch and filter stop departures."""
        stop_id = self.config_entry.data[CONF_STOP_ID]
        region = self.config_entry.data.get(CONF_REGION, "finland")
        raw_count = self.config_entry.data.get(CONF_DEPARTURES_COUNT, 8)
        walk_time = int(self.config_entry.data.get(CONF_WALK_TIME, 0))
        route_filter_str = self.config_entry.data.get(CONF_ROUTE_FILTER, "")
        allowed_routes = {
            r.strip().upper() for r in route_filter_str.split(",") if r.strip()
        }

        try:
            fetch_count = min(30, raw_count * 3) if allowed_routes else raw_count
            stop_data = await self.client.get_stop_departures(
                stop_id, region=region, number_of_departures=fetch_count
            )
        except DigitransitAuthError as err:
            raise ConfigEntryAuthFailed("API-avain hylättiin") from err
        except DigitransitApiError as err:
            raise UpdateFailed(f"Pysäkkitietojen haku epäonnistui: {err}") from err

        tz = ZoneInfo(self.hass.config.time_zone)
        now = datetime.now(tz)
        processed_departures: list[dict[str, Any]] = []
        active_trip_ids: set[str] = set()
        active_route_ids: set[str] = set()
        route_name_map: dict[str, str] = {}
        trip_headsign_map: dict[str, str] = {}
        discovered_routes: set[str] = set()

        for item in stop_data.get("stoptimesWithoutPatterns", []):
            route_info = item.get("trip", {}).get("route", {})
            short_name = route_info.get("shortName") or "?"
            short_name_upper = short_name.upper()

            if allowed_routes and short_name_upper not in allowed_routes:
                continue

            rt_ts = item["serviceDay"] + item["realtimeDeparture"]
            sched_ts = item["serviceDay"] + item["scheduledDeparture"]
            rt_dt = datetime.fromtimestamp(rt_ts, tz)
            sched_dt = datetime.fromtimestamp(sched_ts, tz)
            minutes_until = math.floor((rt_dt - now).total_seconds() / 60)

            if minutes_until < walk_time:
                continue

            trip_gtfs_id = item.get("trip", {}).get("gtfsId", "")
            route_gtfs_id = route_info.get("gtfsId", "")
            headsign = item.get("headsign", "")
            is_realtime = bool(item.get("realtime", False))
            delay_sec = int(item.get("departureDelay", 0) or 0)
            delay_min, status_text = _format_delay_status(delay_sec, is_realtime)

            if short_name != "?":
                discovered_routes.add(short_name)

            if trip_gtfs_id:
                active_trip_ids.add(trip_gtfs_id)
                trip_headsign_map[trip_gtfs_id.split(":", 1)[-1]] = headsign
            if route_gtfs_id:
                active_route_ids.add(route_gtfs_id)
                route_name_map[route_gtfs_id.split(":", 1)[-1]] = short_name

            processed_departures.append(
                {
                    "route": short_name,
                    "headsign": headsign,
                    "minutes": minutes_until,
                    "realtime_departure": rt_dt.strftime("%H:%M"),
                    "scheduled_departure": sched_dt.strftime("%H:%M"),
                    "delay_seconds": delay_sec,
                    "delay_minutes": delay_min,
                    "status_text": status_text,
                    "realtime": is_realtime,
                    "realtime_state": item.get("realtimeState", "SCHEDULED"),
                    "trip_id": trip_gtfs_id,
                    "route_id": route_gtfs_id,
                }
            )

            if len(processed_departures) >= raw_count:
                break

        return {
            "stop_name": clean_stop_name(self.config_entry.title),
            "lat": stop_data.get("lat") or self.config_entry.data.get(CONF_STOP_LAT),
            "lon": stop_data.get("lon") or self.config_entry.data.get(CONF_STOP_LON),
            "vehicle_mode": (stop_data.get("vehicleMode") or "BUS").lower(),
            "departures": processed_departures,
            "active_trip_ids": active_trip_ids,
            "active_route_ids": active_route_ids,
            "route_name_map": route_name_map,
            "trip_headsign_map": trip_headsign_map,
            "discovered_routes": discovered_routes,
        }


class GlobalHubCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Hub coordinator managing favorite vehicles (device_tracker) and area layers (geo_location)."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: JoukkoliikenneApiClient,
        account_entry: ConfigEntry,
    ) -> None:
        """Initialize hub coordinator."""
        super().__init__(
            hass,
            LOGGER,
            name=f"{DOMAIN}_hub",
            update_interval=GLOBAL_MAP_INTERVAL,
            config_entry=account_entry,
        )
        self.client = client
        self.account_entry = account_entry
        self.layer_toggles: dict[str, bool] = {
            "long_distance_trains": True,
            "commuter_trains": True,
            "cargo_trains": False,
            "waltti_jyvaskyla": True,
            "waltti_tampere": False,
            "waltti_lahti": False,
            "waltti_joensuu": False,
            "waltti_oulu": False,
            "foli_turku": True,
            "hsl_helsinki": True,
            "all_areas": False,
        }
        self.selected_stop_filter: str = "Kaikki pysäkit"
        self.selected_route_filter: str = "Kaikki linjat"

    @property
    def favorite_routes(self) -> list[str]:
        """Parse configured favorite route numbers/names."""
        raw = self.account_entry.data.get(CONF_FAVORITE_ROUTES, "")
        return [r.strip() for r in raw.split(",") if r.strip()]

    def get_available_stops(self) -> list[str]:
        """Return clean names of all configured stops."""
        names: list[str] = []
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if entry.data.get(CONF_ENTRY_TYPE) == ENTRY_TYPE_STOP:
                names.append(clean_stop_name(entry.title))
        return names

    def get_available_routes(self) -> list[str]:
        """Combine favorite routes and active routes discovered from stops."""
        routes: list[str] = list(self.favorite_routes)
        seen = {r.upper() for r in routes}
        discovered = (self.data or {}).get("discovered_routes", set())
        for r in sorted(discovered, key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else x)):
            if r.upper() not in seen:
                routes.append(r)
                seen.add(r.upper())
        return routes

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch favorite vehicles and enabled regional layers in parallel."""
        fav_set = {r.upper() for r in self.favorite_routes}
        stop_filter = self.selected_stop_filter
        route_filter = self.selected_route_filter.upper()

        stop_routes: set[str] = set()
        stop_trips: set[str] = set()
        route_name_map: dict[str, str] = {}
        trip_headsign_map: dict[str, str] = {}
        route_to_stops: dict[str, list[str]] = {}
        discovered_routes: set[str] = set()
        ref_lat: float | None = None
        ref_lon: float | None = None

        domain_data = self.hass.data.get(DOMAIN, {})
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if entry.data.get(CONF_ENTRY_TYPE) != ENTRY_TYPE_STOP:
                continue
            clean_title = clean_stop_name(entry.title)
            stop_bundle = domain_data.get(entry.entry_id)
            if not stop_bundle or "stop" not in stop_bundle:
                continue
            sdata = stop_bundle["stop"].data or {}
            discovered_routes.update(sdata.get("discovered_routes") or set())

            if not entry.data.get(CONF_TRACK_VEHICLES, True):
                continue

            if stop_filter != "Kaikki pysäkit" and clean_title != stop_filter:
                continue

            s_routes = sdata.get("active_route_ids") or set()
            s_trips = sdata.get("active_trip_ids") or set()
            stop_routes.update(s_routes)
            stop_trips.update(s_trips)
            route_name_map.update(sdata.get("route_name_map") or {})
            trip_headsign_map.update(sdata.get("trip_headsign_map") or {})

            for r_short in sdata.get("discovered_routes") or set():
                route_to_stops.setdefault(r_short.upper(), [])
                if clean_title not in route_to_stops[r_short.upper()]:
                    route_to_stops[r_short.upper()].append(clean_title)

            if ref_lat is None and sdata.get("lat") is not None:
                ref_lat = sdata["lat"]
                ref_lon = sdata["lon"]

        all_on = self.layer_toggles.get("all_areas", False)
        want_long = all_on or self.layer_toggles.get("long_distance_trains", False)
        want_commuter = all_on or self.layer_toggles.get("commuter_trains", False)
        want_cargo = all_on or self.layer_toggles.get("cargo_trains", False)

        active_waltti_cities: set[str] = set()
        default_city = self.account_entry.data.get(CONF_WALTTI_CITY)
        if default_city:
            active_waltti_cities.add(default_city)
        for city_key in WALTTI_CITIES:
            if all_on or self.layer_toggles.get(f"waltti_{city_key}", False):
                active_waltti_cities.add(city_key)

        tasks = []
        task_tags = []

        if want_long or want_commuter or want_cargo or fav_set or route_filter != "KAIKKI LINJAT":
            rail_favs = set(fav_set)
            if route_filter != "KAIKKI LINJAT":
                rail_favs.add(route_filter)
            tasks.append(
                self.client.get_digitraffic_trains(
                    include_long_distance=want_long,
                    include_commuter=want_commuter,
                    include_cargo=want_cargo,
                    favorite_routes=rail_favs if rail_favs else None,
                )
            )
            task_tags.append(("rail", None))

        for city in active_waltti_cities:
            tasks.append(self.client.get_waltti_vehicles(city))
            task_tags.append(("waltti", city))

        if all_on or self.layer_toggles.get("foli_turku", True):
            tasks.append(self.client.get_foli_vehicles())
            task_tags.append(("foli", "foli_turku"))

        if all_on or self.layer_toggles.get("hsl_helsinki", True):
            tasks.append(self.client.get_hsl_vehicles())
            task_tags.append(("hsl", "hsl_helsinki"))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        favorite_vehicles: list[dict[str, Any]] = []
        global_vehicles: dict[str, dict[str, Any]] = {}

        stripped_stop_routes = {x.split(":", 1)[-1] for x in stop_routes}
        stripped_stop_trips = {x.split(":", 1)[-1] for x in stop_trips}

        for (source_type, city), res in zip(task_tags, results):
            if isinstance(res, Exception):
                LOGGER.debug("Layer fetch error (%s/%s): %s", source_type, city, res)
                continue

            if source_type == "rail":
                for tr in res:
                    r_upper = tr["route"].upper()
                    tr["display_title"] = f"{tr['mode_label']} {tr['route']} — {tr['headsign']}".strip(" —")

                    is_fav = bool(
                        fav_set
                        and (
                            r_upper in fav_set
                            or tr["id"] in fav_set
                            or any(f in r_upper for f in fav_set)
                        )
                    )
                    matches_route_select = (
                        route_filter == "KAIKKI LINJAT" or route_filter in r_upper
                    )

                    if (is_fav or route_filter != "KAIKKI LINJAT") and matches_route_select:
                        favorite_vehicles.append(tr)

                    cat = tr.get("category")
                    if (
                        (want_long and cat == "Long-distance")
                        or (want_commuter and cat == "Commuter")
                        or (want_cargo and cat == "Cargo")
                    ):
                        global_vehicles[tr["uid"]] = tr

            elif source_type == "waltti":
                city_layer_enabled = all_on or self.layer_toggles.get(
                    f"waltti_{city}", False
                )
                for veh in res:
                    r_id = veh.get("route_id", "")
                    t_id = veh.get("trip_id", "")
                    short_route = route_name_map.get(r_id, r_id)
                    veh["route"] = short_route
                    if not veh.get("headsign") and t_id in trip_headsign_map:
                        veh["headsign"] = trip_headsign_map[t_id]

                    matched_stops = route_to_stops.get(short_route.upper(), [])
                    veh["stops"] = matched_stops
                    headsign_clean = (veh.get("headsign") or "").title()
                    veh["display_title"] = (
                        f"Bussi {short_route} — {headsign_clean}"
                        if headsign_clean
                        else f"Bussi {short_route}"
                    )

                    is_stop_match = (
                        r_id in stripped_stop_routes or t_id in stripped_stop_trips
                    )
                    is_fav_match = (
                        stop_filter == "Kaikki pysäkit"
                        and bool(fav_set and short_route.upper() in fav_set)
                    )
                    matches_route_select = (
                        route_filter == "KAIKKI LINJAT"
                        or short_route.upper() == route_filter
                    )

                    if (is_stop_match or is_fav_match) and matches_route_select:
                        favorite_vehicles.append(veh)

                    if city_layer_enabled:
                        global_vehicles[veh["uid"]] = veh

            elif source_type == "foli":
                for veh in res:
                    r_disp = veh.get("route", "")
                    hs = veh.get("headsign", "")
                    veh["display_title"] = f"Bussi {r_disp} — {hs}".strip(" —")
                    global_vehicles[veh["uid"]] = veh

        if ref_lat is not None and ref_lon is not None:
            for v in favorite_vehicles:
                v["distance_km"] = round(
                    haversine_km(ref_lat, ref_lon, v["latitude"], v["longitude"]), 2
                )
            favorite_vehicles.sort(key=lambda x: x.get("distance_km", 9999.0))

        return {
            "favorites": favorite_vehicles[:12],
            "global": global_vehicles,
            "discovered_routes": discovered_routes,
        }
