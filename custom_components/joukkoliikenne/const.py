from homeassistant.const import Platform

DOMAIN = "joukkoliikenne"
CONF_FEED_URL = "feed_url"
CONF_API_KEY = "api_key"
DEFAULT_SCAN_INTERVAL = 30
PLATFORMS = [Platform.SENSOR, Platform.DEVICE_TRACKER]
