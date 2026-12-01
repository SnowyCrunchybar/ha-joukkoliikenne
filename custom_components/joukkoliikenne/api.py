"""Client for a GTFS-Realtime vehicle positions feed."""

from __future__ import annotations

import asyncio

import aiohttp
from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2


class JoukkoliikenneApiError(Exception):
    """Error communicating with a GTFS-Realtime feed."""


class JoukkoliikenneApi:
    """Fetch and decode a GTFS-Realtime feed."""

    def __init__(
        self, session: aiohttp.ClientSession, feed_url: str, api_key: str | None
    ) -> None:
        self._session = session
        self._feed_url = feed_url
        self._api_key = api_key

    async def async_get_vehicles(self) -> dict[str, dict[str, float | str | None]]:
        """Return vehicle positions keyed by their stable feed identifier."""
        headers = {}
        if self._api_key:
            headers["digitransit-subscription-key"] = self._api_key

        try:
            async with self._session.get(
                self._feed_url,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as response:
                response.raise_for_status()
                payload = await response.read()
            feed = gtfs_realtime_pb2.FeedMessage.FromString(payload)
        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
            DecodeError,
            ValueError,
        ) as err:
            raise JoukkoliikenneApiError("Unable to read GTFS-Realtime feed") from err

        vehicles = {}
        for entity in feed.entity:
            if not entity.HasField("vehicle"):
                continue

            vehicle = entity.vehicle
            if not vehicle.HasField("position"):
                continue

            position = vehicle.position
            if not position.HasField("latitude") or not position.HasField("longitude"):
                continue

            vehicle_id = vehicle.vehicle.id if vehicle.HasField("vehicle") else ""
            vehicle_id = vehicle_id or entity.id
            if not vehicle_id:
                continue

            vehicles[vehicle_id] = {
                "latitude": position.latitude,
                "longitude": position.longitude,
                "bearing": position.bearing if position.HasField("bearing") else None,
                "speed": position.speed if position.HasField("speed") else None,
                "route_id": vehicle.trip.route_id or None,
            }

        return vehicles
