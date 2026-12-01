"""Async API client for Digitransit Routing, Geocoding, and Waltti GTFS-RT."""

from __future__ import annotations

import asyncio
from typing import Any
import aiohttp
from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2

from .const import GEOCODING_ENDPOINT, LOGGER, ROUTING_ENDPOINTS


class DigitransitAuthError(Exception):
    """Raised when API key or Waltti credentials are invalid."""


class DigitransitApiError(Exception):
    """Raised when an API request fails."""


class JoukkoliikenneApiClient:
    """Async client combining Digitransit GraphQL and Waltti GTFS-RT feeds."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        region: str,
        lang: str = "fi",
        waltti_city: str | None = None,
        waltti_client_id: str | None = None,
        waltti_client_secret: str | None = None,
    ) -> None:
        """Initialize the API client."""
        self._session = session
        self._api_key = api_key
        self._region = region
        self._lang = lang
        self._waltti_city = waltti_city
        self._waltti_client_id = waltti_client_id
        self._waltti_client_secret = waltti_client_secret

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "digitransit-subscription-key": self._api_key,
            "Accept-Language": self._lang,
            "Content-Type": "application/json",
        }

    async def validate_api_key(self) -> dict[str, str]:
        """Validate Digitransit API key and return available feeds."""
        query = "{ feeds { feedId publisher { name } } }"
        data = await self._graphql_query(query)
        feeds = data.get("data", {}).get("feeds", [])
        return {
            feed["feedId"]: feed.get("publisher", {}).get("name", feed["feedId"])
            for feed in feeds
        }

    async def search_stops(
        self, search_term: str, feed_id: str | None = None
    ) -> dict[str, str]:
        """Search stops using Digitransit Geocoding API."""
        params: dict[str, Any] = {
            "layers": "stop",
            "size": 10,
            "text": search_term,
            "lang": self._lang,
        }
        if feed_id:
            params["sources"] = f"gtfs{feed_id}"

        headers = {"digitransit-subscription-key": self._api_key}
        try:
            async with self._session.get(
                GEOCODING_ENDPOINT,
                params=params,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status in (401, 403):
                    raise DigitransitAuthError("API-avain hylättiin (Geocoding)")
                if resp.status != 200:
                    raise DigitransitApiError(f"Geocoding HTTP {resp.status}")
                payload = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise DigitransitApiError("Yhteys Geocoding-rajapintaan epäonnistui") from err

        results: dict[str, str] = {}
        for feat in payload.get("features", []):
            props = feat.get("properties", {})
            raw_id = props.get("id", "")
            gtfs_id = raw_id.replace("GTFS:", "").split("#")[0]
            label = props.get("label", gtfs_id)
            gtfs_meta = (props.get("addendum") or {}).get("GTFS") or {}
            if gtfs_meta.get("platform"):
                label += f", laituri {gtfs_meta['platform']}"
            if gtfs_meta.get("code") and gtfs_meta["code"] not in label:
                label += f" ({gtfs_meta['code']})"
            results[gtfs_id] = label
        return results

    async def get_stop_departures(
        self, stop_id: str, number_of_departures: int = 10
    ) -> dict[str, Any]:
        """Fetch real-time departures for a single stop (12h lookahead)."""
        query = """
        query StopDepartures($id: String!, $count: Int!) {
          stop(id: $id) {
            gtfsId
            name
            code
            vehicleMode
            lat
            lon
            stoptimesWithoutPatterns(numberOfDepartures: $count, timeRange: 43200) {
              scheduledDeparture
              realtimeDeparture
              departureDelay
              realtime
              realtimeState
              serviceDay
              headsign
              trip {
                gtfsId
                route {
                  gtfsId
                  shortName
                  longName
                  mode
                }
              }
            }
          }
        }
        """
        payload = await self._graphql_query(
            query, {"id": stop_id, "count": number_of_departures}
        )
        stop_data = payload.get("data", {}).get("stop")
        if not stop_data:
            raise DigitransitApiError(f"Pysäkkiä {stop_id} ei löytynyt")
        return stop_data

    async def get_vehicle_positions(
        self,
        route_gtfs_ids: set[str] | None = None,
        active_trip_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch and decode Waltti GTFS-RT VehiclePosition protobuf feed."""
        if (
            not self._waltti_city
            or not self._waltti_client_id
            or not self._waltti_client_secret
        ):
            return []

        url = f"https://data.waltti.fi/{self._waltti_city}/api/gtfsrealtime/v1.0/feed/vehicleposition"
        auth = aiohttp.BasicAuth(self._waltti_client_id, self._waltti_client_secret)

        try:
            async with self._session.get(
                url, auth=auth, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status in (401, 403):
                    raise DigitransitAuthError("Waltti Client ID tai Secret virheellinen")
                if resp.status != 200:
                    LOGGER.debug("Waltti GTFS-RT HTTP %s (%s)", resp.status, url)
                    return []
                raw_bytes = await resp.read()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise DigitransitApiError("Yhteys Waltti GTFS-RT -syötteeseen epäonnistui") from err

        try:
            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(raw_bytes)
        except (DecodeError, ValueError) as err:
            raise DigitransitApiError("Virheellinen GTFS-RT protobuf-data") from err

        stripped_trips = {t.split(":", 1)[-1] for t in (active_trip_ids or set())}
        stripped_routes = {r.split(":", 1)[-1] for r in (route_gtfs_ids or set())}

        vehicles: list[dict[str, Any]] = []
        for entity in feed.entity:
            if not entity.HasField("vehicle"):
                continue
            veh = entity.vehicle
            if not veh.HasField("position"):
                continue

            trip_id = veh.trip.trip_id if veh.HasField("trip") else ""
            route_id = veh.trip.route_id if veh.HasField("trip") else ""
            headsign = veh.vehicle.label if veh.HasField("vehicle") else ""
            license_plate = (
                veh.vehicle.license_plate if veh.HasField("vehicle") else ""
            )
            veh_id = veh.vehicle.id if veh.HasField("vehicle") else entity.id

            if stripped_trips or stripped_routes:
                if trip_id not in stripped_trips and route_id not in stripped_routes:
                    continue

            vehicles.append(
                {
                    "id": veh_id,
                    "headsign": headsign,
                    "license_plate": license_plate,
                    "trip_id": trip_id,
                    "route_id": route_id,
                    "stop_id": veh.stop_id if veh.HasField("stop_id") else None,
                    "current_status": veh.current_status
                    if veh.HasField("current_status")
                    else None,
                    "latitude": veh.position.latitude,
                    "longitude": veh.position.longitude,
                    "bearing": veh.position.bearing
                    if veh.position.HasField("bearing")
                    else None,
                    "speed_kmh": round(veh.position.speed * 3.6, 1)
                    if veh.position.HasField("speed")
                    else None,
                    "timestamp": veh.timestamp if veh.HasField("timestamp") else None,
                }
            )
        return vehicles

    async def _graphql_query(
        self, query: str, variables: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Execute an async GraphQL query against Digitransit Routing v2."""
        endpoint = ROUTING_ENDPOINTS[self._region]
        body: dict[str, Any] = {"query": query}
        if variables:
            body["variables"] = variables

        try:
            async with self._session.post(
                endpoint,
                json=body,
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status in (401, 403):
                    raise DigitransitAuthError("Digitransit API-avain hylättiin")
                if resp.status != 200:
                    raise DigitransitApiError(f"GraphQL HTTP {resp.status}")
                data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise DigitransitApiError("Yhteys Digitransit GraphQL -rajapintaan epäonnistui") from err

        if "errors" in data:
            raise DigitransitApiError(str(data["errors"]))
        return data
