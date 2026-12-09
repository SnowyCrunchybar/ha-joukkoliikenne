"""Constants for the Joukkoliikenne integration."""

from datetime import timedelta
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "joukkoliikenne"
NAME = "Joukkoliikenne"
VERSION = "0.3.1"
ATTRIBUTION = "Data: Digitransit, Waltti Open Data, Nysse, Föli, HSL HFP & Fintraffic Digitraffic"

STATIC_URL_PATH = "/joukkoliikenne_static"
DASHBOARD_URL_PATH = "joukkoliikenne-kartta"

ENTRY_TYPE_ACCOUNT = "account"
ENTRY_TYPE_STOP = "stop"
CONF_ENTRY_TYPE = "entry_type"

CONF_API_KEY = "api_key"
CONF_WALTTI_CLIENT_ID = "waltti_client_id"
CONF_WALTTI_CLIENT_SECRET = "waltti_client_secret"
CONF_WALTTI_CITY = "waltti_city"
CONF_FAVORITE_ROUTES = "favorite_routes"
CONF_CREATE_DASHBOARD = "create_dashboard"
CONF_REGION = "region"
CONF_LANG = "lang"
CONF_STOP_ID = "stop_id"
CONF_STOP_NAME = "stop_name"
CONF_STOP_LAT = "stop_lat"
CONF_STOP_LON = "stop_lon"
CONF_DEPARTURES_COUNT = "departures_count"
CONF_ROUTE_FILTER = "route_filter"
CONF_WALK_TIME = "walk_time"
CONF_TRACK_VEHICLES = "track_vehicles"

REGION_HSL = "hsl"
REGION_WALTTI = "waltti"
REGION_FINLAND = "finland"

ROUTING_ENDPOINTS = {
    REGION_HSL: "https://api.digitransit.fi/routing/v2/hsl/gtfs/v1",
    REGION_WALTTI: "https://api.digitransit.fi/routing/v2/waltti/gtfs/v1",
    REGION_FINLAND: "https://api.digitransit.fi/routing/v2/finland/gtfs/v1",
}

GEOCODING_ENDPOINT = "https://api.digitransit.fi/geocoding/v1/search"
DIGITRAFFIC_LOCATIONS_ENDPOINT = "https://rata.digitraffic.fi/api/v1/train-locations/latest/"
DIGITRAFFIC_TRAINS_ENDPOINT = "https://rata.digitraffic.fi/api/v1/trains/latest/"
FOLI_VEHICLE_POSITIONS_ENDPOINT = "https://data.foli.fi/gtfs-rt/vehiclepositions"
TAMPERE_WALTTI_VP_ENDPOINT = "https://waltti.publictransport.tampere.fi/gtfsrealtime/v1.0/feed/vehicleposition"
HSL_MQTT_HOST = "mqtt.hsl.fi"
HSL_MQTT_PORT = 8883
HSL_HFP_TOPIC = "/hfp/v2/journey/ongoing/vp/#"

WALTTI_CITIES = {
    "jyvaskyla": "Jyväskylä (Linkki)",
    "tampere": "Tampere (Nysse)",
    "lahti": "Lahti (LSL)",
    "joensuu": "Joensuu (JOJO)",
    "oulu": "Oulu (OSL)",
}

STOP_UPDATE_INTERVAL = timedelta(seconds=45)
GLOBAL_MAP_INTERVAL = timedelta(seconds=10)
