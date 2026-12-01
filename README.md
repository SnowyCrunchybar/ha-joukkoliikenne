# Joukkoliikenne (Digitransit & GTFS-RT)

A Home Assistant integration that reads vehicle positions from a GTFS-Realtime
feed and exposes the vehicles as device trackers, along with a sensor showing
the number of vehicles currently reported.

## Installation

Install this repository through HACS as a custom integration, then restart
Home Assistant. Alternatively, copy `custom_components/joukkoliikenne` into
your Home Assistant `custom_components` directory and restart.

## Configuration

Add **Joukkoliikenne** from **Settings → Devices & services → Add integration**.
Enter the URL of a GTFS-Realtime vehicle positions feed. If the feed requires
Digitransit authentication, also enter its subscription key.

The integration polls the feed every 30 seconds. Each reported vehicle is
created as a device tracker; the **Vehicles** sensor reports the number of
vehicles in the latest feed.