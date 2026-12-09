"""Async API client for Digitransit, Waltti GTFS-RT, Nysse Journeys API, Föli, HSL HFP MQTT, and Digitraffic Rail."""

from __future__ import annotations

import asyncio
import json
import math
import ssl
import time
from typing import Any
import aiohttp
from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2
import paho.mqtt.client as mqtt

from .const import (
    DIGITRAFFIC_LOCATIONS_ENDPOINT,
    DIGITRAFFIC_TRAINS_ENDPOINT,
    FOLI_VEHICLE_POSITIONS_ENDPOINT,
    GEOCODING_ENDPOINT,
    HSL_HFP_TOPIC,
    HSL_MQTT_HOST,
    HSL_MQTT_PORT,
    LOGGER,
    NYSSE_VEHICLE_ACTIVITY_ENDPOINT,
    ROUTING_ENDPOINTS,
    VERSION,
    WALTTI_CITIES,
)


class DigitransitAuthError(Exception):
    """Raised when API key or Waltti credentials are invalid."""


class DigitransitApiError(Exception):
    """Raised when an API request fails."""


def clean_stop_name(raw_name: str) -> str:
    """Strip redundant city suffix (e.g. 'Tikantori 2, Jyväskylä' -> 'Tikantori 2')."""
    if not raw_name:
        return raw_name
    code_suffix = ""
    base = raw_name
    if base.endswith(")") and " (" in base:
        idx = base.rfind(" (")
        code_suffix = base[idx:]
        base = base[:idx]
    if ", " in base:
        base = base.split(", ", 1)[0]
    return f"{base.strip()}{code_suffix}".strip()


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in kilometers between two GPS coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class JoukkoliikenneApiClient:
    """Async client combining Digitransit, Waltti, Tampere Nysse, Föli, HSL HFP, and Digitraffic Rail."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        lang: str = "fi",
        waltti_client_id: str | None = None,
        waltti_client_secret: str | None = None,
    ) -> None:
        """Initialize the API client."""
        self._session = session
        self._api_key = api_key
        self._lang = lang
        self._waltti_client_id = waltti_client_id
        self._waltti_client_secret = waltti_client_secret
        # Short TTL cache for HSL HFP vehicles so lower-frequency vessels (ferries/metros) don't flicker
        self._hsl_cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def _routing_headers(self) -> dict[str, str]:
        return {
            "digitransit-subscription-key": self._api_key,
            "Accept-Language": self._lang,
            "Content-Type": "application/json",
        }

    async def validate_api_key(self, region: str = "finland") -> dict[str, str]:
        """Validate Digitransit API key and return available feeds for a region."""
        query = "{ feeds { feedId } }"
        data = await self._graphql_query(region, query)
        feeds = data.get("data", {}).get("feeds", [])
        return {
            feed["feedId"]: feed["feedId"] for feed in feeds if "feedId" in feed
        }

    async def search_stops(
        self,
        search_term: str,
        region: str = "finland",
        feed_id: str | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Search stops using Digitransit Geocoding API and return valid GTFS stops/stations."""
        params: dict[str, Any] = {
            "layers": "stop,station",
            "size": 20,
            "text": search_term,
            "lang": self._lang,
        }
        if feed_id:
            params["sources"] = f"gtfs{feed_id}"
        elif region == "hsl":
            params["sources"] = "gtfshsl"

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

        results: dict[str, dict[str, Any]] = {}
        for feat in payload.get("features", []):
            props = feat.get("properties", {})
            raw_id = props.get("id", "")
            if not raw_id.startswith("GTFS:"):
                continue

            gtfs_id = raw_id.replace("GTFS:", "", 1).split("#")[0]
            if gtfs_id.startswith(("way:", "node:", "relation:")):
                continue

            geom = feat.get("geometry", {})
            coords = geom.get("coordinates") or [None, None]
            full_label = props.get("label", gtfs_id)
            short_name = clean_stop_name(props.get("name") or full_label)
            gtfs_meta = (props.get("addendum") or {}).get("GTFS") or {}
            if gtfs_meta.get("platform"):
                full_label += f", laituri {gtfs_meta['platform']}"
                short_name += f" (laituri {gtfs_meta['platform']})"
            if gtfs_meta.get("code") and gtfs_meta["code"] not in full_label:
                full_label += f" ({gtfs_meta['code']})"
            results[gtfs_id] = {
                "label": full_label,
                "short_name": short_name,
                "lat": coords[1],
                "lon": coords[0],
            }
        return results

    async def get_stop_departures(
        self, stop_id: str, region: str = "finland", number_of_departures: int = 10
    ) -> dict[str, Any]:
        """Fetch real-time departures for a single stop or station (12h lookahead)."""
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
            region, query, {"id": stop_id, "count": number_of_departures}
        )
        stop_data = payload.get("data", {}).get("stop")
        if not stop_data:
            raise DigitransitApiError(f"Pysäkkiä {stop_id} ei löytynyt")
        return stop_data

    async def get_waltti_vehicles(
        self,
        city: str,
        route_gtfs_ids: set[str] | None = None,
        active_trip_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch and decode Waltti (or Nysse) vehicle feed for one city."""
        if city == "tampere":
            return await self.get_nysse_vehicles()

        if not self._waltti_client_id or not self._waltti_client_secret:
            return []

        url = f"https://data.waltti.fi/{city}/api/gtfsrealtime/v1.0/feed/vehicleposition"
        auth = aiohttp.BasicAuth(self._waltti_client_id, self._waltti_client_secret)

        try:
            async with self._session.get(
                url, auth=auth, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status in (401, 403):
                    LOGGER.debug("Waltti auth failed for %s (HTTP %s)", city, resp.status)
                    return []
                if resp.status != 200:
                    LOGGER.debug("Waltti fetch HTTP %s for %s", resp.status, city)
                    return []
                raw_bytes = await resp.read()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            LOGGER.debug("Waltti fetch error for %s: %s", city, err)
            return []

        try:
            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(raw_bytes)
        except (DecodeError, ValueError):
            return []

        stripped_trips = {t.split(":", 1)[-1] for t in (active_trip_ids or set())}
        stripped_routes = {r.split(":", 1)[-1] for r in (route_gtfs_ids or set())}
        city_label = WALTTI_CITIES.get(city, city.capitalize())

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
            veh_id = veh.vehicle.id if veh.HasField("vehicle") else entity.id

            if stripped_trips or stripped_routes:
                if trip_id not in stripped_trips and route_id not in stripped_routes:
                    continue

            vehicles.append(
                {
                    "uid": f"waltti_{city}_{veh_id}",
                    "id": veh_id,
                    "mode": "bus",
                    "mode_label": "Bussi",
                    "area": city_label,
                    "route": route_id,
                    "headsign": headsign,
                    "trip_id": trip_id,
                    "route_id": route_id,
                    "category": "Bussi",
                    "latitude": veh.position.latitude,
                    "longitude": veh.position.longitude,
                    "bearing": veh.position.bearing
                    if veh.position.HasField("bearing")
                    else None,
                    "speed_kmh": round(veh.position.speed * 3.6, 1)
                    if veh.position.HasField("speed")
                    else None,
                }
            )
        return vehicles

    async def get_nysse_vehicles(self) -> list[dict[str, Any]]:
        """Fetch live Nysse (Tampere) buses and trams via ITS Factory Journeys JSON API."""
        params = {"exclude-fields": "monitoredVehicleJourney.onwardCalls"}
        try:
            async with self._session.get(
                NYSSE_VEHICLE_ACTIVITY_ENDPOINT,
                params=params,
                timeout=aiohttp.ClientTimeout(total=12),
            ) as resp:
                if resp.status != 200:
                    LOGGER.debug("Nysse vehicle-activity HTTP %s", resp.status)
                    return []
                payload = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            LOGGER.debug("Nysse fetch error: %s", err)
            return []

        body = payload.get("body") if isinstance(payload, dict) else []
        if not isinstance(body, list):
            return []

        vehicles: list[dict[str, Any]] = []
        for item in body:
            mvj = item.get("monitoredVehicleJourney") or {}
            loc = mvj.get("vehicleLocation") or {}
            lat_raw = loc.get("latitude")
            lon_raw = loc.get("longitude")
            if lat_raw is None or lon_raw is None:
                continue

            try:
                lat = float(lat_raw)
                lon = float(lon_raw)
            except (TypeError, ValueError):
                continue

            line_ref = str(mvj.get("lineRef") or "").strip()
            veh_ref = str(mvj.get("vehicleRef") or "").strip()
            dest_name = str(mvj.get("destinationShortName") or "").strip()
            journey_ref = str(
                (mvj.get("framedVehicleJourneyRef") or {}).get("datedVehicleJourneyRef")
                or ""
            )
            route_disp = line_ref or veh_ref or "?"
            uid_key = veh_ref or journey_ref or f"{lat:.5f}_{lon:.5f}"

            is_tram = route_disp in ("1", "3")
            mode = "tram" if is_tram else "bus"
            mode_label = "Ratikka" if is_tram else "Bussi"

            speed_val = mvj.get("speed")
            bearing_val = mvj.get("bearing")

            vehicles.append(
                {
                    "uid": f"nysse_{uid_key}",
                    "id": veh_ref or uid_key,
                    "mode": mode,
                    "mode_label": mode_label,
                    "area": "Tampere (Nysse)",
                    "route": route_disp,
                    "headsign": dest_name,
                    "trip_id": journey_ref,
                    "route_id": line_ref,
                    "category": mode_label,
                    "latitude": lat,
                    "longitude": lon,
                    "bearing": float(bearing_val) if bearing_val is not None else None,
                    "speed_kmh": round(float(speed_val), 1)
                    if speed_val is not None
                    else None,
                }
            )
        return vehicles

    async def get_foli_vehicles(self) -> list[dict[str, Any]]:
        """Fetch live Föli (Turku region) buses/ferries via GTFS-RT VehiclePositions."""
        try:
            async with self._session.get(
                FOLI_VEHICLE_POSITIONS_ENDPOINT,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    return []
                raw_bytes = await resp.read()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return []

        try:
            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(raw_bytes)
        except (DecodeError, ValueError):
            return []

        vehicles: list[dict[str, Any]] = []
        for entity in feed.entity:
            if not entity.HasField("vehicle"):
                continue
            veh = entity.vehicle
            if not veh.HasField("position"):
                continue
            route_id = veh.trip.route_id if veh.HasField("trip") else ""
            label = veh.vehicle.label if veh.HasField("vehicle") else ""
            veh_id = veh.vehicle.id if veh.HasField("vehicle") else entity.id
            route_disp = route_id or label or veh_id

            is_ferry = "FÖRI" in route_disp.upper() or "LAUTTA" in label.lower()
            mode = "ferry" if is_ferry else "bus"
            mode_label = "Lautta" if is_ferry else "Bussi"

            vehicles.append(
                {
                    "uid": f"foli_{veh_id}",
                    "id": veh_id,
                    "mode": mode,
                    "mode_label": mode_label,
                    "area": "Föli (Turku)",
                    "route": route_disp,
                    "headsign": label if route_id and label != route_id else "",
                    "category": mode_label,
                    "latitude": veh.position.latitude,
                    "longitude": veh.position.longitude,
                    "bearing": veh.position.bearing
                    if veh.position.HasField("bearing")
                    else None,
                    "speed_kmh": round(veh.position.speed * 3.6, 1)
                    if veh.position.HasField("speed")
                    else None,
                }
            )
        return vehicles

    def _collect_hsl_hfp_sync(self, duration_sec: float = 2.4) -> list[dict[str, Any]]:
        """Collect live HSL vehicles (bus, tram, metro, ferry) from mqtt.hsl.fi HFP v2."""
        now_ts = time.time()

        def on_connect(client: mqtt.Client, userdata: Any, flags: Any, rc: int) -> None:
            if rc == 0:
                client.subscribe(HSL_HFP_TOPIC, qos=0)

        def on_message(client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
            try:
                parts = msg.topic.split("/")
                # Topic: /hfp/v2/journey/ongoing/vp/<transport_mode>/<operator_id>/<vehicle_number>/<route_id>/<direction_id>/<headsign>/...
                raw_mode = (parts[6] if len(parts) > 6 else "bus").lower()
                if raw_mode == "train":
                    return

                topic_headsign = parts[11] if len(parts) > 11 and parts[11] != "+" else ""
                payload = json.loads(msg.payload.decode("utf-8"))
                vp = payload.get("VP") or {}
                lat = vp.get("lat")
                lon = vp.get("long")
                if lat is None or lon is None:
                    return

                oper = str(vp.get("oper") or (parts[7] if len(parts) > 7 else ""))
                veh_num = str(vp.get("veh") or (parts[8] if len(parts) > 8 else ""))
                desi = str(vp.get("desi") or "").strip()
                raw_route_id = parts[9].replace("HSL:", "") if len(parts) > 9 else ""
                route_disp = desi or raw_route_id or veh_num
                spd_ms = vp.get("spd")
                hdg = vp.get("hdg")

                # HSL HFP transport_mode values: bus, tram, metro, ferry (also check 31M1/31M2/1019 fallback)
                if raw_mode in ("metro", "subway") or route_disp.upper() in ("M1", "M2") or raw_route_id.startswith("31M"):
                    mode, mode_label = "subway", "Metro"
                elif raw_mode == "tram":
                    mode, mode_label = "tram", "Ratikka"
                elif raw_mode == "ferry" or raw_route_id == "1019":
                    mode, mode_label = "ferry", "Lautta"
                else:
                    mode, mode_label = "bus", "Bussi"

                uid = f"hsl_{mode}_{oper}_{veh_num}"
                self._hsl_cache[uid] = (
                    time.time(),
                    {
                        "uid": uid,
                        "id": veh_num,
                        "mode": mode,
                        "mode_label": mode_label,
                        "area": "HSL (Helsinki)",
                        "route": route_disp,
                        "headsign": topic_headsign,
                        "category": mode_label,
                        "latitude": float(lat),
                        "longitude": float(lon),
                        "bearing": float(hdg) if hdg is not None else None,
                        "speed_kmh": round(float(spd_ms) * 3.6, 1) if spd_ms is not None else None,
                    },
                )
            except Exception:
                return

        client = mqtt.Client(client_id=f"ha-jk-{int(now_ts * 1000) % 1000000}", clean_session=True)
        client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        client.on_connect = on_connect
        client.on_message = on_message

        try:
            client.connect(HSL_MQTT_HOST, HSL_MQTT_PORT, keepalive=15)
            client.loop_start()
            time.sleep(duration_sec)
            client.loop_stop()
            client.disconnect()
        except Exception as err:
            LOGGER.debug("HSL MQTT HFP snapshot error: %s", err)
            try:
                client.loop_stop()
            except Exception:
                pass

        # Prune stale entries older than 35 seconds and return active vehicles
        cutoff = time.time() - 35.0
        active: list[dict[str, Any]] = []
        expired_keys: list[str] = []
        for uid, (ts, veh_data) in self._hsl_cache.items():
            if ts >= cutoff:
                active.append(veh_data)
            else:
                expired_keys.append(uid)
        for k in expired_keys:
            self._hsl_cache.pop(k, None)

        return active

    async def get_hsl_vehicles(self) -> list[dict[str, Any]]:
        """Fetch live HSL buses, trams, metro, and ferries via HSL HFP v2 MQTT."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._collect_hsl_hfp_sync, 2.4)

    async def get_digitraffic_trains(
        self,
        include_long_distance: bool = True,
        include_commuter: bool = True,
        include_cargo: bool = True,
        favorite_routes: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch Kaukojuna, Lähijuna, and Cargo / other rail rolling stock from Digitraffic."""
        headers = {
            "Accept-Encoding": "gzip",
            "Digitraffic-User": f"ha-joukkoliikenne/{VERSION}",
        }
        try:
            loc_resp, tr_resp = await asyncio.gather(
                self._session.get(
                    DIGITRAFFIC_LOCATIONS_ENDPOINT,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ),
                self._session.get(
                    DIGITRAFFIC_TRAINS_ENDPOINT,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ),
            )
            if loc_resp.status != 200:
                return []
            locs_data = await loc_resp.json()
            trains_meta_list = await tr_resp.json() if tr_resp.status == 200 else []
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return []

        trains_meta: dict[str, dict[str, Any]] = {}
        for tm in trains_meta_list if isinstance(trains_meta_list, list) else []:
            tnum = str(tm.get("trainNumber") or "")
            if tnum:
                trains_meta[tnum] = tm

        results: list[dict[str, Any]] = []
        for item in locs_data if isinstance(locs_data, list) else []:
            train_num = str(item.get("trainNumber") or "")
            if not train_num:
                continue
            loc = item.get("location") or {}
            coords = loc.get("coordinates") or []
            if len(coords) < 2:
                continue

            lon, lat = coords[0], coords[1]
            meta = trains_meta.get(train_num, {})
            raw_category = meta.get("trainCategory")
            train_type = (meta.get("trainType") or "").upper()
            commuter_id = meta.get("commuterLineid") or ""

            if not raw_category:
                num_int = int(train_num) if train_num.isdigit() else 0
                if (2000 <= num_int <= 5999) or num_int >= 50000:
                    raw_category = "Cargo"
                elif 8000 <= num_int <= 9999:
                    raw_category = "Commuter"
                else:
                    raw_category = "Long-distance"

            if raw_category == "Cargo" or train_type in ("T", "V", "MV", "MUV"):
                category = "Cargo"
                mode = "cargo"
                mode_label = "Tavarajuna"
            elif raw_category == "Commuter" or commuter_id or train_type == "HL":
                category = "Commuter"
                mode = "train"
                mode_label = "Lähijuna"
            elif raw_category == "Long-distance" or train_type in ("IC", "S", "PYO", "HDM", "H", "P"):
                category = "Long-distance"
                mode = "train"
                mode_label = "Kaukojuna"
            else:
                category = "Other"
                mode = "other"
                mode_label = "Muu kalusto"

            if commuter_id:
                display_route = f"{commuter_id} ({train_num})"
            else:
                display_route = f"{train_type} {train_num}".strip()

            rows = meta.get("timeTableRows") or []
            origin = rows[0].get("stationShortCode", "") if rows else ""
            dest = rows[-1].get("stationShortCode", "") if rows else ""
            headsign = f"{origin} → {dest}" if origin and dest else dest

            results.append(
                {
                    "uid": f"rail_{train_num}",
                    "id": train_num,
                    "mode": mode,
                    "mode_label": mode_label,
                    "area": "Rautatiet (Digitraffic)",
                    "route": display_route,
                    "headsign": headsign,
                    "category": category,
                    "latitude": lat,
                    "longitude": lon,
                    "speed_kmh": item.get("speed"),
                    "bearing": None,
                }
            )

        return results

    async def _graphql_query(
        self, region: str, query: str, variables: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Execute an async GraphQL query against Digitransit Routing v2."""
        endpoint = ROUTING_ENDPOINTS.get(region, ROUTING_ENDPOINTS["finland"])
        body: dict[str, Any] = {"query": query}
        if variables:
            body["variables"] = variables

        try:
            async with self._session.post(
                endpoint,
                json=body,
                headers=self._routing_headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status in (401, 403):
                    raise DigitransitAuthError("Digitransit API-avain hylättiin")
                if resp.status != 200:
                    raise DigitransitApiError(f"GraphQL HTTP {resp.status}")
                data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise DigitransitApiError(
                "Yhteys Digitransit GraphQL -rajapintaan epäonnistui"
            ) from err

        if "errors" in data:
            raise DigitransitApiError(str(data["errors"]))
        return data
