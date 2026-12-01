"""DataUpdateCoordinators for Joukkoliikenne."""

from __future__ import annotations

from datetime import datetime
import math
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DigitransitApiError, DigitransitAuthError, JoukkoliikenneApiClient
from .const import (
    CONF_DEPARTURES_COUNT,
    CONF_ROUTE_FILTER,
    CONF_STOP_ID,
    CONF_WALK_TIME,
    DOMAIN,
    LOGGER,
    STOP_UPDATE_INTERVAL,
    VEHICLE_UPDATE_INTERVAL,
)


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
        raw_count = self.config_entry.data.get(CONF_DEPARTURES_COUNT, 10)
        walk_time = int(self.config_entry.data.get(CONF_WALK_TIME, 0))
        route_filter_str = self.config_entry.data.get(CONF_ROUTE_FILTER, "")
        allowed_routes = {
            r.strip().upper() for r in route_filter_str.split(",") if r.strip()
        }

        try:
            fetch_count = min(30, raw_count * 3) if allowed_routes else raw_count
            stop_data = await self.client.get_stop_departures(stop_id, fetch_count)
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

            if trip_gtfs_id:
                active_trip_ids.add(trip_gtfs_id)
                stripped_trip = trip_gtfs_id.split(":", 1)[-1]
                trip_headsign_map[stripped_trip] = headsign
            if route_gtfs_id:
                active_route_ids.add(route_gtfs_id)
                stripped_route = route_gtfs_id.split(":", 1)[-1]
                route_name_map[stripped_route] = short_name

            processed_departures.append(
                {
                    "route": short_name,
                    "headsign": headsign,
                    "minutes": minutes_until,
                    "realtime_departure": rt_dt.strftime("%H:%M"),
                    "scheduled_departure": sched_dt.strftime("%H:%M"),
                    "delay_seconds": item.get("departureDelay", 0),
                    "realtime": item.get("realtime", False),
                    "realtime_state": item.get("realtimeState", "SCHEDULED"),
                    "trip_id": trip_gtfs_id,
                    "route_id": route_gtfs_id,
                }
            )

            if len(processed_departures) >= raw_count:
                break

        return {
            "stop_name": stop_data.get("name"),
            "vehicle_mode": (stop_data.get("vehicleMode") or "BUS").lower(),
            "departures": processed_departures,
            "active_trip_ids": active_trip_ids,
            "active_route_ids": active_route_ids,
            "route_name_map": route_name_map,
            "trip_headsign_map": trip_headsign_map,
        }


class VehicleUpdateCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Coordinator polling Waltti GTFS-RT vehicle positions."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: JoukkoliikenneApiClient,
        stop_coordinator: StopUpdateCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize vehicle coordinator."""
        super().__init__(
            hass,
            LOGGER,
            name=f"{DOMAIN}_vehicles_{entry.entry_id}",
            update_interval=VEHICLE_UPDATE_INTERVAL,
            config_entry=entry,
        )
        self.client = client
        self.stop_coordinator = stop_coordinator

    async def _async_update_data(self) -> list[dict[str, Any]]:
        """Fetch vehicle locations matching the stop's active routes or trips."""
        stop_state = self.stop_coordinator.data or {}
        active_routes = stop_state.get("active_route_ids") or None
        active_trips = stop_state.get("active_trip_ids") or None
        route_name_map = stop_state.get("route_name_map", {})
        trip_headsign_map = stop_state.get("trip_headsign_map", {})

        if not active_routes and not active_trips:
            return []

        try:
            vehicles = await self.client.get_vehicle_positions(
                route_gtfs_ids=active_routes,
                active_trip_ids=active_trips,
            )
        except DigitransitAuthError as err:
            raise ConfigEntryAuthFailed("Waltti-tunnukset hylättiin") from err
        except Exception as err:
            raise UpdateFailed(f"GTFS-RT haku epäonnistui: {err}") from err

        for veh in vehicles:
            r_id = veh.get("route_id", "")
            t_id = veh.get("trip_id", "")
            veh["route"] = route_name_map.get(r_id, r_id)
            if not veh.get("headsign") and t_id in trip_headsign_map:
                veh["headsign"] = trip_headsign_map[t_id]

        return vehicles[:5]
